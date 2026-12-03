# AGENTS.md

## Repository structure

Monorepo with four components: `backend/`, `frontend/`, `client/`, and `android-client/`. Each has its own `AGENTS.md` and `README.md` with component-specific commands and conventions.

## Checks

`./scripts/check.sh` is the gate: `ruff check`, `ruff format --check`, `pytest`, and a
syntax check of `frontend/app.js`. CI (`.github/workflows/check.yml`) runs that same
script; `pre-commit install` wires the lint half into commits.

The toolchain is pinned in `requirements-dev.txt`. On NixOS, or anywhere `python3` and
`node` are not on `PATH`, `nix develop` provides them.

Some developers work on NixOS, where language runtimes are often not on `PATH` at all.
On a NixOS system it is always fine to reach for `nix-shell` (or `nix develop`) to get
the tools a command needs; do not assume `python3`, `node` or `java` exist globally.

## Setup

Each component uses a Python venv:

```bash
cd backend && python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
cd client && python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
```

The frontend needs no setup — just a static file server.

Install the lint and test tooling into `backend/.venv` with
`backend/.venv/bin/pip install -r requirements-dev.txt`; `scripts/check.sh` prefers that
interpreter over one on `PATH`.

Alternatively, backend + frontend can be started with Docker:

```bash
docker compose up --build
```

The Android client builds from its own Nix dev shell:

```bash
cd android-client && nix develop -c ./gradlew assembleDebug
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
