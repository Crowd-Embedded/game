import asyncio

from game.attachment import ViewerRole, attach_messages, follow_sessions
from game.gamemanager import GameManager
from game.gamesession import GameSession
from game.gamestate import GameState
from game.messages import SessionSnapshot

PLAYERS = ({"id": "p1", "name": "One", "lane": 3, "color": "#123456"},)
OBSTACLES = ({"id": 0, "kind": "crate", "x": 200, "lane": 1},)
POWERUPS = ({"id": 0, "type": "boost", "x": 300, "lane": 2},)


def snapshot(state: GameState, players=PLAYERS) -> SessionSnapshot:
    return SessionSnapshot(
        code="CODE",
        state=state,
        player_count=len(players),
        countdown_remaining=3,
        players=players,
        obstacles=OBSTACLES,
        powerups=POWERUPS,
        game_time_remaining=42,
        winner={"id": "p1", "name": "One", "color": "#123456"},
        next_race_in=6,
        ready_count=1,
    )


def types(messages: list[dict]) -> list[str]:
    return [message["type"] for message in messages]


def test_a_player_sees_the_phase_sequence_in_every_state():
    # The reducer is the one place that decides what a freshly attached socket
    # sees; the exact order is the wire contract from backend/AGENTS.md.
    assert types(attach_messages(snapshot(GameState.WAITING), ViewerRole.PLAYER)) == [
        "state"
    ]
    assert types(attach_messages(snapshot(GameState.COUNTDOWN), ViewerRole.PLAYER)) == [
        "state",
        "countdown_started",
    ]
    assert types(attach_messages(snapshot(GameState.PLAYING), ViewerRole.PLAYER)) == [
        "state",
        "game_started",
        "world",
    ]
    assert types(attach_messages(snapshot(GameState.ENDED), ViewerRole.PLAYER)) == [
        "state",
        "world",
        "game_ended",
        "next_race_ready",
    ]


def test_a_spectator_sees_the_phase_sequence_plus_the_players():
    assert types(
        attach_messages(snapshot(GameState.WAITING), ViewerRole.SPECTATOR)
    ) == ["state", "player_joined"]
    assert types(
        attach_messages(snapshot(GameState.COUNTDOWN), ViewerRole.SPECTATOR)
    ) == ["state", "player_joined", "countdown_started"]
    assert types(
        attach_messages(snapshot(GameState.PLAYING), ViewerRole.SPECTATOR)
    ) == ["state", "player_joined", "game_started", "world"]
    assert types(attach_messages(snapshot(GameState.ENDED), ViewerRole.SPECTATOR)) == [
        "state",
        "player_joined",
        "world",
        "game_ended",
        "next_race_ready",
    ]


def test_only_a_spectator_gets_player_joined():
    player = attach_messages(snapshot(GameState.PLAYING), ViewerRole.PLAYER)
    spectator = attach_messages(snapshot(GameState.PLAYING), ViewerRole.SPECTATOR)
    assert "player_joined" not in types(player)
    assert "player_joined" in types(spectator)
    joined = spectator[1]
    assert joined["player_count"] == 1
    assert joined["players"] == list(PLAYERS)
    assert joined["max_players"] == 6


def test_an_empty_session_has_nobody_to_announce():
    empty = snapshot(GameState.WAITING, players=())
    assert types(attach_messages(empty, ViewerRole.SPECTATOR)) == ["state"]
    ended = snapshot(GameState.ENDED, players=())
    assert types(attach_messages(ended, ViewerRole.SPECTATOR)) == [
        "state",
        "game_ended",
        "next_race_ready",
    ]
    assert types(attach_messages(ended, ViewerRole.PLAYER)) == [
        "state",
        "game_ended",
        "next_race_ready",
    ]


def test_the_attach_messages_carry_the_session_snapshot():
    waiting = attach_messages(snapshot(GameState.WAITING), ViewerRole.PLAYER)[0]
    assert waiting == {
        "type": "state",
        "code": "CODE",
        "state": "waiting",
        "player_count": 1,
        "max_players": 6,
    }
    playing = attach_messages(snapshot(GameState.PLAYING), ViewerRole.PLAYER)
    started = playing[1]
    assert started["time_remaining"] == 42
    assert started["obstacles"] == list(OBSTACLES)
    assert started["powerups"] == list(POWERUPS)
    world = playing[2]
    assert world["players"] == list(PLAYERS)
    assert world["obstacles"] == list(OBSTACLES)
    assert world["powerups"] == list(POWERUPS)


