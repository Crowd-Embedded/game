# AGENTS.md

## Commands

- Run: `python main.py`
- Check: `../scripts/check.sh`

## Conventions

- Python 3 with httpx + websockets
- All Python deps in `requirements.txt`
- Setup: `python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt`
- Connects to `BACKEND_URL` (default `http://localhost:8000/api/v1`)
- In Docker the backend uses host networking so it can name the host's own wlan IP;
  the bot service reaches it through `host.docker.internal` instead of the service name
- Joins via POST `/player/join` with `{"code": ..., "name": ...}`. Without `PLAYER_NAME` the bot shuffles `BOT_NAMES` (`Bolt`, `Dash`, `Zip`, `Nudge`, `Flash`, `Zoom`) and offers them one at a time; a name another seat already holds is refused with 409, so the bot tries the next and lets the server name the seat once the list is dry. `PLAYER_NAME` pins the first offer
- Keeps one WebSocket across races: after `game_ended` it answers `{"type": "action", "action": "play_again"}` instead of disconnecting, so the same `client_id`, name and colour race again; `PLAYER_LOOP=false` sends `"leave"` after one race instead
- `PLAYER_ID` (optional) resumes an existing seat after a client restart, keeping the same colour and name
- While racing, dodges with the same inputs a human has: it reads `world.obstacles` and its own `lane`, always sidesteps a Wall ahead, sidesteps a Crate only `CRATE_DODGE_CHANCE` of the time, and never steps into a Lane where a racer is within `LANE_CLEARANCE`; otherwise it rolls for a jump every `ACTION_INTERVAL_SECONDS` (default 0.10) with a per-game chance picked at random from 10%, 20% or 30%, and, if carrying a boost, uses it with a 30% chance when in first place and 60% otherwise
- Logs world-message rate and gaps once a race ends, so throughput can be checked from container logs
- Reconnects with the same `client_id` after a dropped socket; after a `left` it asks for a fresh seat
