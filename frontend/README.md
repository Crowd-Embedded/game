# 2D Game Frontend — Spectator Display

Plain HTML + JS spectator display for the multiplayer 2D game backend.

## Setup

No setup needed — just a static file server:

```bash
python3 -m http.server 3000
```

Open `http://localhost:3000` in a browser.

The display talks to port 8000 on the same host it was served from, so opening
`http://<host-ip>:3000` from another device works too. Set `RACE_API_HOST` before
loading `app.js` to point somewhere else.

## What it shows

- Current game code (4 uppercase letters)
- The hostname and LAN IP of the game server, so players know what address to point their client at
- Number of connected players
- Game state: waiting, countdown, playing, ended
- Live race down a perspective highway: the camera chases the leader, the pack streams towards the viewer on separate lanes
- Raced-out Players are dropped from the road and marked `out` in the legend
- On game end: the new game code so players can join the next round