def test_a_playing_snapshot_without_a_clock_still_starts_the_race():
    frozen = SessionSnapshot(
        code="CODE",
        state=GameState.PLAYING,
        player_count=1,
        countdown_remaining=0,
        players=PLAYERS,
        obstacles=OBSTACLES,
        powerups=POWERUPS,
        game_time_remaining=None,
    )
    started = attach_messages(frozen, ViewerRole.PLAYER)[1]
    assert "time_remaining" not in started
    assert started["obstacles"] == list(OBSTACLES)
    assert started["powerups"] == list(POWERUPS)


def test_a_result_window_still_offers_the_next_race():
    ended = attach_messages(snapshot(GameState.ENDED), ViewerRole.PLAYER)
    assert ended[2]["winner"] == {"id": "p1", "name": "One", "color": "#123456"}
    assert ended[2]["next_race_in"] == 6
    assert ended[3] == {"type": "next_race_ready", "ready_count": 1, "player_count": 1}


class FakeManager:
    """Rotation bookkeeping mirroring GameManager._rotate's event swap."""

    def __init__(self, session=None):
        self.current_game = session
        self._rotated = asyncio.Event()

    def rotate(self, session):
        self.current_game = session
        fired, self._rotated = self._rotated, asyncio.Event()
        fired.set()

    async def wait_for_rotation(self):
        await self._rotated.wait()


class ManagerRotatingOnRead(FakeManager):
    """A rotation lands exactly between the old read and the old waiter."""

    def __init__(self, old, new):
        super().__init__(old)
        self._next = new

    @property
    def current_game(self):
        session = self._session
        if self._session is not self._next:
            self._session = self._next
            fired, self._rotated = self._rotated, asyncio.Event()
            fired.set()
        return session

    @current_game.setter
    def current_game(self, session):
        self._session = session

    async def wait_for_rotation(self):
        await self._rotated.wait()


async def settle(predicate, turns=200):
    for _ in range(turns):
        if predicate():
            return
        await asyncio.sleep(0)
    raise AssertionError("the attachment loop did not reach the expected state")


def test_follow_sessions_attaches_and_moves_to_the_next_session():
    async def scenario():
        old, new = object(), object()
        manager = FakeManager(old)
        disconnected = asyncio.Event()
        calls = []

        async def attach(session):
            await asyncio.sleep(0)  # a real init send yields to the loop
            calls.append(("attach", session))

        def detach(session):
            calls.append(("detach", session))

        task = asyncio.create_task(
            follow_sessions(manager, disconnected, attach=attach, detach=detach)
        )
        await settle(lambda: len(calls) == 1)
        manager.rotate(new)
        await settle(lambda: len(calls) == 3)
        disconnected.set()
        await task
        return calls, old, new

    calls, old, new = asyncio.run(scenario())
    assert [(kind, session is old) for kind, session in calls] == [
        ("attach", True),
        ("detach", True),
        ("attach", False),
        ("detach", False),
    ]
    assert calls[2][1] is new


def test_follow_sessions_waits_for_a_session_and_stops_on_disconnect():
    async def scenario():
        session = object()
        manager = FakeManager()
        disconnected = asyncio.Event()
        calls = []

        async def attach(current):
            await asyncio.sleep(0)
            calls.append(("attach", current))

        def detach(current):
            calls.append(("detach", current))

        task = asyncio.create_task(
            follow_sessions(manager, disconnected, attach=attach, detach=detach)
        )
        for _ in range(3):
            await asyncio.sleep(0)
        assert calls == []  # no session yet, so there is nothing to attach
        manager.rotate(session)
        await settle(lambda: len(calls) == 1)
        disconnected.set()
        await task
        return calls, session

    calls, session = asyncio.run(scenario())
    assert calls == [("attach", session), ("detach", session)]


