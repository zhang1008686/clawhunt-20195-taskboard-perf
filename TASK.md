# Task: TaskBoard API + React list performance optimization

## Background

`starter/` is a small task-management product:

- `api/`: FastAPI 0.115 + SQLAlchemy 2 + SQLite
- `web/`: React 18 + Vite + TypeScript + TanStack Query
- `bench/`: baseline measurement helpers

The backlog has **5,000 tasks**, **10 users**, **20 tags**, and **10,000 task-tag links**, generated deterministically with `seed=42`. The product works, but every list request is slow and the browser renders every task at once.

The initial implementation deliberately contains these performance defects:

1. `GET /api/tasks` loads **all 5,000 Task rows** and filters, sorts and counts them in Python.
2. `serialize_task()` lazy-loads `assignee` and `tags` per task, producing N+1 queries.
3. No useful indexes exist for list ordering or tag filtering.
4. The React page requests `page_size=5000` and renders all 5,000 rows in the DOM.
5. There is no pagination control, so the UI cannot provide a bounded page.

The existing code is functional. The task is to make it fast without changing the API contract or the visible product behaviour.

## Baseline (measured on the delivery machine)

| Workload | SQL statements per request | P95 | Response size |
|---|---:|---:|---:|
| `GET /api/tasks?limit=50` | 61 | ~75 ms | 25.7 KB |
| `GET /api/tasks?tag=frontend&limit=50` | 5,003 | ~1,262 ms | 24.8 KB |
| `GET /api/tasks?limit=5000` | 5,011 | ~1,428 ms | 2.55 MB |
| React first row from cold page load | - | ~3,069 ms | 5,000 row nodes |

These are sample readings; exact milliseconds vary by machine. SQL counts and DOM counts are deterministic.

## Required behaviour (API contract)

All existing endpoints, fields, status codes and ordering must keep working.

### `GET /api/tasks`

Query parameters:

- `page` (default `1`, minimum `1`)
- `page_size` (default `50`, range `1..5000`)
- `limit` (optional alias for `page_size`, range `1..5000`)
- `status` (`todo`, `in_progress`, `blocked`, `done`)
- `priority` (`low`, `medium`, `high`, `urgent`)
- `tag` (exact tag name)
- `q` (case-insensitive substring of title or description)
- `cursor` (opaque cursor returned by a previous response)

Sort order is always `created_at DESC, id DESC`. Filters combine with AND. Invalid enum values or invalid cursors return `422`.

Response shape:

```json
{
  "items": [
    {
      "id": 5000,
      "title": "Review task board batch 5000",
      "description": "Seeded task 5000...",
      "status": "done",
      "priority": "medium",
      "assignee": {"id": 3, "name": "Noah Williams"},
      "tags": [{"id": 1, "name": "frontend", "color": "#2563eb"}],
      "created_at": "2025-02-27T12:40:00Z",
      "updated_at": "2025-02-27T15:40:00Z",
      "due_at": "2025-03-03T12:40:00Z",
      "estimate_hours": 3
    }
  ],
  "total": 5000,
  "page": 1,
  "page_size": 50,
  "total_pages": 100,
  "has_more": true,
  "next_cursor": "..."
}
```

Cursor semantics: when `cursor` is provided, return items strictly after that cursor in the same descending order; `total` still reports the total number of filtered tasks, not the number after the cursor. `next_cursor` is present while more items exist.

### Other endpoints

- `GET /api/tasks/{id}`: single task; `404` if absent.
- `PATCH /api/tasks/{id}/status` with `{"status": "done"}`: updates and returns the task; invalid status `422`; missing task `404`.
- `GET /api/stats`: `{total, by_status, by_priority}`; totals must reconcile with all 5,000 tasks.
- `GET /api/tags`: all tags sorted by name.
- `GET /api/healthz`: `{"status": "ok"}`.

## Performance targets

The verifier is `verifier/`. Do not edit the verifier to pass.

### Backend (`verifier/test_perf.py`)

- A page request, for example `GET /api/tasks?limit=50`, executes **≤ 6 SQL statements**.
- A filtered page, for example `tag=frontend&limit=50`, executes **≤ 6 SQL statements**.
- SQL statement count must not grow when `limit` grows from 20 to 200.
- Cursor pagination executes **≤ 6 SQL statements** per page.
- Warm P95 for `limit=50` with `status=in_progress&priority=high` is **≤ 300 ms**.
- All 10 functional/regression tests in `verifier/test_functional.py` still pass.

### Frontend (`verifier/ui_check.mjs`, Playwright)

- First task row is visible within **1.5 s** from navigation, measured locally against the production build.
- The list renders **≤ 200** `[data-task-row]` nodes at a time.
- The page summary contains `5000 tasks`.
- The first row on page 1 is task `5000` (stable descending order).
- Searching `batch 0042` and applying the filter shows task `42`.
- Clicking the last-page control reaches task `1` after scrolling the table container.
- The page summary still reports 5,000 tasks after clearing filters and returning to the last page.

## Allowed approaches

Any correct implementation that satisfies the contract and tests, for example:

- push filtering, ordering, counting and pagination into SQL;
- use eager loading or explicit batched queries for `assignee` and `tags`;
- add indexes for the list order and tag filter;
- use aggregate `GROUP BY` queries for stats;
- use server-side pagination and a virtualized list (the reference solution), or a small fixed page size without virtualization (the alternative solution);
- optionally expose cursor pagination in the UI.

Not allowed:

- deleting tasks or changing the seeded data size;
- hardcoding sample results, returning a fixed 50-row subset, or silently truncating filters;
- changing API paths, response fields, sort order or status codes;
- replacing SQLite with an external database or requiring network services/API keys;
- fake waits, cached stale responses, or modifying the verifier;
- hiding extra rows only with CSS while still rendering thousands of nodes.

## How to run

From the delivery root:

```bash
# 1. create the environment once
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r starter/api/requirements.txt   # Windows
# .venv/bin/python -m pip install -r starter/api/requirements.txt       # POSIX

# 2. demo (API :8000, Vite dev :5173)
bash run.sh

# 3. full verifier (API tests + production build + Playwright UI checks)
bash verifier/run_all.sh

# 4. performance metrics table
.venv/Scripts/python.exe verifier/measure.py --label candidate
```

For the UI checks on a clean machine, install a Playwright browser once (`npx playwright install chromium` in `verifier/`), or use an installed Edge/Chromium channel via `PLAYWRIGHT_CHANNEL=msedge`.

## Expected results on the untouched starter

`bash verifier/run_all.sh` exits `1`:

- API: 4 failed / 11 passed (the deterministic SQL-count tests fail; the P95 test on `limit=50` still passes because 75 ms is under 300 ms).
- UI: 2 passed / 4 failed (first-row latency, 5,000 DOM rows, missing pagination control, skipped controls).

Applying `solution/solution.patch` makes `run_all.sh` exit `0` (15 API tests passed, 8 UI checks passed). `solution/alt_impl.patch` is an independent alternative using `joinedload`/`subqueryload`, startup-created indexes and a 100-row normal-flow page; it also passes.

## Deliverable

The modified `starter/` code must pass the verifier. The package you are reading is the benchmark item: task statement, initial workspace, reference solution, alternative solution and verifier.
