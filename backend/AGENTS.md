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
- POST /api/v1/player/join accepts `{"code": "..."}` plus an optional `"name"`; a random name is generated when it is absent. It returns `client_id`, `name` and `color`
- POST /api/v1/player/join also accepts an optional `"client_id"`: a still-open seat is resumed with the same name and colour (used by a reconnecting client)
- Colours come from the Player Seat, not from position in the session, so a Player who races again keeps the same colour
- POST /api/v1/spectator/join returns spectator_id
- GET /api/v1/debug/state returns the live session (state, players, positions, roster) — dev only
- WS /api/v1/player/ws/{client_id} receives JSON events: state, countdown_started, game_started, world, player_eliminated, game_ended, next_race_ready, left
- `state` is sent on every socket attach (including after a rotation), carrying the current Game Code, Game State and Player count, so a carried Player never re-joins just to learn the new code
- WS /api/v1/player/ws/{client_id} accepts `{"type": "action", "action": "jump"}` and `{"type": "action", "action": "boost"}` during play; during the result window it accepts `"play_again"` (opt in to the next race) and `"leave"` (give up the seat)
- `game_ended` carries `next_race_in` (the opt-in window, in seconds); `next_race_ready` carries `ready_count` / `player_count`
- One player socket survives session rotation: a Player who sends `play_again` is re-attached to the new session with the same client_id, name and colour. A Player who does not answer before rotation is released and receives `left`
- WS /api/v1/spectator/ws/{spectator_id} receives state, countdown_started, game_started, world, game_ended, next_race_ready, player_joined
- One spectator socket survives session rotation: it is re-attached to the new session automatically

## Simulation

- The server is authoritative: every racer runs forward on its own at `PLAYER_SPEED`; the only input is a jump or a held boost charge (`game/actions.py`)
- Jumping is vertical only: `JUMP_VELOCITY` up, `JUMP_GRAVITY` down, no stacking mid-air. It clears crates and adds no speed of its own
- Crates slow a grounded racer (`OBSTACLE_SLOW_FACTOR` for `OBSTACLE_SLOW_SECONDS`); a boost powerup multiplies speed for `POWERUP_BOOST_DURATION`. Placement density is per 1000 px of Track and scales with `FINISH_X`, so a longer Track stays populated from start to Finish Line
- 60 Hz fixed timestep (`TICK_RATE`), world snapshots broadcast at 30 Hz (`SNAPSHOT_RATE`, an exact tick multiple)
- The chase camera is also the kill line: any player more than `CAMERA_DISTANCE` behind the leader is eliminated — frozen, ignored by `apply_action`, flagged `eliminated` in `players_state()`, and announced with `player_eliminated`. Crates and boosts spread the pack, so the line is live in every race
- A race ends when the winning Player has landed past `FINISH_X` (+40 px), when only one un-eliminated player remains (that survivor wins immediately, with no victory lap), or at `GAME_DURATION_SECONDS`. Crossing the line only marks a Player `finished`; jumping is then ignored even if a client sends it
- `world` carries `track_length`, `finish_x` and `catch_up_distance`, so every client draws the Finish gate and places the camera from the same geometry the server simulates
- Winning is decided on the server; `game_ended` carries `{id, name, color}` for the winner

## Layout

- `game/config.py` — tunables (speed, track length, rates, names, colours)
- `game/gamesession.py` — tick loop, movement, finish detection, broadcast
- `game/states.py` — WAITING / COUNTDOWN / PLAYING behaviour
- `game/roster.py` — Player Seats (name, colour, next-race opt-in) that outlive a session
- `game/gamemanager.py` — session rotation, the result window, carrying opted-in seats
- `api/` — HTTP join endpoints and the player/spectator WebSockets
- `tests/` — pytest invariants: race fits the time limit, placement spans the Track, `world` carries the geometry, seats keep identity across sessions
