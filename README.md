# ClawHunt #20195 delivery — TaskBoard performance benchmark

A complete, self-contained benchmark item for **FastAPI + React performance optimization**:

- task statement → [`TASK.md`](TASK.md)
- initial workspace → [`starter/`](starter/)
- reference solution → [`solution/solution.patch`](solution/solution.patch)
- independent alternative solution → [`solution/alt_impl.patch`](solution/alt_impl.patch)
- verifier → [`verifier/`](verifier/)
- provenance and licensing → [`PROVENANCE.md`](PROVENANCE.md)
- raw verification evidence → [`verifier/EVIDENCE.log`](verifier/EVIDENCE.log)

## What is being optimized

`starter/` is a 5,000-task backlog app:

- `starter/api`: FastAPI 0.115, SQLAlchemy 2.0, SQLite
- `starter/web`: React 18, Vite, TypeScript, TanStack Query
- `starter/bench/baseline.py`: starter-only benchmark helper
- `starter/api/tests`: 16 starter functional tests

The starter works, but the list endpoint reads every row, filters/counts in Python, lazy-loads relations per row, and the frontend fetches and renders all 5,000 rows. A solver must preserve the API contract while hitting the SQL-count, latency and UI budgets in `TASK.md`.

## Verification summary (this machine)

All numbers below come from the commands and logs in `verifier/EVIDENCE.log`.

| State | API verifier | UI verifier | `limit=50` P95 / SQL | `limit=5000` P95 / SQL | First row / DOM rows |
|---|---|---|---|---|---|
| Starter baseline | 4 failed, 11 passed | 2 passed, 4 failed | 75.13 ms / 61 | 1,428.35 ms / 5,011 | 3,069 ms / 5,000 |
| Reference patch | 15 passed | 8 passed | 7.58 ms / 4 | 271.56 ms / 13 | 129 ms / 15 |
| Alternative patch | 15 passed | 8 passed | 6.17 ms / 3 | 209.06 ms / 3 | 190 ms / 100 |

Tag-filtered page (`tag=frontend&limit=50`): baseline 1,262.20 ms / 5,003 SQL → reference 10.31 ms / 4 SQL → alternative 7.75 ms / 3 SQL.

Negative checks: `frontend-only` and `fake-fast` (drops most rows) are both rejected by the API verifier. Reference and alternative solutions were each run three times in a row; all 3 runs passed both API and UI checks.

## Quick start

```bash
# once
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r starter/api/requirements.txt   # Windows
# .venv/bin/python -m pip install -r starter/api/requirements.txt       # POSIX

# demo: API :8000 + Vite dev :5173
bash run.sh

# full verifier: API tests + production build + Playwright UI checks
bash verifier/run_all.sh

# metrics only
.venv/Scripts/python.exe verifier/measure.py --label candidate

# negative checks (two bad solutions should be caught)
bash verifier/run_negative.sh
```

For UI checks on a clean machine install a Playwright browser once (`cd verifier && npx playwright install chromium`), or reuse installed Edge with `PLAYWRIGHT_CHANNEL=msedge`.

## Trying the solutions

The working tree is the baseline. Apply one patch at a time:

```bash
git apply solution/solution.patch
bash verifier/run_all.sh          # expected: VERIFIER_RESULT=PASS

git checkout -- starter           # restore baseline
git apply solution/alt_impl.patch
bash verifier/run_all.sh          # expected: VERIFIER_RESULT=PASS
```

`starter/web/package.json` already includes the virtualizer package, so no dependency installation is required after applying the reference patch.

### Reference solution

- SQL `COUNT`, SQL filters/order and `offset/limit` pagination.
- `selectinload` for `assignee` and `tags` (4 SQL for a page).
- Composite indexes for `(created_at, id)`, `(status, created_at, id)`, `(priority, created_at, id)` and tag lookup; created at startup so an existing seed DB is upgraded.
- Cursor predicate on `(created_at, id)`.
- Stats via two `GROUP BY` queries.
- React server-side pagination (`page_size=50`), TanStack Virtual list, first/prev/next/last controls; first page renders 15 row nodes.

### Alternative solution

- `joinedload` for assignee, `subqueryload` for tags (3 SQL for a page).
- Indexes are created only by startup SQL; model declarations are unchanged.
- React renders a normal-flow page of 100 rows without a virtualizer.
- The verifier asserts observable HTTP/DOM behaviour only, so both approaches pass.

## Package map

```text
TASK.md                         benchmark statement for the solver
PROVENANCE.md                   origin, authorization and licenses
run.sh                          dev-mode launcher
starter/
  api/                          FastAPI + SQLAlchemy + SQLite baseline and tests
  web/                          React + Vite baseline
  bench/baseline.py             starter benchmark helper
solution/
  solution.patch                reference solution
  alt_impl.patch                alternative correct solution
  README.md                     what each patch changes
verifier/
  test_functional.py            10 contract/regression tests
  test_perf.py                  5 SQL-count/latency tests
  ui_check.mjs                  Playwright UI checks
  measure.py                    latency/SQL measurement report
  run_all.sh                    API + UI one-shot verifier
  run_negative.sh               rejects two incomplete/dishonest patches
  neg_frontend_only.patch       negative example 1
  neg_fake_fast.patch           negative example 2
  EVIDENCE.log                  captured runs, exit codes and measurements
```

## Acceptance mapping

| Requirement | Where satisfied | Evidence |
|---|---|---|
| Complete task statement | `TASK.md` | baseline, contract, targets, rules |
| Initial workspace | `starter/` | starts independently; 16 starter tests pass |
| Reference solution | `solution/solution.patch` | 15 API + 8 UI checks pass |
| Independent verifier | `verifier/` | functional, regression, SQL count, P95, Playwright |
| Incomplete/evasive solutions fail | `verifier/run_negative.sh` | both negative cases exit non-zero |
| Different correct solution passes | `solution/alt_impl.patch` | 15 API + 8 UI checks pass |
| Reproducible environment | `starter/requirements.txt`, `verifier/requirements.txt`, lockfiles | seed=42, local SQLite, no external services |
| Source and license | `PROVENANCE.md` | original code; dependency licenses listed |
