#!/usr/bin/env bash
# Full gate: lint, format, tests, and a syntax check of the spectator script.
# CI runs this; run it yourself before handing work over.
#
# It prefers the repo's venv, falls back to commands on PATH, then to nix, so it
# works on a bare machine (this repo is developed on NixOS, where python3 and
# node are often not on PATH at all).
set -euo pipefail
cd "$(dirname "$0")/.."

pick() {
  for candidate in "$@"; do
    if command -v "$candidate" >/dev/null 2>&1 && "$candidate" --version >/dev/null 2>&1; then
      echo "$candidate"
      return
    fi
  done
}

RUFF=$(pick backend/.venv/bin/ruff ruff)
PYTHON=$(pick backend/.venv/bin/python python3)

run_ruff() {
  if [ -n "$RUFF" ]; then "$RUFF" "$@"; else nix run nixpkgs#ruff -- "$@"; fi
}

run_python() {
  if [ -n "$PYTHON" ]; then "$PYTHON" "$@"; else nix run nixpkgs#python3 -- "$@"; fi
}

echo "==> ruff check"
run_ruff check backend client

echo "==> ruff format --check"
run_ruff format --check backend client

echo "==> pytest"
run_python -m pytest -q

if command -v node >/dev/null 2>&1; then
  echo "==> node --check frontend/app.js"
  node --check frontend/app.js
else
  echo "==> node --check skipped (node not on PATH; run inside: nix develop)"
fi
