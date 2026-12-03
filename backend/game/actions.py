"""Input intent: the server runs every racer forward, the client only asks to move."""

JUMP = "jump"
LEFT = "left"
RIGHT = "right"
AUTO_RUN = 1.0

# A Lane Change press moves exactly one Lane; the value is the direction.
LANE_ACTIONS = {LEFT: -1, RIGHT: 1}


def is_jump(action: str) -> bool:
    return action == JUMP


def lane_step(lane: int, action: str, lanes: int) -> int | None:
    """Target Lane for a press, or None when it is not a Lane Change or leaves the Track.

    Stepping off either end is ignored rather than wrapping around, so the outermost
    Lane is a wall of the Track, not a door.
    """
    direction = LANE_ACTIONS.get(action)
    if direction is None:
        return None
    target = lane + direction
    if target < 1 or target > lanes:
        return None
    return target


def moved(
    position: tuple[float, float],
    direction: float,
    dt: float,
    speed: float,
    min_x: float,
    max_x: float,
) -> tuple[float, float]:
    x, y = position
    new_x = min(max_x, max(min_x, x + direction * speed * dt))
    return (new_x, y)
