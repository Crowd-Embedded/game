# AGENTS.md

## Repository structure

Monorepo with three components: `backend/`, `frontend/`, `client/`. Each has its own `AGENTS.md` and `README.md` with component-specific commands and conventions.

## Checks

`./scripts/check.sh` is the gate: `ruff check`, `ruff format --check`, `pytest`, and a
syntax check of `frontend/app.js`. CI (`.github/workflows/check.yml`) runs that same
script; `pre-commit install` wires the lint half into commits.

The toolchain is pinned in `requirements-dev.txt`. On NixOS, or anywhere `python3` and
`node` are not on `PATH`, `nix develop` provides them.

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

## Domain language

See [`CONTEXT.md`](CONTEXT.md) for exact term definitions. Key terms: Game Session, Track, Finish Line, Player, Spectator, Game State, Game Code, Game Lifecycle.