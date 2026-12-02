# Crowd Lunch Android client

Kotlin + Jetpack Compose Player app. It joins the current Game Session, turns
the phone into a Jump/Boost controller, and keeps the Player seated for the next
race until they press Stop.

## Build

The Nix dev shell provides JDK 21, Gradle 9 and Android SDK 37:

```bash
cd android-client
nix develop -c ./gradlew assembleDebug
```

The APK lands at `app/build/outputs/apk/debug/app-debug.apk`.

## Run

With a device connected over adb:

```bash
adb install -r app/build/outputs/apk/debug/app-debug.apk
```

Open the app, enter a Player name and the backend host (port 8000 is assumed),
then Join. Autojoin keeps the Player in the next Game Session; with it off, the
result screen offers Race again.

The backend must be reachable on the same network; see `../README.md` for
starting it.
