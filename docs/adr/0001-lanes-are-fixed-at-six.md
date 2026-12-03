# Lanes are fixed at six, independent of the number of Players

A Track always has six Lanes, even when two Players race on it. Before this, the number
of Lanes equalled the number of Players, so a two-Player race ran on a two-Lane Track.
That is incompatible with a Wall, which spans two adjacent Lanes and cannot be jumped: on
a two-Lane Track a Wall would block the Track completely. Fixed Lanes also stop the road
resizing while Players are still joining, and make a Player's Lane a property of that
Player rather than a consequence of join order.

## Considered Options

- **Lanes = Players** (the previous behaviour): rejected because Walls would be
  impassable in small races.
- **`max(3, player_count)`**: rejected as a half-measure — the Track would still resize
  mid-session, and a three-Lane race leaves a Wall with only one Lane to escape into, so
  Walls would be near-unavoidable.

## Consequences

`MAX_PLAYERS` and `LANES` are both six, which is a coincidence of tuning rather than a
rule: changing `MAX_PLAYERS` must not change `LANES` unless Walls change too. Empty Lanes
are normal and expected; the display always draws six.
