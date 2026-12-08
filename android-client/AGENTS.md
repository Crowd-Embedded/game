# AGENTS.md

## Commands

- Build: `nix develop -c ./gradlew assembleDebug`
- Unit tests: `nix develop -c ./gradlew testDebugUnitTest` (JUnit 4 on the JVM;
  no emulator needed). CI runs this before the APK build in the same job.
- Install on a device: `adb install -r app/build/outputs/apk/debug/app-debug.apk`
- CI builds the APK on every pull request (`.github/workflows/android.yml`) with the
  same `nix develop` command, uploads it as an artifact, and attaches it to an
  `apk-pr-<number>` release so the PR carries a download link that needs no login.
- The dev shell provides JDK 21, Gradle 9 and Android SDK 37, and sets
  `JAVA_HOME`/`ANDROID_HOME`; do not install those globally.
- The emulator and Android Studio are deliberately not in the dev shell.

## Conventions

- Kotlin + Jetpack Compose (Material 3); one screen with landing and controller
  modes, no navigation library.
- `PlayerViewModel` owns the HTTP join, the WebSocket and retry policy; the UI
  reads one `StateFlow<PlayerUiState>` and sends intents back.
- `Protocol.kt` is the pure seam between the socket and that state: `decode`
  owns every wire name and JSON shape, `reduce` owns phase transitions and the
  new-Game-Code reset, and `resetFor` is the one reset for join/stop/playOnce.
  Side effects stay in the view model (`left` completes `Released`, `game_ended`
  with autojoin sends `play_again`). Add a new message by extending
  `SessionEvent`, `decode`, `reduce` and `ProtocolTest`, not by switching on
  `JSONObject` in the view model.
- Join flow: `GET /api/v1/code`, `POST /api/v1/player/join` with
  `{code, name[, client_id]}`, then `WS /api/v1/player/ws/{client_id}`. The
  name is required and must be free: a 409 comes back as `ProblemKind.NAME_TAKEN`
  with no retry, because only the Player can pick a different name.
- One WebSocket spans as many Game Sessions as the Player races. `game_ended`
  shows the result and the next-race prompt; autojoin answers `play_again`, and
  with autojoin off the Race again button does. `next_race_ready` updates the
  count, and `left` means the seat was released.
- A dropped socket retries the join with the same `client_id`, so the name and
  colour come back. A fresh join (no client_id) may take a different colour.
- Every socket attach starts with `state`, which carries the current Game Code,
  Game State and Player count — including after a rotation.
- While a race is live the action surface is a gesture pad: tap jumps, swipe up
  jumps, swipe left/right steps one Lane (the input is `"left"` / `"right"`).
  A swipe needs 48 dp of travel and must dominate the other axis two to one, so
  a resting thumb never steers by accident.
- Carried powerups are a rail of buttons docked under the surface, never inside
  it, because inside means a thumb that misses opens the jump instead. A swipe
  down spends the powerup when exactly one type is held; with two types the rail
  is the way to choose. `powerupStyles()` in `ui/Components.kt` is the one table
  a new type needs on this side, beside its name in the backend's
  `POWERUP_TYPES`.
- The backend host comes from the landing field; port 8000 is assumed. There is
  no compiled-in URL.

## Layout

- `app/src/main/java/com/crowdlunch/client/PlayerViewModel.kt` — join, HTTP,
  WebSocket, session loop, UI state
- `app/src/main/java/com/crowdlunch/client/Protocol.kt` — typed session events,
  socket decode, state reduce and reset
- `app/src/test/java/com/crowdlunch/client/ProtocolTest.kt` — protocol seam tests
- `app/src/main/java/com/crowdlunch/client/ui/PlayerScreen.kt` — landing and
  controller screens
- `app/src/main/java/com/crowdlunch/client/ui/Components.kt` — shared UI
  primitives
- `app/src/main/java/com/crowdlunch/client/ui/theme/` — arcade theme
- `app/src/main/res/values/strings.xml` — user-facing copy
- `PRODUCT.md` and `DESIGN.md` — product truth and the visual system
