import asyncio
import random
import string
import time
import uuid
from collections.abc import Callable

from game.config import RESULT_SECONDS
from game.gamesession import GameSession
from game.gamestate import GameState
from game.roster import PlayerSeat, Roster
from game.states import StateBehavior


def generate_code() -> str:
    return "".join(random.choices(string.ascii_uppercase, k=4))


class GameManager:
    """Runs the Game Lifecycle: rotates Game Sessions and remembers Players.

    A Game Session is disposable; the Roster is not. Players who opt in for the
    next race keep their client_id, name and colour, and their WebSocket is
    carried over to the new session instead of being closed at the finish.
    """

    def __init__(
        self,
        states: dict[GameState, StateBehavior] | None = None,
        clock: Callable[[], float] = time.monotonic,
        code_source: Callable[[], str] = generate_code,
        result_seconds: float = RESULT_SECONDS,
    ):
        self._states = states
        self._clock = clock
        self._code_source = code_source
        self._result_seconds = result_seconds
        self.roster = Roster()
        self.current_game: GameSession | None = None
        self.current_code: str | None = None
        self._rotated = asyncio.Event()

    def prepare_next_game(self):
        self._publish(self._new_session())

    def seat_for(self, client_id: str) -> PlayerSeat | None:
        return self.roster.get(client_id)

    def open_seat(self, name: str | None = None) -> PlayerSeat:
        return self.roster.open(str(uuid.uuid4()), name)

    def rename_seat(self, client_id: str, name: str | None) -> PlayerSeat | None:
        return self.roster.rename(client_id, name)

    def ready_count(self, session: GameSession) -> int:
        return sum(
            1
            for player in session.players
            if (seat := self.roster.get(player.participant_id)) is not None
            and seat.ready
        )

    def mark_ready(self, client_id: str) -> GameSession | None:
        """Record a Player's opt-in for the next race; only during the result."""
        session = self.current_game
        if session is None or session.state is not GameState.ENDED:
            return None
        if not session.has_player(client_id):
            return None
        if self.roster.mark_ready(client_id) is None:
            return None
        return session

    def leave(self, client_id: str) -> GameSession | None:
        """Release a Player's seat during the result window."""
        session = self.current_game
        if session is None or session.state is not GameState.ENDED:
            return None
        if not session.has_player(client_id):
            return None
        self.roster.release(client_id)
        session.remove_player(client_id)
        return session

    def _new_session(self) -> GameSession:
        code = self._code_source()
        return GameSession(
            code,
            self._states,
            self._clock,
            result_seconds=self._result_seconds,
            on_ended=self._seat_everyone_out,
        )

    def _publish(self, session: GameSession):
        self.current_code = session.code
        self.current_game = session
        asyncio.create_task(self._retire(session))

    def _seat_everyone_out(self, session: GameSession) -> None:
        # Everyone has to answer the next-race prompt afresh.
        for player in session.players:
            self.roster.mark_unready(player.participant_id)

    async def _retire(self, session: GameSession):
        await session.finished.wait()
        # Hold the result on screen (and the next-race prompt open) before
        # rotating to a fresh session.
        if self._result_seconds:
            await asyncio.sleep(self._result_seconds)
        if self.current_game is not session:
            return
        await self._rotate(session)

    async def _rotate(self, previous: GameSession):
        # Seat the Players who opted in before publishing the new code, so a
        # join racing this rotation cannot fill a slot they are about to take.
        session = self._new_session()
        await self._carry_seats(previous, session)
        self._publish(session)
        rotated, self._rotated = self._rotated, asyncio.Event()
        rotated.set()
        await previous.finish()

    async def _carry_seats(self, previous: GameSession, session: GameSession):
        # Walk the finished session so lane order (and therefore the start
        # grid) stays stable for everyone who races again.
        for player in list(previous.players):
            seat = self.roster.get(player.participant_id)
            if seat is None:
                continue
            # A Player who opted in but is no longer connected (Stop, or a
            # dropped socket) must not race as a ghost; leaving the Player in
            # the old session lets the endpoint close it out.
            if not seat.ready or player.websocket is None:
                self.roster.release(player.participant_id)
                continue
            previous.remove_player(player.participant_id)
            await session.add_player(
                player.participant_id, name=seat.name, color=seat.color
            )

    async def wait_for_rotation(self):
        await self._rotated.wait()
