import asyncio

from game import messages
from game.gamemanager import GameManager
from game.gamesession import GameSession
from game.gamestate import GameState
from game.messages import SessionSnapshot, player_init
from game.roster import Roster


def test_seats_get_distinct_colours():
    roster = Roster(name_source=lambda: "Racer")
    first = roster.open("a")
    second = roster.open("b")
    assert first.color != second.color
    assert roster.get("a") is first
    assert len(roster) == 2


def test_releasing_a_seat_frees_its_colour():
    roster = Roster(name_source=lambda: "Racer")
    first = roster.open("a")
    roster.open("b")
    roster.release("a")
    replacement = roster.open("c")
    assert replacement.color == first.color


def test_ready_seat_keeps_identity_across_sessions():
    # A Player who races again keeps the same client_id, name and colour; only
    # the disposable racing state around them is rebuilt.
    async def scenario():
        manager = GameManager(result_seconds=0)
        previous = GameSession("AAAA")
        seat = manager.roster.open("p1", "One")
        await previous.add_player("p1", name=seat.name, color=seat.color)
        previous.attach_player("p1", object())
        seat.ready = True
        session = GameSession("BBBB")
        await manager._carry_seats(previous, session)
        return previous, session, seat

    previous, session, seat = asyncio.run(scenario())
    assert not previous.has_player("p1")
    assert session.has_player("p1")
    player = session.players.get("p1")
    assert player.name == "One"
    assert player.color == seat.color


def test_seat_that_did_not_opt_in_is_dropped():
    async def scenario():
        manager = GameManager(result_seconds=0)
        previous = GameSession("AAAA")
        seat = manager.roster.open("p1", "One")
        await previous.add_player("p1", name=seat.name, color=seat.color)
        seat.ready = False
        session = GameSession("BBBB")
        await manager._carry_seats(previous, session)
        return manager, session

    manager, session = asyncio.run(scenario())
    assert not session.has_player("p1")
    assert manager.seat_for("p1") is None


def test_ready_seat_with_no_socket_is_dropped():
    # Opting in isn't enough: a Player who stopped or lost the socket must not
    # race as a ghost in the next session.
    async def scenario():
        manager = GameManager(result_seconds=0)
        previous = GameSession("AAAA")
        seat = manager.roster.open("p1", "One")
        await previous.add_player("p1", name=seat.name, color=seat.color)
        seat.ready = True
        session = GameSession("BBBB")
        await manager._carry_seats(previous, session)
        return manager, session

    manager, session = asyncio.run(scenario())
    assert not session.has_player("p1")
    assert manager.seat_for("p1") is None


def test_every_seat_is_asked_again_at_the_result():
    manager = GameManager()
    session = GameSession("AAAA")
    session.register_player("p1")
    seat = manager.roster.open("p1", "One")
    assert seat.ready
    manager._seat_everyone_out(session)
    assert not seat.ready


def test_register_player_uses_the_seat_colour():
    session = GameSession("TEST")
    player = session.register_player("p1", "One", "#123456")
    assert player.color == "#123456"


def test_game_ended_carries_the_next_race_window():
    assert messages.game_ended({"id": "p1"}, 6)["next_race_in"] == 6
    assert "next_race_in" not in messages.game_ended()


def test_player_init_names_the_session_for_a_carried_player():
    # A Player carried into a fresh session must learn the new Game Code and
    # phase without re-joining; that is what the leading state message is for.
    session = GameSession("NEXT")
    init = player_init(SessionSnapshot.of(session))
    assert init[0]["type"] == "state"
    assert init[0]["code"] == "NEXT"
    assert init[0]["state"] == GameState.WAITING.value
