"""Every race ends through GameSession.finish(outcome).

These tests drive the transition and the result window through the session's
surface: a fake socket records the result broadcast, a fake clock moves the
result window, and a fake session stands in for the state machine's view. The
only private seam is the tick's done callback, which the crashed-tick test calls
directly.
"""

import asyncio

import pytest

from game.gamesession import GameSession
from game.gamestate import GameState
from game.messages import SessionSnapshot
from game.race import FinishReason, RaceOutcome
from game.roster import PlayerSeat
from game.states import PlayingState


class FakeSocket:
    def __init__(self):
        self.sent: list[dict] = []

    async def send_json(self, message: dict):
        self.sent.append(message)


class FakeClock:
    def __init__(self, now: float = 0.0):
        self.now = now

    def __call__(self) -> float:
        return self.now


def make_session(players: int = 2, **kwargs) -> GameSession:
    session = GameSession("TEST", **kwargs)
    for i in range(players):
        session.register_player(
            PlayerSeat(client_id=f"p{i}", name=f"p{i}", color="#ffffff")
        )
    return session


def test_finish_ends_the_session_once_and_sends_the_result_once():
    async def scenario():
        session = make_session(result_seconds=6)
        socket = FakeSocket()
        session.attach_player("p0", socket)
        await session.finish(RaceOutcome({"id": "p0"}, FinishReason.FINISH))
        await session.finish(RaceOutcome({"id": "p1"}, FinishReason.LAST_STANDING))
        return session, socket

    session, socket = asyncio.run(scenario())

    assert session.state is GameState.ENDED
    assert session.winner == {"id": "p0"}
    assert session.finished.is_set()
    types = [message["type"] for message in socket.sent]
    assert types == ["world", "game_ended", "next_race_ready"]
    assert socket.sent[1]["winner"] == {"id": "p0"}
    assert socket.sent[1]["next_race_in"] == 6


def test_next_race_in_measures_the_window_from_ended():
    clock = FakeClock(100.0)
    session = make_session(result_seconds=6, clock=clock)
    assert session.next_race_in == 6

    asyncio.run(session.finish(RaceOutcome(None, FinishReason.FINISH)))
    assert session.next_race_in == 6

    clock.now += 2.5
    # A socket attaching now hears the seconds still on screen, not six.
    assert session.next_race_in == 4
    assert SessionSnapshot.of(session).next_race_in == 4

    clock.now += 10.0
    assert session.next_race_in == 0


def test_a_zero_length_result_window_is_none():
    session = make_session(result_seconds=0)
    assert session.next_race_in is None

    asyncio.run(session.finish(RaceOutcome(None, FinishReason.TIME_LIMIT)))
    assert session.next_race_in is None


@pytest.mark.parametrize(
    ("reason", "winner"),
    [
        (FinishReason.FINISH, {"id": "p0"}),
        (FinishReason.LAST_STANDING, {"id": "p1"}),
        (FinishReason.TIME_LIMIT, {"id": "p0"}),
        (FinishReason.ABORTED, None),
    ],
)
def test_every_finish_reason_lands_in_ended_with_its_winner(reason, winner):
    session = make_session()
    asyncio.run(session.finish(RaceOutcome(winner, reason)))

    assert session.state is GameState.ENDED
    assert session.winner == winner


class FakePlayingSession:
    """The only session surface PlayingState.run may touch."""

    def __init__(self, duration: float, winner: dict | None = None):
        self.finished = asyncio.Event()
        self.game_duration_seconds = duration
        self.winner = winner
        self.outcomes: list[RaceOutcome] = []

    async def finish(self, outcome: RaceOutcome):
        self.outcomes.append(outcome)
        self.finished.set()


def test_the_time_limit_finishes_with_the_current_winner_or_none():
    with_winner = FakePlayingSession(duration=0.01, winner={"id": "p0"})
    assert asyncio.run(PlayingState().run(with_winner)) is None
    assert with_winner.outcomes == [RaceOutcome({"id": "p0"}, FinishReason.TIME_LIMIT)]

    without_winner = FakePlayingSession(duration=0.01)
    asyncio.run(PlayingState().run(without_winner))
    assert without_winner.outcomes == [RaceOutcome(None, FinishReason.TIME_LIMIT)]


def test_a_result_already_reported_does_not_finish_again():
    session = FakePlayingSession(duration=10.0)
    session.finished.set()

    asyncio.run(PlayingState().run(session))

    assert session.outcomes == []


def test_a_crashed_tick_aborts_the_race():
    async def scenario():
        session = make_session()

        # The done callback is the seam under test: it runs when a tick dies.
        async def crash():
            raise RuntimeError("tick failed")

        task = asyncio.create_task(crash())
        task.add_done_callback(session._tick_ended)
        with pytest.raises(RuntimeError):
            await task
        await asyncio.wait_for(session.finished.wait(), timeout=1.0)
        return session

    session = asyncio.run(scenario())

    assert session.state is GameState.ENDED
    assert session.winner is None
