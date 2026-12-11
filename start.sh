#!/usr/bin/env bash
# TubeGrab: start the server on http://localhost:8000 (macOS / Linux)
set -e
cd "$(dirname "$0")"
PY=$(command -v python3 || command -v python) || { echo "Installeer eerst Python 3: https://www.python.org/downloads/"; exit 1; }
[ -d .venv ] || "$PY" -m venv .venv
.venv/bin/python -m pip install -q --upgrade pip
.venv/bin/python -m pip install -q -U -r server/requirements.txt
echo
echo "  TubeGrab draait op  http://localhost:8000   (stoppen: Ctrl+C)"
echo
( sleep 3; (command -v open >/dev/null && open http://localhost:8000) || (command -v xdg-open >/dev/null && xdg-open http://localhost:8000) || true ) >/dev/null 2>&1 &
cd server
exec ../.venv/bin/python -m uvicorn app:app --host 127.0.0.1 --port 8000