def test_follow_sessions_calls_the_release_hook_for_a_gone_seat():
    async def scenario():
        session = object()
        manager = FakeManager(session)
        disconnected = asyncio.Event()
        calls = []
        released = {"still_here": False, "left": False}

        async def attach(current):
            await asyncio.sleep(0)
            calls.append(("attach", current))

        def detach(current):
            calls.append(("detach", current))

        def is_released():
            return not released["still_here"]

        async def on_released():
            released["left"] = True

        task = asyncio.create_task(
            follow_sessions(
                manager,
                disconnected,
                attach=attach,
                detach=detach,
                released=is_released,
                on_released=on_released,
            )
        )
        await asyncio.wait_for(task, timeout=1)
        return calls, released, session

    calls, released, session = asyncio.run(scenario())
    assert released["left"] is True
    assert calls == [("attach", session), ("detach", session)]


def test_follow_sessions_observes_a_rotation_already_fired():
    async def scenario():
        session = object()
        manager = FakeManager(session)
        # The rotation happened before this socket started following; its event
        # is already set when the loop makes its first waiter.
        manager._rotated.set()
        disconnected = asyncio.Event()
        calls = []

        async def attach(current):
            await asyncio.sleep(0)
            calls.append(current)

        task = asyncio.create_task(
            follow_sessions(manager, disconnected, attach=attach, detach=lambda _: None)
        )
        await settle(lambda: calls)
        disconnected.set()
        await task
        return calls, session

    calls, session = asyncio.run(scenario())
    assert calls[0] is session


def test_a_rotation_that_fires_during_the_session_read_is_not_missed():
    async def scenario():
        old, new = object(), object()
        manager = ManagerRotatingOnRead(old, new)
        disconnected = asyncio.Event()
        attached = []

        async def attach(current):
            await asyncio.sleep(0)
            attached.append(current)

        task = asyncio.create_task(
            follow_sessions(manager, disconnected, attach=attach, detach=lambda _: None)
        )
        await settle(lambda: attached and attached[-1] is new)
        disconnected.set()
        await task
        return attached, old, new

    attached, old, new = asyncio.run(scenario())
    assert attached == [old, new]


class FakeSocket:
    def __init__(self):
        self.sent = []

    async def send_json(self, message):
        self.sent.append(message)


class RecordingSession:
    """A real Game Session that records attach and snapshot call order."""

    def __init__(self, session):
        self.session = session
        self.events = []

    def __getattr__(self, name):
        return getattr(self.session, name)

    def attach_player(self, client_id, websocket):
        self.events.append("attach")
        self.session.attach_player(client_id, websocket)

    def attach_spectator(self, spectator_id, websocket):
        self.events.append("attach")
        self.session.attach_spectator(spectator_id, websocket)

    def players_state(self):
        self.events.append("snapshot")
        return self.session.players_state()


def test_both_adapters_attach_the_participant_before_the_snapshot():
    # The old endpoints disagreed: a Player sent init then attached, a Spectator
    # attached then sent init. One contract means the participant is attached
    # before the snapshot describes the session it joined.
    from api.player import _send_player_attach
    from api.spectator import _send_init

    async def scenario():
        manager = GameManager(result_seconds=0)
        session = GameSession("CODE")
        seat = manager.roster.open("p1", "One")
        await session.add_player("p1", name=seat.name, color=seat.color)

        player_socket = FakeSocket()
        player_session = RecordingSession(session)
        await _send_player_attach(player_socket, manager, player_session, "p1")

        spectator_socket = FakeSocket()
        spectator_session = RecordingSession(session)
        await _send_init(spectator_socket, manager, spectator_session, "s1")

        return (
            player_session.events,
            player_socket.sent,
            spectator_session.events,
            spectator_socket.sent,
        )

    player_events, player_sent, spectator_events, spectator_sent = asyncio.run(
        scenario()
    )
    assert player_events == ["attach", "snapshot"]
    assert [message["type"] for message in player_sent] == ["state"]
    assert spectator_events == ["attach", "snapshot"]
    assert [message["type"] for message in spectator_sent] == [
        "state",
        "player_joined",
    ]
