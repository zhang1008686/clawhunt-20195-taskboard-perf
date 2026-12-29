#!/usr/bin/env bash
# Full verifier: API functional/regression/perf tests + Playwright UI checks.
# Runs against the current contents of ./starter.
set -u

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if [ -x "$ROOT/.venv/Scripts/python.exe" ]; then
  PY="$ROOT/.venv/Scripts/python.exe"
elif [ -x "$ROOT/.venv/bin/python" ]; then
  PY="$ROOT/.venv/bin/python"
else
  echo "Missing .venv. Create it first: python -m venv .venv && .venv/Scripts/pip install -r starter/api/requirements.txt"
  exit 2
fi

if [ ! -d "$ROOT/starter/web/node_modules" ]; then
  (cd "$ROOT/starter/web" && npm ci --no-fund --no-audit) || exit 2
fi
if [ ! -d "$ROOT/verifier/node_modules" ]; then
  (cd "$ROOT/verifier" && npm ci --no-fund --no-audit) || exit 2
fi

echo "== build frontend =="
(cd "$ROOT/starter/web" && npm run build) || exit 2

DB="$ROOT/verifier/_run_all.db"
API_LOG="$ROOT/verifier/_run_all_api.log"
WEB_LOG="$ROOT/verifier/_run_all_web.log"
rm -f "$DB" "$API_LOG" "$WEB_LOG"

echo "== seed database =="
TASKBOARD_DB="$DB" PYTHONPATH="$ROOT/starter/api" "$PY" -m app.seed >/dev/null || exit 2

echo "== start API :8000 and web preview :4173 =="
TASKBOARD_DB="$DB" PYTHONPATH="$ROOT/starter/api" "$PY" -m uvicorn app.main:app --host 127.0.0.1 --port 8000 >"$API_LOG" 2>&1 &
API_PID=$!
(cd "$ROOT/starter/web" && exec node ./node_modules/vite/bin/vite.js preview --host 127.0.0.1 --port 4173 --strictPort >"$WEB_LOG" 2>&1) &
WEB_PID=$!

cleanup() {
  kill "$API_PID" "$WEB_PID" 2>/dev/null || true
  wait "$API_PID" "$WEB_PID" 2>/dev/null || true
  rm -f "$DB" "$DB-journal" "$DB-wal" "$DB-shm"
}
trap cleanup EXIT

wait_url() {
  local url="$1"
  "$PY" - "$url" <<'PY'
import sys, time, urllib.request
url = sys.argv[1]
deadline = time.time() + 45
while time.time() < deadline:
    try:
        with urllib.request.urlopen(url, timeout=2) as response:
            if response.status == 200:
                raise SystemExit(0)
    except Exception:
        time.sleep(0.3)
raise SystemExit(1)
PY
}

if ! wait_url "http://127.0.0.1:8000/api/healthz"; then
  echo "API did not become ready"; cat "$API_LOG"; exit 2
fi
if ! wait_url "http://127.0.0.1:4173/"; then
  echo "Web preview did not become ready"; cat "$WEB_LOG"; exit 2
fi

echo "== API verifier (functional + regression + SQL count + latency) =="
(cd "$ROOT/verifier" && "$PY" -m pytest -q test_functional.py test_perf.py)
API_RC=$?

echo "== UI verifier (Playwright) =="
(cd "$ROOT/verifier" && node ui_check.mjs)
UI_RC=$?

echo
echo "VERIFIER_SUMMARY api_exit=$API_RC ui_exit=$UI_RC"

if [ "$API_RC" -eq 0 ] && [ "$UI_RC" -eq 0 ]; then
  echo "VERIFIER_RESULT=PASS"
  exit 0
fi
echo "VERIFIER_RESULT=FAIL"
exit 1
