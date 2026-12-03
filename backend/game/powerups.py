"""Powerup effects: what spending a charge does, keyed by the powerup type.

The type string is the wire name in both directions — the key a count is reported
under in `world.players[].powerups`, and the action a client sends to spend one. A
new type is a row in `POWERUP_EFFECTS` plus a name in `POWERUP_TYPES`; a test keeps
the two in step.
"""

from collections.abc import Callable

from game.config import POWERUP_BOOST_DURATION
from game.participant import Player


def use_boost(player: Player) -> bool:
    """Spend a charge on a speed boost. Refused while one is already running."""
    if player.boost_timer > 0:
        return False
    player.boost_timer = POWERUP_BOOST_DURATION
    return True


# Returning False means "cannot be spent right now"; the charge is then kept.
POWERUP_EFFECTS: dict[str, Callable[[Player], bool]] = {
    "boost": use_boost,
}
