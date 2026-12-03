# AGENTS.md

## Commands

- Run server: `python3 -m http.server 3000`
- Open: `http://localhost:3000`
- Check the script: `node --check app.js`, or `../scripts/check.sh` for the whole repo

## Conventions

- Plain HTML + vanilla JS, no frameworks or build tools
- Three files: `index.html`, `styles.css`, `app.js`
- Joins as a spectator: POST `/api/v1/spectator/join`, then WS `/api/v1/spectator/ws/{spectator_id}`
- Backend must be running on port 8000
- CORS is handled by the backend (allow all origins in dev)
- Auto-reconnects on disconnect (2s delay)
- Spectator display only — does not join as a player

## Rendering

- Chase camera on a `<canvas>`: the lens rides `CAMERA_DISTANCE + CAMERA_PULLBACK` behind the leader, `CAMERA_HEIGHT` above the road, and looks down a perspective highway. The leader always sits at the same screen depth; racers behind it are nearer, lower and bigger, and the pullback leaves the last racer in the race inside the frame rather than pinned to the bottom edge
- Everything is canvas 2-D — `project(worldX, lateral)` is the single projection seam (camera height, focal length, depth, sprite scale); there is no 3-D library and no build step. Raising `CAMERA_HEIGHT` flattens the road, drops the horizon and spreads racers further apart vertically; raising it past `NEAR_DEPTH` without more pullback pushes the last racer off the bottom
- The sunny palette stays: sun, clouds, mountains, hills and trees above the horizon, grass and a fanned road below; the landscape scrolls with the camera, so it answers to actual progress
- The Finish gate is a real world object drawn at `finish_x`: it fades in as it enters `DRAW_DISTANCE` and grows as the pack closes. There is no reveal trigger, no gate glide-in, and the scenery never freezes
- Racers sit in their own `lane` (1..`world.lanes`, always six), read from the snapshot rather than from array order, and the first-place racer carries a crown; identity lives in the legend chips only — no name tags on the canvas, and an eliminated chip dims and reads "out"
- A Crate is one Lane wide and jumpable, a Wall two Lanes wide and not: both are drawn at the height the server collides against (`obstacle.height` × `at.scale`), so a racer that visually clears a box really has cleared it. The road always shows six Lane dividers, whatever the player count
- A jumping racer is lifted by `y * at.scale`, so the arc grows with the sprite; the shadow stays on the road and shrinks as the racer rises
- Track geometry — `track_length`, `finish_x`, `catch_up_distance`, `lanes` — arrives in every `world` message: the display draws the Finish gate, lays out the Lanes and places the camera from it and keeps no copy of its own. Before the first `world` there is no gate and the camera parks at `DEFAULT_CAMERA_DISTANCE`; `CAMERA_PULLBACK` is purely how much extra road the viewer sees behind the kill line
- `world` messages arrive at 30 Hz; the render loop interpolates between the last two snapshots about 100 ms behind the newest one
- The result banner is also the next-race prompt: `game_ended.next_race_in` starts a one-second countdown and `next_race_ready` updates the `ready/total` line, so viewers can see Players opting in before the new session replaces the old one
- Add `?debug=1` to log received message types and the frame rate to the console, and to draw the camera state (distance, target, frame time) over the canvas
