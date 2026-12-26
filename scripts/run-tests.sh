#!/usr/bin/env bash
# Runs backend and frontend test suites. Run scripts/start-demo.sh once first.
set -euo pipefail
cd "$(dirname "$0")/.."
[ -x backend/.venv/bin/python ] || { echo "Run ./scripts/start-demo.sh once first to install the backend."; exit 1; }
backend/.venv/bin/python -m pip install -q -r backend/requirements-dev.txt
(cd backend && SEMANTIC_BACKEND=tfidf .venv/bin/python -m pytest -v)
(cd frontend && npm test)
