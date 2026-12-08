# AGENTS.md

## Commands

- Run server: `uvicorn main:app --reload --host 0.0.0.0 --port 8000`
- Check everything: `../scripts/check.sh` (lint, format, tests, app.js syntax)
- Run the tests alone: `pytest` from the repo root

## Conventions

- Python 3 with FastAPI + uvicorn
- All Python deps in `requirements.txt`
- Setup: `python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt`
- Game codes are 4 uppercase letters
- POST /api/v1/player/join accepts `{"code": "..."}` plus an optional `"name"`; a random name is generated when it is absent, and names are unique per seat (a generated repeat gets a number suffix). A requested name another seat already holds is refused with 409 and detail `That name is already taken`, compared case-insensitively; blank names fall back to a generated one
- POST /api/v1/player/join also accepts an optional `"client_id"`: a still-open seat is resumed with the same name and colour (used by a reconnecting client); naming your own seat again is allowed, naming another's is refused
- Colours come from the Player Seat, not from position in the session, so a Player who races again keeps the same colour
- The Game Session only seats a Player Seat: it copies the seat's client_id, name and colour and assigns the start Lane; it never invents a name or colour
- POST /api/v1/spectator/join returns spectator_id
- GET /api/v1/host returns the server's `hostname` and best-effort LAN `ip` (null when unknown), for the spectator HUD; `RACE_HOSTNAME` / `RACE_HOST_IP` override detection
- GET /api/v1/debug/state returns the live session (state, players, positions, winner, next_race_in, roster) — dev only
- WS /api/v1/player/ws/{client_id} receives JSON events: state, countdown_started, game_started, world, player_eliminated, game_ended, next_race_ready, left
- `state` is sent on every socket attach (including after a rotation), carrying the current Game Code, Game State and Player count, so a carried Player never re-joins just to learn the new code
- WS /api/v1/player/ws/{client_id} accepts `{"type": "action", "action": "jump"}`, `"left"`, `"right"` and `"boost"` during play; during the result window it accepts `"play_again"` (opt in to the next race) and `"leave"` (give up the seat)
- `game_ended` carries `next_race_in` (the seconds still left in the result window, counted down from the moment the session entered ENDED); `next_race_ready` carries `ready_count` / `player_count`
- One player socket survives session rotation: a Player who sends `play_again` is re-attached to the new session with the same client_id, name and colour. A Player who does not answer before rotation is released and receives `left`
- WS /api/v1/spectator/ws/{spectator_id} receives state, countdown_started, game_started, world, game_ended, next_race_ready, player_joined
- One spectator socket survives session rotation: it is re-attached to the new session automatically

## Simulation

- The rules below live in `game/race.py`; `game/gamesession.py` only drives them and owns the sockets, Game State and broadcast
- The server is authoritative: every racer runs forward on its own at `PLAYER_SPEED`; the inputs are a Lane Change (`left` / `right`), a jump, and a held boost charge (`game/actions.py`)
- A Track is always `LANES` (6) wide whatever the number of Players, because a Wall needs a Lane to escape into (ADR-0001). A Lane holds one racer; the start grid fills from the middle out
- A Lane Change steps exactly one Lane, instantly, at no speed cost, and is allowed mid-jump. Stepping off either end is ignored rather than wrapped
- Jumping is vertical only: `JUMP_VELOCITY` up, `JUMP_GRAVITY` down, no stacking mid-air. The apex sits between `CRATE_HEIGHT` and `WALL_HEIGHT` (ADR-0002), so a jump clears a Crate and never a Wall; it adds no speed of its own
- Every Obstacle carries a height and collides only when a racer crosses it at or below that height. Obstacles slow (`OBSTACLE_SLOW_FACTOR` for `OBSTACLE_SLOW_SECONDS`); a boost powerup multiplies speed for `POWERUP_BOOST_DURATION`. They are laid out as one event stream down the Track at `OBSTACLE_CELLS_PER_1000` lane-cells per 1000 px — a Crate spends one cell, a Wall two — with `OBSTACLE_MIN_GAP` between events, so no x is ever fully blocked
- A powerup is spent by sending its type name as the action (`"boost"`). `game/powerups.py` holds the effect table keyed by type and `POWERUP_TYPES` is the source of truth for which types exist; a test asserts the two agree, and an effect returns False when the charge cannot be spent yet (a boost is refused while one is running)
- Two racers in one Lane within `PACK_REACH` have a Pack Collision: both slow for `PACK_SLOW_SECONDS`, then a coin flip splits them between the Lane they are in and the one the mover came from, so a Lane Change can be thrown back. A third racer in the target Lane collides on the next tick
- 60 Hz fixed timestep (`TICK_RATE`), world snapshots broadcast at 30 Hz (`SNAPSHOT_RATE`, an exact tick multiple)
- The chase camera is also the kill line: any player more than `CAMERA_DISTANCE` behind the leader is eliminated — frozen, ignored by `apply_action`, and flagged `eliminated` in `players_state()`, announced with `player_eliminated`. An eliminated racer vacates its Lane, so it never blocks as an invisible Wall
- A race ends when the winning Player has landed past `FINISH_X` (+40 px), when only one un-eliminated player remains (that survivor wins immediately, with no victory lap), or at `GAME_DURATION_SECONDS` — the time limit ends the race with the current winner, or with none if nobody has crossed. Crossing the line only marks a Player `finished`; jumping is then ignored even if a client sends it
- Every ending is one transition, `GameSession.finish(outcome)`: it records the winner and ENDED time, enters ENDED, broadcasts the final `world` plus `game_ended` / `next_race_ready`, and sets `finished` once. The result window is measured from that ENDED time
- `world` carries `track_length`, `finish_x`, `catch_up_distance` and `lanes`, plus `players[].lane`; `obstacles` is a flat list of `{id, kind, x, lane, span, height}` with stable ids and `powerups` a flat list of `{id, type, x, lane}`. Every client draws the same geometry the server simulates and keeps no copy of its own
- Winning is decided on the server; `game_ended` carries `{id, name, color}` for the winner

## Layout

- `game/config.py` — tunables (speed, track length, rates, names, colours)
- `game/race.py` — Track layout, racers, fixed-timestep rules, Pack Collision, Elimination, winner and outcome
- `game/gamesession.py` — participant sockets, Game State transitions, timing and broadcast
- `game/attachment.py` — the initial Game Events for an attached socket and the one rotation/disconnect loop; Player and Spectator are the two role adapters over that contract
- `game/powerups.py` — the effect each powerup type has when its charge is spent
- `game/states.py` — WAITING / COUNTDOWN / PLAYING behaviour
- `game/roster.py` — Player Seats (name, colour, next-race opt-in) that outlive a session
- `game/gamemanager.py` — session rotation, the result window, carrying opted-in seats
- `api/` — HTTP join endpoints and the player/spectator WebSockets
- `tests/` — pytest invariants: race fits the time limit, obstacle density and gaps span the Track, no x blocks every Lane, a Crate is jumpable and a Wall is not, Lane Changes clamp at the edges, a Pack Collision splits two racers, `world` carries the geometry, seats keep identity across sessions; `tests/test_race.py` drives the race rules through `Race` directly
