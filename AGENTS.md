# AGENTS.md

## Repository structure

Monorepo with four components: `backend/`, `frontend/`, `client/`, and `android-client/`. Each has its own `AGENTS.md` and `README.md` with component-specific commands and conventions.

## Checks

`./scripts/check.sh` is the gate for `backend/` and `frontend/`: `ruff check`,
`ruff format --check`, `pytest`, `node --check frontend/feed.js`,
`node --check frontend/app.js`, and the Node feed tests. It refuses to run without the
pinned toolchain rather than checking with a different version. CI
(`.github/workflows/check.yml`) runs that script plus `actionlint`; `pre-commit install`
wires the lint half into commits. See `docs/agents/ci.md` when a run fails.

`android-client/` is **not** in that gate. A Kotlin change needs
`cd android-client && nix develop -c ./gradlew testDebugUnitTest assembleDebug`; the
`android` workflow does the same on every pull request and publishes the APK as a
download link.

## Toolbelt

| Tool | Comes from |
|---|---|
| `ruff`, `pytest` | `backend/.venv` after the Setup command below — run inside `nix develop`, where those binaries can start |
| `node` | `nix develop` |
| `gh`, `actionlint` | `nix-shell -p gh`, `nix-shell -p actionlint` |
| JDK 21, Gradle, Android SDK | `android-client/`'s own `nix develop` |

On NixOS, language runtimes are often not on `PATH` at all, so reaching for `nix-shell`
or `nix develop` is always fine; do not assume `python3`, `node` or `java` exist
globally.

## Setup

Each component uses a Python venv:

```bash
cd backend && python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
cd client && python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
```

The frontend needs no setup — just a static file server.

Install the lint and test tooling into `backend/.venv` with
`backend/.venv/bin/pip install -r requirements-dev.txt`.

Alternatively, backend + frontend can be started with Docker:

```bash
docker compose up --build
```

The Android client builds and tests from its own Nix dev shell:

```bash
cd android-client && nix develop -c ./gradlew testDebugUnitTest assembleDebug
```

## Domain language

See [`GLOSSARY.md`](GLOSSARY.md) for exact term definitions. Key terms: Game Session, Track, Lane, Finish Line, Player, Spectator, Game State, Game Code, Game Lifecycle.

## Agent skills

### Issue tracker

Issues live in this repo's GitHub Issues, driven by `gh` (via `nix-shell -p gh`). See `docs/agents/issue-tracker.md`.

### Triage labels

Five canonical roles, default label names. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: root `GLOSSARY.md` plus `docs/adr/`. See `docs/agents/domain.md`.
