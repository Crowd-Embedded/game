import asyncio

from fastapi import HTTPException

from api.player import JoinRequest, join
from game.gamemanager import GameManager


def _play(joins: list[str | None]):
    """Run a few joins against a live Game Manager and return what came back.

    The handler is called directly rather than over HTTP: the join contract is
    the seat it opens and the refusal it raises, and the backend has no httpx
    test client dependency.
    """

    async def scenario():
        manager = GameManager(result_seconds=0)
        manager.prepare_next_game()
        code = manager.current_code
        results = []
        for name in joins:
            try:
                results.append(await join(JoinRequest(code=code, name=name), manager))
            except HTTPException as refusal:
                results.append(refusal)
        return results

    return asyncio.run(scenario())


def test_join_refuses_a_name_another_player_holds():
    # A Player types their name on the phone; the answer has to say the name is
    # taken rather than quietly putting two "Bolt"s on the display.
    first, refused = _play(["Bolt", " bolt "])
    assert refused.status_code == 409
    assert "taken" in refused.detail
    assert first["name"] == "Bolt"


def test_join_names_unnamed_players_distinctly():
    # Bots send no name at all, so four of them must still end up as four seats.
    joined = _play([None, None, None, None])
    assert len({seat["name"] for seat in joined}) == 4


def test_a_resumed_seat_keeps_its_own_name():
    # A reconnecting client sends the name it already holds; that is not a
    # duplicate of itself.
    async def scenario():
        manager = GameManager(result_seconds=0)
        manager.prepare_next_game()
        code = manager.current_code
        first = await join(JoinRequest(code=code, name="Bolt"), manager)
        again = await join(
            JoinRequest(code=code, name="bolt", client_id=first["client_id"]), manager
        )
        return first, again

    first, again = asyncio.run(scenario())
    assert again["client_id"] == first["client_id"]
    assert again["name"] == "bolt"


def test_join_refuses_a_name_that_is_taken_during_a_countdown():
    # The refusal has to survive the window where joining is still allowed.
    joined = _play(["Zip", "Nudge", "zip"])
    assert joined[0]["status"] == "waiting"
    assert joined[1]["status"] == "countdown"
    assert joined[2].status_code == 409
