import asyncio
import inspect

import pytest

from game import messages
from game.attachment import ViewerRole, attach_messages
from game.gamemanager import GameManager
from game.gamesession import GameSession
from game.gamestate import GameState
from game.messages import SessionSnapshot
from game.roster import NameTaken, PlayerSeat, Roster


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
        await previous.add_player(seat)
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
        await previous.add_player(seat)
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
        await previous.add_player(seat)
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
    seat = manager.roster.open("p1", "One")
    session.register_player(seat)
    assert seat.ready
    manager._seat_everyone_out(session)
    assert not seat.ready


def test_a_player_copies_the_seat_identity():
    session = GameSession("TEST")
    seat = PlayerSeat(client_id="p1", name="One", color="#123456")
    player = session.register_player(seat)
    assert player.participant_id == "p1"
    assert player.name == "One"
    assert player.color == "#123456"


def test_two_sessions_from_one_seat_keep_the_colour():
    # Colour belongs to the seat, not to the session's registration order, so
    # the same Player gets the same dot in the next race.
    roster = Roster(colors=("#111111", "#222222"), name_source=lambda: "Racer")
    seat = roster.open("p1", "One")
    first = GameSession("AAAA").register_player(seat)
    second = GameSession("BBBB").register_player(seat)
    assert first.color == second.color == seat.color


def test_only_the_seat_decides_a_players_name_and_colour():
    # The session has no name or colour parameter and no fallback: inventing an
    # identity here would drift from the seat the Roster allocated.
    for method in (GameSession.register_player, GameSession.add_player):
        assert list(inspect.signature(method).parameters) == ["self", "seat"]
    empty = PlayerSeat(client_id="p1", name="", color="")
    player = GameSession("TEST").register_player(empty)
    assert player.name == ""
    assert player.color == ""


def test_game_ended_carries_the_next_race_window():
    assert messages.game_ended({"id": "p1"}, 6)["next_race_in"] == 6
    assert "next_race_in" not in messages.game_ended()


def test_attach_names_the_session_for_a_carried_player():
    # A Player carried into a fresh session must learn the new Game Code and
    # phase without re-joining; that is what the leading state message is for.
    session = GameSession("NEXT")
    init = attach_messages(SessionSnapshot.of(session), ViewerRole.PLAYER)
    assert init[0]["type"] == "state"
    assert init[0]["code"] == "NEXT"
    assert init[0]["state"] == GameState.WAITING.value


def test_generated_names_do_not_repeat():
    # Bots leave the name to the backend, so the generator has to disambiguate
    # itself: nobody is there to answer a refusal.
    roster = Roster(name_source=lambda: "Racer")
    assert roster.open("a").name == "Racer"
    assert roster.open("b").name == "Racer2"


def test_generated_name_skips_a_taken_one():
    roster = Roster(name_source=lambda: "Racer")
    roster.open("a", "Racer")
    roster.open("b", "Racer2")
    assert roster.open("c").name == "Racer3"


def test_a_requested_name_that_is_taken_is_refused():
    roster = Roster()
    roster.open("a", "Bolt")
    with pytest.raises(NameTaken):
        roster.open("b", "Bolt")


def test_names_are_unique_regardless_of_case():
    # Two seats reading "Bolt" and "bolt" look like one Player on the display.
    roster = Roster()
    roster.open("a", "Bolt")
    with pytest.raises(NameTaken):
        roster.open("b", "  bolt ")


def test_releasing_a_seat_frees_its_name():
    roster = Roster()
    roster.open("a", "Bolt")
    roster.release("a")
    assert roster.open("b", "Bolt").name == "Bolt"


def test_a_seat_may_keep_its_own_name_while_resuming():
    # A reconnect sends the name it already holds; that must not read as taken.
    roster = Roster()
    roster.open("a", "Bolt")
    roster.open("b", "Dash")
    assert roster.rename("a", "Bolt").name == "Bolt"
    assert roster.rename("a", "bolt").name == "bolt"


def test_renaming_onto_another_players_name_is_refused():
    roster = Roster()
    roster.open("a", "Bolt")
    roster.open("b", "Dash")
    with pytest.raises(NameTaken):
        roster.rename("b", "Bolt")
    assert roster.get("b").name == "Dash"


def test_a_blank_requested_name_is_ignored():
    # Nothing typed is not a name; the seat keeps (or is given) its own.
    roster = Roster(name_source=lambda: "Racer")
    assert roster.open("a", "   ").name == "Racer"
    assert roster.rename("a", "  ").name == "Racer"
