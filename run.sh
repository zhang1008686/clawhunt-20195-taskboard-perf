#!/usr/bin/env bash
# Start the TaskBoard demo in development mode:
#   API  -> http://127.0.0.1:8000
#   Web  -> http://127.0.0.1:5173  (Vite proxies /api to :8000)
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
if [ -x "$ROOT/.venv/Scripts/python.exe" ]; then
  PY="$ROOT/.venv/Scripts/python.exe"
elif [ -x "$ROOT/.venv/bin/python" ]; then
  PY="$ROOT/.venv/bin/python"
else
  echo "Create .venv first: python -m venv .venv && .venv/Scripts/pip install -r starter/api/requirements.txt"
  exit 2
fi

if [ ! -d "$ROOT/starter/web/node_modules" ]; then
  (cd "$ROOT/starter/web" && npm ci --no-fund --no-audit)
fi

DB="$ROOT/starter/api/taskboard.db"
if [ ! -f "$DB" ]; then
  echo "Seeding database..."
  (cd "$ROOT/starter/api" && TASKBOARD_DB="$DB" PYTHONPATH=. "$PY" -m app.seed)
fi

(cd "$ROOT/starter/web" && exec npm run dev) &
WEB_PID=$!
cleanup() { kill "$WEB_PID" 2>/dev/null || true; wait "$WEB_PID" 2>/dev/null || true; }
trap cleanup EXIT

echo "API: http://127.0.0.1:8000  |  Web: http://127.0.0.1:5173"
cd "$ROOT/starter/api"
TASKBOARD_DB="$DB" PYTHONPATH=. "$PY" -m uvicorn app.main:app --host 127.0.0.1 --port 8000
