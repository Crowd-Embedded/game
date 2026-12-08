from __future__ import annotations

import asyncio
import math
import os
import time
from collections.abc import Callable

from fastapi import WebSocket

from game import messages
from game.config import (
    COUNTDOWN_SECONDS,
    GAME_DURATION_SECONDS,
    MAX_PLAYERS,
    RESULT_SECONDS,
    SNAPSHOT_RATE,
    TICK_INTERVAL,
    TICK_RATE,
)
from game.gamestate import GameState
from game.participant import ParticipantSet, Player, Spectator
from game.race import FinishReason, Race, RaceOutcome, lane_order
from game.roster import PlayerSeat
from game.states import STATES, StateBehavior


class GameSession:
    def __init__(
        self,
        code: str,
        states: dict[GameState, StateBehavior] | None = None,
        clock=time.monotonic,
        result_seconds: float = RESULT_SECONDS,
        game_duration_seconds: float = GAME_DURATION_SECONDS,
        on_ended: Callable[[GameSession], None] | None = None,
    ):
        self.code = code
        self._states = STATES if states is None else states
        self._clock = clock
        self._players = ParticipantSet(Player)
        self._spectators = ParticipantSet(Spectator)
        self._join_lock = asyncio.Lock()
        self._race = Race(self._players)
        self._state = GameState.WAITING
        self._countdown_started_at: float | None = None
        self._game_started_at: float | None = None
        self._game_task: asyncio.Task | None = None
        self._tick_task: asyncio.Task | None = None
        self.finished = asyncio.Event()
        self._ended_at: float | None = None
        self._outcome: RaceOutcome | None = None
        self._result_seconds = result_seconds
        self.game_duration_seconds = game_duration_seconds
        self._on_ended = on_ended

    def prepare_obstacles(self) -> None:
        """Lay the Track out; the Race owns the geometry."""
        self._race.prepare()

    @property
    def obstacles(self) -> list[dict]:
        return self._race.obstacles

    @property
    def powerups(self) -> list[dict]:
        return self._race.powerups

    @property
    def state(self) -> GameState:
        return self._state

    @property
    def player_count(self) -> int:
        return len(self._players)

    @property
    def players(self) -> ParticipantSet:
        return self._players

    @property
    def spectators(self) -> ParticipantSet:
        return self._spectators

    @property
    def winner(self) -> dict | None:
        # Once the race has an outcome, that outcome is authoritative even when
        # it has no winner (an aborted race); before then the Race owns it.
        if self._outcome is not None:
            return self._outcome.winner
        return self._race.winner

    @property
    def next_race_in(self) -> int | None:
        """Whole seconds left in the result window, measured from ENDED."""
        if self._result_seconds <= 0:
            return None
        if self._state is not GameState.ENDED or self._ended_at is None:
            return math.ceil(self._result_seconds)
        elapsed = self._clock() - self._ended_at
        return max(0, math.ceil(self._result_seconds - elapsed))

    def full(self) -> bool:
        return self.player_count >= MAX_PLAYERS

    def has_player(self, client_id: str) -> bool:
        return self._players.contains(client_id)

    async def add_player(self, seat: PlayerSeat) -> Player:
        async with self._join_lock:
            next_state = await self._states[self._state].on_join(self, seat)
            if next_state is not None:
                await self._enter(next_state)
            player = self._players.get(seat.client_id)
            return player

    async def _enter(self, state: GameState):
        self._state = state
        if os.environ.get("RACE_DEBUG") == "1":
            print(f"[perf] state={state.value} code={self.code}", flush=True)
        await self._states[state].enter(self)
        if state is GameState.COUNTDOWN and self._game_task is None:
            self._game_task = asyncio.create_task(self._run())

    async def _run(self):
        try:
            while self._state in (GameState.COUNTDOWN, GameState.PLAYING):
                next_state = await self._states[self._state].run(self)
                if next_state is None:
                    break
                await self._enter(next_state)
        except Exception:  # noqa: BLE001 - never leave a session stuck mid-lifecycle
            import logging

            logging.getLogger("race.session").exception("state machine failed")
            # `_run` only exists once the session has started, so the abort
            # transition can always end it (it is a no-op if already ENDED).
            await self.finish(RaceOutcome(None, FinishReason.ABORTED))

    def register_player(self, seat: PlayerSeat) -> Player:
        return self._players.add(
            seat.client_id,
            color=seat.color,
            name=seat.name,
            lane=self._free_lane(),
        )

    def _free_lane(self) -> int:
        """The next unheld Lane, middle first, so a small pack starts centred."""
        held = {player.lane for player in self._players}
        for lane in lane_order():
            if lane not in held:
                return lane
        return 1

    def remove_player(self, client_id: str):
        self._players.remove(client_id)

    def attach_player(self, client_id: str, websocket: WebSocket):
        self._players.attach(client_id, websocket)

    def detach_player(self, client_id: str, websocket: WebSocket | None = None):
        self._players.detach(client_id, websocket)

    def attach_spectator(self, spectator_id: str, websocket: WebSocket):
        # A spectator follows sessions, so it may arrive before this session knows it.
        participant = self._spectators.get(spectator_id)
        if participant is None:
            participant = self._spectators.add(spectator_id)
        participant.attach(websocket)

    def detach_spectator(self, spectator_id: str):
        self._spectators.detach(spectator_id)

    def players_state(self) -> list[dict]:
        return self._race.players_state()

    async def apply_action(self, client_id: str, action: str) -> None:
        """Record input intent. Movement happens in the fixed-timestep loop."""
        if self._state is not GameState.PLAYING:
            return
        if self._race.winner is not None:
            return
        player = self._players.get(client_id)
        if player is None or player.finished or player.eliminated:
            return
        self._race.request(player, action)

    def start_game_loop(self):
        if self._tick_task is None or self._tick_task.done():
            self._tick_task = asyncio.create_task(self._game_loop())
            self._tick_task.add_done_callback(self._tick_ended)

    def _tick_ended(self, task: asyncio.Task):
        # A crashed tick would otherwise leave the session PLAYING (and the
        # clients frozen) until the time limit; end the race instead.
        if task.cancelled() or task.exception() is None:
            return
        import logging

        logging.getLogger("race.session").error(
            "game loop failed", exc_info=task.exception()
        )
        asyncio.create_task(self.finish(RaceOutcome(None, FinishReason.ABORTED)))

    async def _game_loop(self):
        """Fixed-timestep simulation; snapshots go out on an exact tick multiple."""
        snapshot_every = max(1, round(TICK_RATE / SNAPSHOT_RATE))
        now = self._clock()
        last = now
        next_tick = now + TICK_INTERVAL
        debug = os.environ.get("RACE_DEBUG") == "1"
        ticks = 0
        snapshots_sent = 0
        loop_started = now
        report_at = now + 2.0
        iter_time = 0.0
        send_time = 0.0
        while self._state == GameState.PLAYING:
            delay = next_tick - self._clock()
            if delay > 0:
                await asyncio.sleep(delay)
            now = self._clock()
            # Clamp dt so a stalled loop cannot teleport players.
            dt = min(now - last, 0.25)
            last = now
            next_tick += TICK_INTERVAL
            if next_tick < now:
                next_tick = now + TICK_INTERVAL
            ticks += 1

            step = self._race.step(dt)
            for player in step.eliminated:
                await self.broadcast(
                    messages.player_eliminated(player.participant_id, player.name)
                )
            if step.outcome is not None:
                # The Race reported the one outcome; finish owns everything after.
                await self.finish(step.outcome)
                return

            if ticks % snapshot_every == 0:
                snapshots_sent += 1
                send_started = self._clock()
                await self.broadcast(
                    messages.world(
                        self._race.players_state(),
                        self._race.obstacles,
                        self._race.all_powerups,
                    )
                )
                send_time += self._clock() - send_started

            iter_time += self._clock() - now

            if debug:
                held = self._clock() - now
                if held > 0.1:
                    leader_x = max((p["x"] for p in self.players_state()), default=0.0)
                    print(
                        f"[perf] stall {held * 1000:.0f}ms at x={leader_x:.0f}",
                        flush=True,
                    )

            if debug and now >= report_at:
                window = 2.0
                print(
                    f"[perf] tick_hz={ticks / window:.1f} "
                    f"snapshot_hz={snapshots_sent / window:.1f} "
                    f"iter_ms={iter_time / max(1, ticks) * 1000:.2f} "
                    f"send_ms={send_time / max(1, snapshots_sent) * 1000:.2f} "
                    f"players={self.player_count} "
                    f"spectators={len(self._spectators)}",
                    flush=True,
                )
                ticks = 0
                snapshots_sent = 0
                iter_time = 0.0
                send_time = 0.0
                report_at = now + window

        if debug:
            elapsed = max(1e-6, now - loop_started)
            print(
                f"[perf] race_end ticks={ticks + (0)} snapshot_hz={snapshots_sent / elapsed:.1f} "
                f"duration={elapsed:.2f}s",
                flush=True,
            )

    async def finish(self, outcome: RaceOutcome):
        """The one transition to ENDED: result, result window, finished event."""
        if self._state is GameState.ENDED:
            return
        self._ended_at = self._clock()
        self._outcome = outcome
        tick_task = self._tick_task
        # A race may finish from inside its own tick; cancelling that task
        # would cancel the broadcast that follows.
        if (
            tick_task is not None
            and not tick_task.done()
            and tick_task is not asyncio.current_task()
        ):
            tick_task.cancel()
        await self._enter(GameState.ENDED)
        # Drop every seat's opt-in before anyone sees the result, so a Player
        # answering the prompt is opting in to the *next* race, not this one.
        if self._on_ended is not None:
            self._on_ended(self)
        await self.broadcast(
            messages.world(
                self.players_state(), self._race.obstacles, self._race.all_powerups
            )
        )
        await self.broadcast(messages.game_ended(self.winner, self.next_race_in))
        await self.broadcast(messages.next_race_ready(0, self.player_count))
        self.finished.set()

    def mark_countdown_started(self):
        self._countdown_started_at = self._clock()

    def mark_game_started(self):
        self._game_started_at = self._clock()

    def remaining_countdown(self) -> int:
        if self._countdown_started_at is None:
            return COUNTDOWN_SECONDS
        elapsed = self._clock() - self._countdown_started_at
        return max(0, COUNTDOWN_SECONDS - int(elapsed))

    def remaining_game_time(self) -> int:
        # Truncate the elapsed time, as before: the countdown shows whole
        # seconds, and the injected duration is only a test seam.
        total = math.ceil(self.game_duration_seconds)
        if self._game_started_at is None:
            return total
        elapsed = self._clock() - self._game_started_at
        return max(0, total - int(elapsed))

    async def close(self):
        # Player sockets follow the Game Lifecycle now: the player endpoint
        # closes the seats that were not carried into the next session. Merely
        # dropping the session's references lets a released Player receive its
        # goodbye before the socket goes away.
        self._players.clear()
        self._spectators.clear()

    async def broadcast(self, message: dict):
        """Fan out concurrently so one slow socket cannot stall the tick."""
        recipients = list(self._players) + list(self._spectators)
        if not recipients:
            return
        await asyncio.gather(
            *(participant.send(message) for participant in recipients),
            return_exceptions=True,
        )
