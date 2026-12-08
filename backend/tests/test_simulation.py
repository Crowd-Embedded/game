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
    PLAYER_COLORS,
    PLAYER_SPEED,
    POWERUP_TYPES,
    TRACK_LENGTH,
    WALL_HEIGHT,
    jump_apex,
)
from game.gamesession import GameSession
from game.powerups import POWERUP_EFFECTS
from game.race import covers, lane_order
from game.roster import PlayerSeat


def make_session(players: int) -> GameSession:
    session = GameSession("TEST")
    for i in range(players):
        session.register_player(
            PlayerSeat(
                client_id=f"p{i}",
                name=f"p{i}",
                color=PLAYER_COLORS[i % len(PLAYER_COLORS)],
            )
        )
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


def test_apply_action_is_ignored_before_playing():
    # Input intent is recorded only during PLAYING; a Jump queued while the
    # session is still WAITING must not lift the racer.
    session = make_session(1)
    player = next(iter(session.players))
    asyncio.run(session.apply_action(player.participant_id, actions.JUMP))
    assert player.vy == 0
    assert player.y == 0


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
