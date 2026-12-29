#!/usr/bin/env bash
# Verify that two incomplete / dishonest solutions are rejected by the API verifier.
# 1) frontend-only optimisation: UI gets faster, the API stays slow and N+1.
# 2) fake-fast API: drops most rows so SQL looks fast, but the contract is broken.
set -u

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PY="$ROOT/.venv/Scripts/python.exe"
[ -x "$PY" ] || PY="$ROOT/.venv/bin/python"
[ -x "$PY" ] || PY="$(command -v python3 || command -v python)"

TMP="$ROOT/verifier/_negative_tmp"
rm -rf "$TMP"
mkdir -p "$TMP/starter" "$TMP/verifier"
git init -q "$TMP"
cp -r "$ROOT/starter/api" "$TMP/starter/api"
mkdir -p "$TMP/starter/web"
cp -r "$ROOT/starter/web/src" "$TMP/starter/web/src"
cp "$ROOT/verifier/"*.py "$ROOT/verifier/pytest.ini" "$TMP/verifier/"

run_case() {
  local name="$1" patch="$2"
  rm -rf "$TMP/verifier/_case"
  mkdir -p "$TMP/verifier/_case"
  # Reset the source copy for each case.
  rm -rf "$TMP/starter/api" "$TMP/starter/web/src"
  cp -r "$ROOT/starter/api" "$TMP/starter/api"
  cp -r "$ROOT/starter/web/src" "$TMP/starter/web/src"
  cp "$ROOT/verifier/"*.py "$ROOT/verifier/pytest.ini" "$TMP/verifier/"

  if ! (cd "$TMP" && git apply "$patch" 2>"$TMP/apply.err"); then
    echo "NEGATIVE $name: PATCH_APPLY_FAILED"
    cat "$TMP/apply.err"
    return 2
  fi

  (cd "$TMP/verifier" && "$PY" -m pytest -q test_functional.py test_perf.py) >"$TMP/$name.log" 2>&1
  local rc=$?
  if [ "$rc" -ne 0 ]; then
    echo "NEGATIVE $name: CAUGHT (pytest exit $rc)"
    tail -n 4 "$TMP/$name.log"
    return 0
  fi
  echo "NEGATIVE $name: NOT_CAUGHT (pytest passed unexpectedly)"
  return 1
}

RC=0
run_case frontend_only "$ROOT/verifier/neg_frontend_only.patch" || RC=1
run_case fake_fast "$ROOT/verifier/neg_fake_fast.patch" || RC=1

rm -rf "$TMP"
if [ "$RC" -eq 0 ]; then
  echo "NEGATIVE_CHECKS passed=2 failed=0"
else
  echo "NEGATIVE_CHECKS failed"
fi
exit "$RC"
