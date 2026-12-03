# A Wall is un-jumpable because the Jump shrank, not because the Wall grew

A Wall is exactly twice the height of a Crate, and no Jump clears it. Under the original
Jump (`JUMP_VELOCITY` 60, `JUMP_GRAVITY` 140) the apex was 12.86 px, so a Wall twice a
Crate's height was always clearable — "twice as high" and "un-jumpable" were mutually
exclusive. We kept the ratio and moved the Jump: crates are 8 px, walls 16 px, and
`JUMP_VELOCITY` is 58, putting the apex at 12.0 px between them.

## Considered Options

- **Keep the Jump, raise the Wall to 16 px alone**: works, but the Wall then reads as
  nearly five times a Crate and the two-height vocabulary stops meaning anything.
- **Literal doubling of the old Crate (2 px → 4 px)**: would require halving the Jump to
  an apex of 3.5 px, turning a 0.86 s arc into a 0.45 s twitch.

## Consequences

The apex is 12.0 px, so a Player is above a Crate for only ~57 px of Track: one Jump no
longer clears two Crates 60 px apart. `CRATE_HEIGHT < apex < WALL_HEIGHT` is asserted in
the tests, because retuning gravity or jump velocity can silently make Walls jumpable
again.
