import asyncio
import logging
import os
import time
from contextlib import suppress

from fastapi import WebSocket, WebSocketDisconnect

from game.config import START_X, START_Y

log = logging.getLogger("race.participant")
SEND_TIMEOUT_SECONDS = 1.0


class Participant:
    keep_on_detach = True
    close_on_finish = False

    def __init__(self, participant_id: str):
        self.participant_id = participant_id
        self.websocket: WebSocket | None = None

    def attach(self, websocket: WebSocket):
        self.websocket = websocket

    def detach(self, websocket: WebSocket | None = None):
        # A reconnect may already have attached a newer socket; only clear the
        # reference when the socket going away is the one we hold.
        if websocket is None or self.websocket is websocket:
            self.websocket = None

    async def send(self, message: dict):
        if not self.websocket:
            return
        started = time.monotonic()
        try:
            await asyncio.wait_for(
                self.websocket.send_json(message), timeout=SEND_TIMEOUT_SECONDS
            )
        except (WebSocketDisconnect, RuntimeError):
            self.websocket = None
            return
        except asyncio.TimeoutError:
            # A stalled reader must never freeze the simulation loop.
            log.warning("dropping stalled socket for %s", self.participant_id)
            self.websocket = None
            return
        if os.environ.get("RACE_DEBUG") == "1":
            elapsed = time.monotonic() - started
            if elapsed > 0.05:
                log.warning(
                    "slow send %.0fms to %s", elapsed * 1000, self.participant_id
                )

    async def close(self):
        if not self.websocket:
            return
        with suppress(WebSocketDisconnect, RuntimeError):
            await self.websocket.close(code=1000)
        self.websocket = None


class Player(Participant):
    keep_on_detach = True
    close_on_finish = False

    def __init__(
        self,
        participant_id: str,
        color: str,
        name: str = "",
        lane: int = 1,
    ):
        super().__init__(participant_id)
        self.color = color
        self.name = name
        self.x = START_X
        self.y = START_Y
        self.lane = lane
        self.lane_from: int | None = None
        self.finished = False
        self.eliminated = False
        self.vy = 0.0
        self.slow_timer = 0.0
        self.slow_factor = 1.0
        self.hit_obstacles: set[int] = set()
        self.powerups: dict[str, int] = {}
        self.boost_timer = 0.0
        self.hit_powerups: set[int] = set()

    @property
    def position(self) -> tuple[float, float]:
        return (self.x, self.y)

    def move(self, position: tuple[float, float]):
        self.x, self.y = position

    def move_lane(self, lane: int):
        """Step into another Lane, remembering the one left behind.

        Pack Collisions hand the two racers the Lanes involved, which includes the Lane
        a racer came from — that memory is this field.
        """
        if lane == self.lane:
            return
        self.lane_from, self.lane = self.lane, lane

    def apply_slow(self, factor: float, seconds: float):
        """Slow a racer; the harsher factor and the longer duration win."""
        self.slow_factor = min(self.slow_factor, factor)
        self.slow_timer = max(self.slow_timer, seconds)


class Spectator(Participant):
    keep_on_detach = False
    close_on_finish = True


class ParticipantSet:
    def __init__(self, role: type[Participant]):
        self._role = role
        self._participants: dict[str, Participant] = {}

    def __len__(self) -> int:
        return len(self._participants)

    def __iter__(self):
        return iter(self._participants.values())

    def contains(self, participant_id: str) -> bool:
        return participant_id in self._participants

    def get(self, participant_id: str) -> Participant | None:
        return self._participants.get(participant_id)

    def add(self, participant_id: str, **kwargs) -> Participant:
        participant = self._role(participant_id, **kwargs)
        self._participants[participant_id] = participant
        return participant

    def attach(self, participant_id: str, websocket: WebSocket):
        participant = self._participants.get(participant_id)
        if participant:
            participant.attach(websocket)

    def detach(self, participant_id: str, websocket: WebSocket | None = None):
        participant = self._participants.get(participant_id)
        if not participant:
            return
        participant.detach(websocket)
        if not self._role.keep_on_detach:
            del self._participants[participant_id]

    def remove(self, participant_id: str) -> Participant | None:
        """Drop a participant without closing its socket.

        Leaving a Game Session for the next one has to keep the WebSocket open,
        so the Game Lifecycle removes the old seat before closing the session.
        """
        return self._participants.pop(participant_id, None)

    async def send_all(self, message: dict):
        for participant in list(self._participants.values()):
            await participant.send(message)

    async def close_all(self):
        for participant in list(self._participants.values()):
            await participant.close()
        self._participants.clear()

    def clear(self):
        self._participants.clear()
