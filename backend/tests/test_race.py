import random

from game import actions
from game.config import (
    CRATE_HEIGHT,
    FINISH_X,
    JUMP_VELOCITY,
    LANES,
    OBSTACLE_SLOW_SECONDS,
    PACK_SLOW_SECONDS,
    POWERUP_BOOST_DURATION,
    WALL_HEIGHT,
)
from game.participant import ParticipantSet, Player
from game.race import FinishReason, Race


def make_race(players: int, prepare: bool = False) -> tuple[Race, ParticipantSet]:
    """A Race over a fresh ParticipantSet, with Players spread over the Lanes."""
    group = ParticipantSet(Player)
    for i in range(players):
        group.add(f"p{i}", color="#ffffff", name=f"p{i}", lane=i + 1)
    race = Race(group)
    if prepare:
        race.prepare()
    return race, group


def create_player_race(lane: int = 1) -> tuple[Race, Player]:
    race, group = make_race(1)
    player = next(iter(group))
    player.lane = lane
    return race, player


def test_a_lane_change_moves_exactly_one_lane_and_the_edges_hold():
    race, player = create_player_race(lane=3)

    race.request(player, actions.RIGHT)
    assert player.lane == 4
    race.request(player, actions.LEFT)
    assert player.lane == 3

    # Stepping off the Track is ignored, not wrapped.
    player.lane = 1
    race.request(player, actions.LEFT)
    assert player.lane == 1
    player.lane = LANES
    race.request(player, actions.RIGHT)
    assert player.lane == LANES


def test_a_jump_cannot_stack_mid_air():
    race, player = create_player_race()

    race.request(player, actions.JUMP)
    assert player.vy == JUMP_VELOCITY

    race.request(player, actions.JUMP)
    assert player.vy == JUMP_VELOCITY

    # Being above the ground is enough to refuse a second jump, even at rest.
    player.vy = 0.0
    player.y = 5.0
    race.request(player, actions.JUMP)
    assert player.vy == 0.0


def test_a_jump_clears_a_crate():
    random.seed(11)
    race, group = make_race(1, prepare=True)
    player = next(iter(group))
    crate = next(obstacle for obstacle in race.obstacles if obstacle["kind"] == "crate")
    assert crate["height"] == CRATE_HEIGHT

    player.lane = crate["lane"]
    player.x = crate["x"] - 30
    race.request(player, actions.JUMP)
    while player.x < crate["x"]:
        race.step(1 / 60)

    assert player.slow_timer == 0


def test_a_jump_never_clears_a_wall():
    random.seed(12)
    race, group = make_race(1, prepare=True)
    player = next(iter(group))
    wall = next(obstacle for obstacle in race.obstacles if obstacle["kind"] == "wall")
    assert wall["height"] == WALL_HEIGHT

    player.lane = wall["lane"]
    player.x = wall["x"] - 30
    race.request(player, actions.JUMP)
    while player.x < wall["x"]:
        race.step(1 / 60)

    assert player.slow_timer == OBSTACLE_SLOW_SECONDS


def test_switching_into_a_racer_slows_both_and_splits_the_two_lanes():
    random.seed(5)
    race, group = make_race(2)
    first, second = list(group)
    origin, target = second.lane, first.lane
    second.move_lane(target)
    second.x = first.x
    assert second.lane == first.lane

    race.step(0.0)

    # Both are slowed for the same duration, and they no longer share a Lane.
    assert first.slow_timer == PACK_SLOW_SECONDS
    assert second.slow_timer == PACK_SLOW_SECONDS
    assert first.lane != second.lane
    # The two Lanes handed out are the one switched to and the one switched from.
    assert {first.lane, second.lane} == {target, origin}


def test_racers_in_one_lane_but_far_apart_never_collide():
    race, group = make_race(2)
    first, second = list(group)
    second.move_lane(first.lane)
    second.x = first.x + 500

    race.step(0.0)

    assert first.slow_timer == 0
    assert second.slow_timer == 0


def test_the_camera_eliminates_everyone_left_behind():
    race, group = make_race(4)
    leader, second, *laggards = list(group)
    leader.x, second.x = 500, 450
    for offset, player in enumerate(laggards):
        player.x = 300 - offset * 100

    step = race.step(0.0)

    assert set(step.eliminated) == set(laggards)
    assert all(player.eliminated for player in laggards)
    assert step.outcome is None


def test_a_racer_picks_up_a_boost_powerup():
    random.seed(7)
    race, group = make_race(1, prepare=True)
    player = next(iter(group))
    boost = min(race.powerups, key=lambda powerup: powerup["x"])
    player.lane = boost["lane"]
    player.x = boost["x"] - 1

    race.step(0.5)

    assert player.powerups.get("boost", 0) == 1
    assert all(powerup["id"] != boost["id"] for powerup in race.powerups)


def test_a_boost_charge_is_spent_once():
    race, player = create_player_race()
    player.powerups["boost"] = 1

    race.request(player, "boost")
    assert player.powerups["boost"] == 0
    assert player.boost_timer == POWERUP_BOOST_DURATION

    # A fresh charge cannot be spent while the first boost is still running.
    player.powerups["boost"] = 1
    race.request(player, "boost")
    assert player.powerups["boost"] == 1


def test_a_powerup_action_needs_a_charge():
    race, player = create_player_race()

    race.request(player, "boost")

    assert player.boost_timer == 0


def test_the_first_racer_past_the_finish_line_wins():
    race, group = make_race(2)
    first, second = list(group)
    first.x = FINISH_X - 1
    second.x = FINISH_X - 20

    race.step(1 / 60)

    assert first.finished
    assert not second.finished
    assert race.winner == {"id": "p0", "name": "p0", "color": "#ffffff"}


def test_the_race_finishes_when_the_winner_lands_past_the_line():
    race, player = create_player_race()
    player.x = FINISH_X - 1

    crossed = race.step(1 / 60)
    assert crossed.outcome is None
    assert player.finished
    assert race.winner is not None

    for _ in range(60):
        step = race.step(1 / 60)
        if step.outcome is not None:
            break

    assert step.outcome is not None
    assert step.outcome.reason is FinishReason.FINISH
    assert step.outcome.winner == race.winner

    # The outcome is reported once; the session ends the race from it.
    assert race.step(1 / 60).outcome is None


def test_the_last_racer_standing_wins():
    race, group = make_race(2)
    leader, laggard = list(group)
    leader.x = 500
    laggard.x = 300

    step = race.step(0.0)

    assert step.eliminated == (laggard,)
    assert step.outcome is not None
    assert step.outcome.reason is FinishReason.LAST_STANDING
    assert step.outcome.winner == race.winner
    assert step.outcome.winner["id"] == "p0"
