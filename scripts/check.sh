#!/usr/bin/env bash
# Full gate for backend/ and frontend/: lint, format, tests, and a syntax check of
# the spectator script. CI runs this; run it yourself before handing work over.
#
# The toolchain is pinned in requirements-dev.txt. Outside `nix develop` the pinned
# ruff wheel is a generic Linux binary this system cannot start, and the gate refuses
# rather than checking with whatever ruff is on PATH — a verdict from a different
# ruff is a verdict about something else. The banner names the version in use.
#
# android-client/ is not covered here — a Kotlin change needs
# `cd android-client && nix develop -c ./gradlew testDebugUnitTest assembleDebug`.
set -euo pipefail
cd "$(dirname "$0")/.."

SETUP="backend/.venv/bin/pip install -r requirements-dev.txt"

pick() {
  for candidate in "$@"; do
    if command -v "$candidate" >/dev/null 2>&1 && "$candidate" --version >/dev/null 2>&1; then
      echo "$candidate"
      return
    fi
  done
}

refuse() {
  echo "==> $1" >&2
  echo "    $2" >&2
  exit 1
}

RUFF=$(pick backend/.venv/bin/ruff ruff)
PYTHON=$(pick backend/.venv/bin/python python3)

[ -n "$RUFF" ] || refuse "ruff is not installed." \
  "Run inside: nix develop   —   or: $SETUP"
[ -n "$PYTHON" ] || refuse "no python3 found." "Run inside: nix develop"

# Checked up front, because a missing pytest reads like a failing test run.
if ! "$PYTHON" -c "import pytest" >/dev/null 2>&1; then
  refuse "pytest is not installed for $PYTHON." "$SETUP"
fi

# Namer and shamer: the version is pinned for a reason, so say which one is running.
PINNED=$(sed -n 's/^ruff==\(.*\)$/\1/p' requirements-dev.txt | head -1)
RUNNING=$("$RUFF" --version | awk '{print $2}')
SUFFIX="ruff $RUNNING"
if [ -n "$PINNED" ] && [ "$RUNNING" != "$PINNED" ]; then
  SUFFIX="ruff $RUNNING, pinned $PINNED — a different ruff can reach a different verdict"
fi

echo "==> ruff check ($SUFFIX)"
"$RUFF" check backend client

echo "==> ruff format --check"
"$RUFF" format --check backend client

echo "==> pytest"
"$PYTHON" -m pytest -q

echo "==> node --check frontend/feed.js"
# A skipped check still exits 0, so skipping this would let the gate report success
# without verifying the spectator feed at all.
if command -v node >/dev/null 2>&1; then
  node --check frontend/feed.js
else
  nix run nixpkgs#nodejs -- --check frontend/feed.js
fi

echo "==> node --check frontend/app.js"
# A skipped check still exits 0, so skipping this would let the gate report success
# without verifying the spectator script at all.
if command -v node >/dev/null 2>&1; then
  node --check frontend/app.js
else
  nix run nixpkgs#nodejs -- --check frontend/app.js
fi

echo "==> node --test frontend/tests/*.test.js"
# The feed tests are part of the gate, so Game Event handling is checked without
# a browser. Node 22 takes files rather than a directory, so name them.
if command -v node >/dev/null 2>&1; then
  node --test frontend/tests/*.test.js
else
  nix run nixpkgs#nodejs -- --test frontend/tests/*.test.js
fi
