from __future__ import annotations

from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass

from game.config import PLAYER_COLORS, generate_name


@dataclass
class PlayerSeat:
    """A Player's identity, remembered across Game Sessions.

    The Game Lifecycle owns seats; a Game Session owns the racing state. A seat
    is what makes a Player keep their colour and name when the next Game Code is
    generated, even though the session around them is brand new.
    """

    client_id: str
    name: str
    color: str
    ready: bool = True


class NameTaken(Exception):
    """A Player asked for a name another seat is already racing under."""


class Roster:
    """The Players the Game Lifecycle remembers between Game Sessions."""

    def __init__(
        self,
        colors: Sequence[str] = PLAYER_COLORS,
        name_source: Callable[[], str] = generate_name,
    ):
        self._colors = tuple(colors)
        self._name_source = name_source
        self._seats: dict[str, PlayerSeat] = {}

    def __len__(self) -> int:
        return len(self._seats)

    def __iter__(self) -> Iterator[PlayerSeat]:
        return iter(self._seats.values())

    def get(self, client_id: str) -> PlayerSeat | None:
        return self._seats.get(client_id)

    def open(self, client_id: str, name: str | None = None) -> PlayerSeat:
        """Seat a Player, keeping the name they asked for or naming them.

        A requested name is taken literally: if another seat already holds it the
        join is refused, so the Player can pick a different one. A generated name
        is never refused, because nobody chose it.
        """
        name = self._requested_name(name) if name and name.strip() else None
        seat = PlayerSeat(
            client_id=client_id,
            name=name or self._free_name(),
            color=self._free_color(),
        )
        self._seats[client_id] = seat
        return seat

    def rename(self, client_id: str, name: str | None) -> PlayerSeat | None:
        """Give a seat a new name, refusing one another seat already holds."""
        seat = self._seats.get(client_id)
        if seat is None or not name or not name.strip():
            return seat
        seat.name = self._requested_name(name, exclude=client_id)
        return seat

    def name_taken(self, name: str, exclude: str | None = None) -> bool:
        """Whether a seat other than `exclude` already answers to this name.

        Compared case-insensitively: "Bolt" and "bolt" would read as the same
        Player on the Spectator display.
        """
        wanted = name.strip().casefold()
        return any(
            seat.client_id != exclude and seat.name.strip().casefold() == wanted
            for seat in self._seats.values()
        )

    def _requested_name(self, name: str, exclude: str | None = None) -> str:
        name = name.strip()
        if self.name_taken(name, exclude=exclude):
            raise NameTaken(name)
        return name

    def _free_name(self) -> str:
        # The generated pool is small enough that two Players can draw the same
        # name; a suffix keeps them apart and always terminates because each
        # attempt only tries the names not yet taken.
        base = self._name_source()
        if not self.name_taken(base):
            return base
        for number in range(2, len(self._seats) + 3):
            candidate = f"{base}{number}"
            if not self.name_taken(candidate):
                return candidate
        return f"{base}{len(self._seats) + 2}"

    def release(self, client_id: str) -> PlayerSeat | None:
        return self._seats.pop(client_id, None)

    def mark_ready(self, client_id: str) -> PlayerSeat | None:
        seat = self._seats.get(client_id)
        if seat is not None:
            seat.ready = True
        return seat

    def mark_unready(self, client_id: str) -> None:
        seat = self._seats.get(client_id)
        if seat is not None:
            seat.ready = False

    def _free_color(self) -> str:
        # Colours are per seat, not per session position, so a Player keeps the
        # same dot in the legend from one race to the next. A new Player takes
        # the first colour nobody is using rather than colliding with a seat.
        used = {seat.color for seat in self._seats.values()}
        for color in self._colors:
            if color not in used:
                return color
        return self._colors[len(self._seats) % len(self._colors)]
