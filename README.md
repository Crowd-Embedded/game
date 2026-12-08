# 2D Game

Multiplayer 2D game monorepo with three components:

- **`backend/`** — FastAPI game server (Python). Runs the Game Lifecycle, accepts Player and Spectator WebSocket connections.
- **`frontend/`** — Spectator display (vanilla HTML + JS). Connects as a read-only observer via WebSocket.
- **`client/`** — Player CLI client (Python). Joins games and prints events to the terminal.
- **`android-client/`** — Android Player app (Kotlin + Jetpack Compose). Joins a Game Session and turns the phone into a Jump controller.

## Quick start

### Docker

```bash
docker compose up --build
# Spectator display: http://localhost:3000
```

The backend runs with host networking so the display can show the host's LAN
address; open `http://<host-ip>:3000` from other devices on the same network.

Then run the player client (Terminal):

```bash
cd client
python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
python main.py
```

`docker compose up` also starts six scripted players (the `client` service) so a race
starts on its own; watch them with `docker compose logs -f client`. Set `CLIENT_COUNT` to
run a different number, e.g. one bot when you want a free seat for the Android app:

```bash
CLIENT_COUNT=1 docker compose up --build
```

### Manual

```bash
# Terminal 1 — start the backend
cd backend
python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
uvicorn main:app --reload --host 0.0.0.0 --port 8000

# Terminal 2 — open the spectator display
cd frontend && python3 -m http.server 3000
# Open http://localhost:3000

# Terminal 3 — join as a player
cd client
python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
python main.py
```

## Checks

```bash
./scripts/check.sh   # ruff, format, pytest, app.js syntax — the same gate CI runs
```

Toolchain versions are pinned in `requirements-dev.txt`. On NixOS, or anywhere `python3`
and `node` are not on `PATH`, run `nix develop` first.

## How it works

A Game Session cycles through WAITING → COUNTDOWN → PLAYING → ENDED. Players join with a 4-letter Game Code fetched via HTTP and race left-to-right along a six-lane Track, jumping Crates and changing lanes around Walls nobody can jump; anyone more than the camera distance behind the leader is eliminated. A race ends when a Player reaches the Finish Line, when only one Player is left, or at the time limit. The winner is shown for a few seconds, during which each Player is asked whether to race again. Players who opt in keep their seat — same color, name and socket — and are carried straight into the next session; Players who do not are released when the new code is generated. Spectators keep one socket and follow the rotation, so the display never has to reconnect.

See [`GLOSSARY.md`](GLOSSARY.md) for the domain glossary.