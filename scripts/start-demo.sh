#!/usr/bin/env bash
# Shortlist demo launcher (macOS / Linux), run from anywhere
#   ./scripts/start-demo.sh            TF-IDF engine (deterministic; matches the published benchmark)
#   ./scripts/start-demo.sh --minilm   all-MiniLM-L6-v2 with TF-IDF fallback (first run downloads ~2 GB)
set -euo pipefail
cd "$(dirname "$0")/.."

ENGINE=tfidf; REQ=requirements-lite.txt
if [ "${1:-}" = "--minilm" ]; then ENGINE=auto; REQ=requirements.txt; fi

say() { printf '\n\033[1m%s\033[0m\n' "$1"; }
fail() { printf '\n\033[31mERROR:\033[0m %s\n' "$1"; exit 1; }

PY=$(command -v python3 || command -v python || true)
[ -n "$PY" ] || fail "Python 3.10-3.13 is not installed. Get it from https://www.python.org/downloads/"
"$PY" -c 'import sys; sys.exit(0 if (3,10) <= sys.version_info[:2] <= (3,13) else 1)' \
  || fail "Python 3.10-3.13 is required (found $("$PY" --version 2>&1))."
command -v npm >/dev/null || fail "Node.js 18+ is not installed. Get it from https://nodejs.org/"

say "1/4  Setting up the Python backend ($REQ)"
cd backend
[ -d .venv ] || "$PY" -m venv .venv || fail "Could not create a virtual environment (on Ubuntu: sudo apt install python3-venv)."
.venv/bin/python -m pip install -q --upgrade pip
if [ "$ENGINE" = auto ]; then .venv/bin/python -m pip install -q torch==2.5.1 --index-url https://download.pytorch.org/whl/cpu || true; fi
.venv/bin/python -m pip install -q -r "$REQ" || fail "pip install failed; check your internet connection."

say "2/4  Starting the API on http://localhost:8000  (engine: $ENGINE)"
SEMANTIC_BACKEND=$ENGINE .venv/bin/python -m uvicorn app.main:app --port 8000 &
API_PID=$!
cd ../frontend

say "3/4  Setting up the React frontend"
[ -d node_modules ] || npm install --no-audit --no-fund || fail "npm install failed; check your internet connection."

say "4/4  Starting the web app on http://localhost:5173"
npx vite --port 5173 --strictPort &
UI_PID=$!
trap 'kill $API_PID $UI_PID 2>/dev/null; exit 0' INT TERM EXIT

for _ in $(seq 1 60); do curl -s -o /dev/null http://localhost:5173 && curl -s -o /dev/null http://localhost:8000/api/health && break; sleep 1; done
say "Shortlist is running:  http://localhost:5173    (API docs: http://localhost:8000/api/docs)"
echo "Press Ctrl+C in this window to stop."
if [ -z "${NO_BROWSER:-}" ]; then (command -v open >/dev/null && open http://localhost:5173) || (command -v xdg-open >/dev/null && xdg-open http://localhost:5173) || true; fi
wait
