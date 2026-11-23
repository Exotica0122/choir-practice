#!/bin/sh
# Creates the Python environment the scripts run in (once per machine).
set -e
VENV="${CHOIR_PRACTICE_VENV:-$HOME/.local/share/choir-practice/venv}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
python3 -m venv "$VENV"
"$VENV/bin/pip" install --quiet --upgrade pip
"$VENV/bin/pip" install --quiet -r "$ROOT/requirements.txt"
echo "ready: $VENV/bin/python"
