import random

MAX_PLAYERS = 6
MIN_PLAYERS_TO_START = 2
COUNTDOWN_SECONDS = 5
GAME_DURATION_SECONDS = 60
TRACK_LENGTH = 2000
FINISH_X = 2000
START_X = 0
START_Y = 0
PLAYER_SPEED = 120.0  # every racer runs forward at this speed on its own
# Every Track is LANES wide whatever the number of Players: a Wall needs a Lane to
# escape into, so a two-Player race cannot run on a two-Lane road (ADR-0001).
LANES = 6
# A Jump clears a Crate (8 px) and never a Wall (16 px): the apex has to land between
# the two, which is why it is 58 and not 60 (ADR-0002).
JUMP_VELOCITY = 58.0  # upward speed of a jump, pixels per second
JUMP_GRAVITY = 140.0  # pulls a jumping racer back down
JUMP_BOOST = 0.0  # reserved: a future powerup may grant airborne speed; jumping alone must not help
CRATE_HEIGHT = 8.0  # world px; a racer crossing it at or below this height is slowed
WALL_HEIGHT = 16.0  # twice a Crate, above the Jump apex, so no Jump clears it
OBSTACLE_SLOW_FACTOR = 0.4  # speed multiplier while slowed by a crate or wall
OBSTACLE_SLOW_SECONDS = 0.6  # how long an obstacle slows a racer
# Obstacle density is expressed in lane-cells per 1000 px of Track and scaled to its
# length, so a longer Track keeps the same rhythm. A Crate is one cell, a Wall two.
# 14 is roughly 60% of the 24 cells the per-lane placement used to scatter.
OBSTACLE_CELLS_PER_1000 = 14
WALL_SHARE = 0.33  # fraction of those cells spent on Walls, which cost 2 cells each
OBSTACLE_MIN_GAP = 60  # world px between consecutive obstacles of any kind
# A Pack Collision is racer against racer, tuned apart from obstacles so its feel can
# move without changing obstacle difficulty.
PACK_SLOW_FACTOR = 0.4
PACK_SLOW_SECONDS = 0.6
PACK_REACH = 6.0  # world px of x-overlap within which two racers in one Lane collide
# Powerups: a racer who picks one up gains a charge; using it grants a
# short speed boost. Designed as a registry so more types can be added.
POWERUP_BOOST_DURATION = 1.0  # seconds of boosted speed
POWERUP_BOOST_FACTOR = 1.5  # speed multiplier while boosted
POWERUP_TYPES = ("boost",)
# The chase camera trails the leader by this many pixels; anything it leaves
# behind is eliminated from the race.
CAMERA_DISTANCE = 100.0
RESULT_SECONDS = 6  # how long the winner is shown before the next race
TICK_RATE = 60  # Hz
TICK_INTERVAL = 1.0 / TICK_RATE
SNAPSHOT_RATE = 30  # Hz, world broadcasts per second
PLAYER_COLORS = [
    "#00ff88",
    "#00ccff",
    "#ffaa00",
    "#ff4444",
    "#cc44ff",
    "#ff66cc",
    "#44ff66",
    "#ffff44",
    "#44aaff",
    "#ff8844",
]

ADJECTIVES = [
    "Swift",
    "Bold",
    "Rapid",
    "Brave",
    "Quick",
    "Sharp",
    "Wild",
    "Cool",
    "Fast",
    "Bright",
]
NOUNS = [
    "Fox",
    "Wolf",
    "Hawk",
    "Bear",
    "Lion",
    "Tiger",
    "Racer",
    "Bolt",
    "Dash",
    "Storm",
]


def jump_apex() -> float:
    """How high a Jump actually gets, in world px.

    Jump-over-the-Crate / never-over-the-Wall only holds while the apex sits between
    CRATE_HEIGHT and WALL_HEIGHT, so retuning either jump constant moves the game rule.
    """
    return JUMP_VELOCITY**2 / (2 * JUMP_GRAVITY)


def generate_name() -> str:
    return f"{random.choice(ADJECTIVES)}{random.choice(NOUNS)}"
