import random

from game import messages
from game.config import (
    CAMERA_DISTANCE,
    FINISH_X,
    GAME_DURATION_SECONDS,
    PLAYER_SPEED,
    TRACK_LENGTH,
)
from game.gamesession import GameSession


def make_session(lanes: int) -> GameSession:
    session = GameSession("TEST")
    for lane in range(lanes):
        session.register_player(f"p{lane}")
    session.prepare_obstacles()
    return session


def test_race_fits_inside_the_time_limit():
    # A racer who never stops must reach the Finish Line before the timer ends;
    # a Track long enough to run out the clock makes every race a no-winner draw.
    assert FINISH_X / PLAYER_SPEED < GAME_DURATION_SECONDS


def test_crates_reach_the_far_half_of_the_track():
    random.seed(1)
    session = make_session(2)
    for lane in session.obstacles:
        assert lane == sorted(lane)
        assert all(100 <= x <= FINISH_X - 100 for x in lane)
        # Placement density is per 1000 px, scaled to the Track, so the far half
        # of a longer Track is as populated as the near half.
        assert len(lane) == round(4 * FINISH_X / 1000)
        assert any(x > FINISH_X / 2 for x in lane)


def test_crates_keep_their_minimum_gap():
    session = make_session(2)
    for lane in session.obstacles:
        gaps = [b - a for a, b in zip(lane, lane[1:])]
        assert all(gap >= 60 for gap in gaps)


def test_one_boost_per_lane_per_half():
    session = make_session(2)
    halfway = FINISH_X // 2
    for lane in session.powerups:
        xs = [powerup["x"] for powerup in lane]
        assert len(xs) == 2
        assert 120 <= xs[0] < halfway
        assert halfway < xs[1] <= FINISH_X - 20


def test_world_carries_the_whole_track_geometry():
    # Clients draw the Finish gate and place the camera from these fields; a
    # client that keeps its own copy of the Track drifts the moment it changes.
    world = messages.world([])
    assert world["track_length"] == TRACK_LENGTH
    assert world["finish_x"] == FINISH_X
    assert world["catch_up_distance"] == CAMERA_DISTANCE
