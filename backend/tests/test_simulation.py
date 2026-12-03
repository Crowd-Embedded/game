import asyncio
import random

from game import actions, messages
from game.config import (
    CAMERA_DISTANCE,
    CRATE_HEIGHT,
    FINISH_X,
    GAME_DURATION_SECONDS,
    LANES,
    OBSTACLE_CELLS_PER_1000,
    OBSTACLE_MIN_GAP,
    PACK_SLOW_SECONDS,
    PLAYER_SPEED,
    POWERUP_TYPES,
    TRACK_LENGTH,
    WALL_HEIGHT,
    jump_apex,
)
from game.gamesession import GameSession, covers, lane_order
from game.gamestate import GameState
from game.powerups import POWERUP_EFFECTS


def make_session(players: int) -> GameSession:
    session = GameSession("TEST")
    for i in range(players):
        session.register_player(f"p{i}")
    session.prepare_obstacles()
    return session


def test_race_fits_inside_the_time_limit():
    # A racer who never stops must reach the Finish Line before the timer ends;
    # a Track long enough to run out the clock makes every race a no-winner draw.
    assert FINISH_X / PLAYER_SPEED < GAME_DURATION_SECONDS


def test_obstacles_cover_the_whole_track_at_the_shipped_density():
    random.seed(1)
    session = make_session(2)
    obstacles = session.obstacles
    # Density is per 1000 px of Track and scaled to its length, so the far half of a
    # longer Track is as populated as the near half.
    assert sum(obstacle["span"] for obstacle in obstacles) == round(
        OBSTACLE_CELLS_PER_1000 * FINISH_X / 1000
    )
    assert all(100 <= obstacle["x"] <= FINISH_X - 100 for obstacle in obstacles)
    assert any(obstacle["x"] > FINISH_X / 2 for obstacle in obstacles)
    assert {obstacle["kind"] for obstacle in obstacles} <= {"crate", "wall"}


def test_obstacles_keep_their_minimum_gap():
    random.seed(2)
    session = make_session(6)
    xs = [obstacle["x"] for obstacle in session.obstacles]
    assert xs == sorted(xs)
    gaps = [b - a for a, b in zip(xs, xs[1:])]
    assert all(gap >= OBSTACLE_MIN_GAP for gap in gaps)


def test_no_point_on_the_track_blocks_every_lane():
    # A Wall spans two adjacent Lanes. One event at a time plus a span shorter than the
    # Track means there is always a Lane to escape into, whatever the player count.
    random.seed(3)
    session = make_session(6)
    xs = [obstacle["x"] for obstacle in session.obstacles]
    assert len(xs) == len(set(xs))
    for obstacle in session.obstacles:
        assert 1 <= obstacle["span"] < LANES
        assert 1 <= obstacle["lane"] <= LANES - obstacle["span"] + 1
        assert covers(obstacle, obstacle["lane"])
        assert not covers(obstacle, obstacle["lane"] + obstacle["span"])


def test_a_crate_is_jumpable_and_a_wall_is_not():
    apex = jump_apex()
    assert CRATE_HEIGHT < apex < WALL_HEIGHT
    assert WALL_HEIGHT == 2 * CRATE_HEIGHT
    # The apex is what makes the rule true, so pin it: retuning the jump either makes
    # Walls jumpable or makes Crates nearly impossible.
    assert abs(apex - 12.0) < 0.1


def test_one_boost_per_lane_per_half():
    random.seed(4)
    session = make_session(2)
    halfway = FINISH_X // 2
    assert len(session.powerups) == 2 * LANES
    for lane in range(1, LANES + 1):
        xs = sorted(p["x"] for p in session.powerups if p["lane"] == lane)
        assert len(xs) == 2
        assert 120 <= xs[0] < halfway < xs[1] <= FINISH_X - 20


def test_the_start_grid_fills_from_the_middle_out():
    session = make_session(4)
    assert sorted(player.lane for player in session.players) == [2, 3, 4, 5]
    assert lane_order(LANES) == [3, 4, 2, 5, 1, 6]


def test_a_lane_change_moves_exactly_one_lane_and_the_edges_hold():
    assert actions.lane_step(3, actions.RIGHT, LANES) == 4
    assert actions.lane_step(3, actions.LEFT, LANES) == 2
    # Stepping off the Track is ignored, not wrapped.
    assert actions.lane_step(1, actions.LEFT, LANES) is None
    assert actions.lane_step(LANES, actions.RIGHT, LANES) is None
    assert actions.lane_step(3, actions.JUMP, LANES) is None


def test_a_player_can_leave_its_starting_lane():
    session = make_session(2)
    session._state = GameState.PLAYING
    player = next(iter(session.players))
    start = player.lane
    asyncio.run(session.apply_action(player.participant_id, actions.RIGHT))
    assert player.lane == start + 1
    asyncio.run(session.apply_action(player.participant_id, actions.LEFT))
    assert player.lane == start


def test_switching_into_a_racer_slows_both_and_splits_the_two_lanes():
    random.seed(5)
    session = make_session(2)
    session._state = GameState.PLAYING
    session._obstacles = []  # isolate the Pack Collision from Crates
    session._powerups = []
    first, second = list(session.players)
    origin, target = second.lane, first.lane
    second.move_lane(target)
    second.x = first.x
    assert second.lane == first.lane

    session._step_players(0.0)

    # Both are slowed for the same duration, and they no longer share a Lane.
    assert first.slow_timer == PACK_SLOW_SECONDS
    assert second.slow_timer == PACK_SLOW_SECONDS
    assert first.lane != second.lane
    # The two Lanes handed out are the one switched to and the one switched from.
    assert {first.lane, second.lane} == {target, origin}


def test_racers_in_one_lane_but_far_apart_never_collide():
    session = make_session(2)
    session._state = GameState.PLAYING
    session._obstacles = []
    session._powerups = []
    first, second = list(session.players)
    second.move_lane(first.lane)
    second.x = first.x + 500

    session._step_players(0.0)

    assert first.slow_timer == 0
    assert second.slow_timer == 0


def test_world_carries_the_whole_track_geometry():
    # Clients draw the Finish gate, place the camera and lay out the Lanes from these
    # fields; a client that keeps its own copy of the Track drifts the moment it changes.
    world = messages.world([])
    assert world["track_length"] == TRACK_LENGTH
    assert world["finish_x"] == FINISH_X
    assert world["catch_up_distance"] == CAMERA_DISTANCE
    assert world["lanes"] == LANES


def test_world_carries_each_racers_lane():
    session = make_session(2)
    assert {player["lane"] for player in session.players_state()} == {3, 4}


def test_every_powerup_type_has_an_effect():
    # `world` reports counts for exactly the types a client can spend, so the two
    # registries must not drift apart.
    assert set(POWERUP_EFFECTS) == set(POWERUP_TYPES)


def test_a_boost_charge_is_spent_once_and_refused_while_boosting():
    session = make_session(1)
    session._state = GameState.PLAYING
    player = next(iter(session.players))
    player.powerups["boost"] = 1

    asyncio.run(session.apply_action(player.participant_id, "boost"))
    assert player.powerups["boost"] == 0
    assert player.boost_timer > 0

    # A fresh charge cannot be spent while the first boost is still running.
    player.powerups["boost"] = 1
    asyncio.run(session.apply_action(player.participant_id, "boost"))
    assert player.powerups["boost"] == 1


def test_a_powerup_action_needs_a_charge():
    session = make_session(1)
    session._state = GameState.PLAYING
    player = next(iter(session.players))

    asyncio.run(session.apply_action(player.participant_id, "boost"))
    assert player.boost_timer == 0
