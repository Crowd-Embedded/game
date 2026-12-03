# Product

<!-- impeccable:product-schema 1 -->

## Platform

android

## Users

Office colleagues playing together during a lunch break, each on their own Android phone, in the same room and on the same local network as the game backend. They join a short race in seconds, usually one-handed and without an account or any setup ritual, and many of them are playing for the first time.

Team developers also run the app on real devices, but that is a testing convenience rather than the primary audience.

## Product Purpose

The Android app is the primary way a Player joins and plays a Game Session of the 2D race game. It reaches the game backend on the local network, joins the current session as a Player, and turns the phone into a single-purpose controller for the Track. Success is a group going from "let's play" to a running race in seconds, with no explanation needed, and nobody missing a session because the app got in the way.

## Positioning

The race runs itself: a Player never steers. The phone is a controller whose only meaningful input is Jump, plus the occasional Boost powerup, so the app's value is effortless joining and one legible decision while the race is live. The Python CLI client remains a scripted player for automated testing, not a way people play.

## Operating Context

- Play happens inside a lunch-break window, often with several phones joining the same session at once.
- The backend runs on a machine in the same room/LAN; Players reach it by host or IP over plain HTTP and WebSocket, on port 8000 by default.
- A spectator display (`frontend/`) shows the shared race and the current Game Code to the room.
- A Game Session rotates: WAITING → COUNTDOWN → PLAYING → ENDED, then a new Game Code is issued and the next session begins. A Player who opts in for the next race keeps their seat, name and colour, and never reconnects.
- Players fall out when they drift behind the chase camera; an eliminated Player can no longer win.
- Android 17 (API 37) blocks LAN traffic until the Player grants the Nearby devices / local-network permission.

## Capabilities and Constraints

Confirmed today:

- The Player enters a name and the backend host/IP; the app fetches the current Game Code from `/api/v1/code` and joins through `/api/v1/player/join`.
- Joining is automatic by default, and the Player can opt out of autojoin. With autojoin off, joining requires an explicit extra action (a join button), reachable from both the first screen and the main screen.
- After a Game Session ends, the app offers the next race on the same seat: autojoin accepts automatically, and with autojoin off the Player taps Race again. A seat that misses the result window is released, and the next join starts fresh.
- An opted-in Player keeps the same name, colour and WebSocket across the rotation; the result screen counts down to the next race and shows how many Players are ready.
- During PLAYING, JUMP is the primary action; a swipe up also jumps and a swipe left or right changes Lane, so the Player can steer without looking at the phone. Carried powerups sit in a rail under the surface, one button per type, and a swipe down spends the powerup when exactly one type is held.
- Actions are sent as `{"type":"action","action":"jump"}` (or `"left"`, `"right"`, and a powerup's own type such as `"boost"`) over `/api/v1/player/ws/{client_id}`; the app reads `world` snapshots for its own powerup state.
- Stop/disconnect returns the Player to the landing state.
- Technical envelope: Kotlin + Jetpack Compose (Material 3), minSdk 26, targetSdk 37, cleartext traffic allowed for LAN HTTP/WS, OkHttp + coroutines.

Open decisions, not yet settled:

- Whether the backend host is remembered between launches.
- Whether name or host can be changed while connected.
- Tablet support beyond phone layouts.
- Whether the app ever shows race progress or standings locally; today it is a controller, not a view of the Track.

## Brand Commitments

- Product name: Crowd Lunch (app label "Crowd Lunch", package `com.crowdlunch.client`).
- The game's own vocabulary is binding: Game Session, Track, Finish Line, Jump, Eliminated, Player, Spectator, Game Code, Game State. Never round/match, course, goal, hop, out, user, viewer, room code.
- No logo, wordmark, or brand assets exist yet.

## Evidence on Hand

- A working backend with a documented HTTP/WebSocket API (`backend/README.md`).
- A spectator display that already renders the race (`frontend/`).
- A scripted Python Player client used for automated testing (`client/`).
- The Android app itself is an early scaffold: one screen, stock Material 3 defaults, no custom theme, no design system.
- No user research, testimonials, metrics, or visual assets exist. Do not fabricate any.

## Product Principles

1. Joining beats everything: the shortest path from opening the app to being in a race wins, and a Player should never miss a session because of the UI.
2. One decision at a time: while racing, Jump is the interface, and everything else stays out of the thumb's way.
3. The room is the context: many phones, one shared display, a short lunch window, and a backend someone else runs.
4. Show the truth of the session: Game State, connection, and whether the Player can still win must be readable at a glance, including when something fails.
5. The local network is a hostile environment: denied permissions, unreachable hosts, and dropped sockets are normal states, not errors to hide.

## Accessibility & Inclusion

- Every touch target at least 48×48 dp with spacing, because the Jump control is pressed one-handed and under time pressure.
- Material type scale with sp units, so the app follows the system font-size setting.
- Light and dark theme are both first-class.
- Motion honors the system's remove-animations setting.
