"""The Race: Track layout, racers and the fixed-timestep rules.

The Game Session around it owns sockets, the Game State machine, timing and the
broadcast. Everything that happens between ticks -- movement, effects, Obstacle
and powerup crossings, Pack Collisions, Elimination and the result -- lives here,
so the rules can be driven without a socket or an event loop.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from enum import StrEnum

from game import actions
from game.config import (
    CAMERA_DISTANCE,
    CRATE_HEIGHT,
    FINISH_X,
    JUMP_GRAVITY,
    JUMP_VELOCITY,
    LANES,
    OBSTACLE_CELLS_PER_1000,
    OBSTACLE_MIN_GAP,
    OBSTACLE_SLOW_FACTOR,
    OBSTACLE_SLOW_SECONDS,
    PACK_REACH,
    PACK_SLOW_FACTOR,
    PACK_SLOW_SECONDS,
    PLAYER_SPEED,
    POWERUP_BOOST_FACTOR,
    START_X,
    WALL_HEIGHT,
    WALL_SHARE,
)
from game.participant import ParticipantSet, Player
from game.powerups import POWERUP_EFFECTS


class FinishReason(StrEnum):
    FINISH = "finish"
    LAST_STANDING = "last_standing"
    TIME_LIMIT = "time_limit"
    ABORTED = "aborted"


@dataclass(frozen=True)
class RaceOutcome:
    winner: dict | None
    reason: FinishReason


@dataclass(frozen=True)
class RaceStep:
    eliminated: tuple[Player, ...] = ()
    outcome: RaceOutcome | None = None


def covers(obstacle: dict, lane: int) -> bool:
    """Whether an Obstacle stands in this Lane."""
    return obstacle["lane"] <= lane < obstacle["lane"] + obstacle["span"]


class Race:
    def __init__(self, players: ParticipantSet):
        self._players = players
        self._obstacles: list[dict] = []
        self._powerups: list[dict] = []
        self._winner: dict | None = None
        self._outcome_reported = False

    def prepare(self) -> None:
        """Lay Crates and Walls along the Track, plus one boost per Lane per half.

        Obstacles are a single event stream down the Track, not one stream per Lane: a
        Wall spans two adjacent Lanes at one x, so Lanes cannot be placed in isolation.
        Emitting one event at a time also makes "some Lane is always free" true by
        construction, because nothing else can stand at that x.
        """
        scale = FINISH_X / 1000
        cells = round(OBSTACLE_CELLS_PER_1000 * scale)
        walls = round(cells * WALL_SHARE / 2)
        kinds = ["wall"] * walls + ["crate"] * (cells - 2 * walls)

        first, last = 100, FINISH_X - 100
        span = max(0, last - first)
        # One event per step, and never two within OBSTACLE_MIN_GAP of each other.
        step = span / max(1, len(kinds))
        if step and step < OBSTACLE_MIN_GAP:
            kinds = kinds[: max(1, int(span // OBSTACLE_MIN_GAP) + 1)]
            step = span / len(kinds)
        random.shuffle(kinds)

        self._obstacles = []
        jitter = max(0.0, (step - OBSTACLE_MIN_GAP) / 2 - 1)
        for i, kind in enumerate(kinds):
            crate = kind == "crate"
            x = first + i * step + random.uniform(-jitter, jitter)
            lane = random.randint(1, LANES if crate else LANES - 1)
            self._obstacles.append(
                {
                    "id": i,
                    "kind": kind,
                    "x": int(round(min(last, max(first, x)))),
                    "lane": lane,
                    "span": 1 if crate else 2,
                    "height": CRATE_HEIGHT if crate else WALL_HEIGHT,
                }
            )

        # One boost powerup per Lane on each half of the track.
        halfway = FINISH_X // 2
        self._powerups = []
        for lane in range(1, LANES + 1):
            for x in (
                random.randint(120, halfway - 20),
                random.randint(halfway + 20, FINISH_X - 20),
            ):
                self._powerups.append(
                    {
                        "id": len(self._powerups),
                        "type": "boost",
                        "x": x,
                        "lane": lane,
                    }
                )

    @property
    def obstacles(self) -> list[dict]:
        return self._obstacles

    @property
    def powerups(self) -> list[dict]:
        """The powerups still on the Track."""
        return [p for p in self._powerups if not p.get("collected")]

    @property
    def all_powerups(self) -> list[dict]:
        """Every powerup, collected ones included, for a `world` frame."""
        return self._powerups

    @property
    def winner(self) -> dict | None:
        return self._winner

    def request(self, player: Player, action: str) -> None:
        """Record one input intent; movement happens in `step`."""
        effect = POWERUP_EFFECTS.get(action)
        if effect is not None:
            if player.powerups.get(action, 0) <= 0:
                return
            if effect(player):
                player.powerups[action] -= 1
            return
        target = actions.lane_step(player.lane, action, LANES)
        if target is not None:
            player.move_lane(target)
            return
        if not actions.is_jump(action):
            return
        if player.y > 0 or player.vy > 0:
            return  # already in the air; a jump cannot stack
        player.vy = JUMP_VELOCITY

    def step(self, dt: float) -> RaceStep:
        """Advance every racer one fixed timestep and report the consequences."""
        for player in self._players:
            if player.eliminated:
                continue
            # Tick active effects down first, then let what remains shape this
            # tick's speed. Racing and finished racers share this one pipeline.
            if player.slow_timer > 0:
                player.slow_timer = max(0.0, player.slow_timer - dt)
                if player.slow_timer == 0:
                    player.slow_factor = 1.0
            if player.boost_timer > 0:
                player.boost_timer = max(0.0, player.boost_timer - dt)
            speed = PLAYER_SPEED
            if player.boost_timer > 0:
                speed *= POWERUP_BOOST_FACTOR
            if player.slow_timer > 0:
                speed *= player.slow_factor

            old_x = player.x
            finished = player.finished
            # A finished racer keeps running a little past the line and lands the
            # jump, but the Track's Obstacles and powerups no longer apply.
            max_x = FINISH_X + 60 if finished else FINISH_X
            x, _ = actions.moved(
                player.position, actions.AUTO_RUN, dt, speed, START_X, max_x
            )
            if not finished:
                # An Obstacle in this Lane slows a racer who crosses it at or
                # below its height, so a Crate is jumped and a Wall never is.
                for obstacle in self._obstacles:
                    if obstacle["id"] in player.hit_obstacles:
                        continue
                    if not covers(obstacle, player.lane):
                        continue
                    ox = obstacle["x"]
                    if old_x < ox <= x or (x >= ox and old_x < ox):
                        player.hit_obstacles.add(obstacle["id"])
                        if player.y < obstacle["height"]:
                            player.apply_slow(
                                OBSTACLE_SLOW_FACTOR, OBSTACLE_SLOW_SECONDS
                            )
                # Crossing a powerup in this Lane grants a charge.
                for pw in self._powerups:
                    if pw["id"] in player.hit_powerups:
                        continue
                    if pw["lane"] != player.lane:
                        continue
                    ox = pw["x"]
                    if old_x < ox <= x or (x >= ox and old_x < ox):
                        player.hit_powerups.add(pw["id"])
                        ptype = pw["type"]
                        player.powerups[ptype] = player.powerups.get(ptype, 0) + 1
                        # Mark collected so the display removes it.
                        pw["collected"] = True
                        pw["collected_by"] = player.participant_id
            player.move((x, self._stepped_height(player, dt)))
            if not finished and player.x >= FINISH_X:
                player.finished = True
                if self._winner is None:
                    self._winner = {
                        "id": player.participant_id,
                        "name": player.name,
                        "color": player.color,
                    }

        self._resolve_pack_collisions()
        if self._winner is not None:
            # End the race once the winner is on the ground past the finish line.
            winner = self._players.get(self._winner["id"])
            if (
                not self._outcome_reported
                and winner is not None
                and winner.finished
                and winner.y <= 0
                and winner.x >= FINISH_X + 40
            ):
                self._outcome_reported = True
                return RaceStep(outcome=RaceOutcome(self._winner, FinishReason.FINISH))
            return RaceStep()

        eliminated = tuple(self._drop_laggards())
        standing = [
            player
            for player in self._players
            if not player.eliminated and not player.finished
        ]
        outcome = None
        if eliminated and len(standing) == 1:
            # Everyone else fell out of frame: the last one standing wins the
            # race right here -- there is nobody left to race.
            survivor = standing[0]
            if self._winner is None:
                self._winner = {
                    "id": survivor.participant_id,
                    "name": survivor.name,
                    "color": survivor.color,
                }
            if not self._outcome_reported:
                self._outcome_reported = True
                outcome = RaceOutcome(self._winner, FinishReason.LAST_STANDING)
        return RaceStep(eliminated=eliminated, outcome=outcome)

    def players_state(self) -> list[dict]:
        result = []
        for player in self._players:
            result.append(
                {
                    "id": player.participant_id,
                    "name": getattr(player, "name", ""),
                    "x": player.x,
                    "y": player.y,
                    "lane": player.lane,
                    "color": player.color,
                    "finished": getattr(player, "finished", False),
                    "eliminated": getattr(player, "eliminated", False),
                    "slow": getattr(player, "slow_timer", 0.0) > 0,
                    "powerups": dict(getattr(player, "powerups", {}) or {}),
                    "boosting": getattr(player, "boost_timer", 0.0) > 0,
                }
            )
        return result

    def _resolve_pack_collisions(self) -> None:
        """Two racers in one Lane: slow both, then split them across the two Lanes.

        The Lane the mover came from counts as one of the two, so a Lane Change can be
        thrown back. Running after movement means the pair really is at the same x, and
        the split always leaves the Lane exclusive again — a third racer in the target
        Lane simply collides on the next tick.
        """
        racers = [p for p in self._players if not p.eliminated and not p.finished]
        for i, first in enumerate(racers):
            for second in racers[i + 1 :]:
                if first.lane != second.lane:
                    continue
                if abs(first.x - second.x) > PACK_REACH:
                    continue
                self._scramble(first, second)

    def _scramble(self, first: Player, second: Player) -> None:
        lane = first.lane
        for racer in (first, second):
            racer.apply_slow(PACK_SLOW_FACTOR, PACK_SLOW_SECONDS)
        origin = first.lane_from
        if origin is None or origin == lane:
            origin = second.lane_from
        if origin is None or origin == lane:
            origin = self._spare_lane(lane)
        if origin is None:
            return  # the Track is full; try again next tick
        keep, send = (first, second) if random.random() < 0.5 else (second, first)
        keep.lane, keep.lane_from = lane, None
        send.lane, send.lane_from = origin, lane

    def _spare_lane(self, lane: int) -> int | None:
        """A Lane nobody holds, hugging the one being vacated when possible."""
        held = {p.lane for p in self._players if not p.eliminated}
        for candidate in (lane - 1, lane + 1):
            if 1 <= candidate <= LANES and candidate not in held:
                return candidate
        for candidate in lane_order():
            if candidate != lane and candidate not in held:
                return candidate
        return None

    def _stepped_height(self, player: Player, dt: float) -> float:
        """Integrate one tick of jump physics; 0 is the ground."""
        if player.y <= 0 and player.vy <= 0:
            return 0.0
        player.vy -= JUMP_GRAVITY * dt
        y = player.y + player.vy * dt
        if y <= 0:
            player.vy = 0.0
            return 0.0
        return y

    def _drop_laggards(self) -> list[Player]:
        """Eliminate everyone the chase camera has left behind."""
        standing = [
            player
            for player in self._players
            if not player.eliminated and not player.finished
        ]
        if len(standing) <= 1:
            return []
        cut = max(player.x for player in standing) - CAMERA_DISTANCE
        dropped = [player for player in standing if player.x < cut]
        for player in dropped:
            player.eliminated = True
        return dropped


def lane_order(lanes: int = LANES) -> list[int]:
    """Lanes from the middle outwards: 3, 4, 2, 5, 1, 6 for six.

    A small pack starts centred rather than hugging Lane 1, and starting Lanes stay a
    function of join order (the order Players are walked when seats are carried).
    """
    middle = (lanes + 1) / 2
    return sorted(range(1, lanes + 1), key=lambda lane: (abs(lane - middle), lane))
