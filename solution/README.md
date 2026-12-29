# Solution patches

Apply from the delivery root against the baseline `starter/` tree.

```bash
git apply solution/solution.patch
# or
git apply solution/alt_impl.patch
```

Only one patch at a time. Restore with `git checkout -- starter` before switching.

## `solution.patch` (reference solution)

Backend (`starter/api/app/`):

- `main.py`
  - filters, ordering, counting and pagination in SQL (`COUNT`, `WHERE`, `ORDER BY`, `LIMIT/OFFSET`);
  - `selectinload(Task.assignee)` and `selectinload(Task.tags)`; a page uses 4 SQL statements;
  - cursor condition on `(created_at, id)`; filtered cursor pages also use 4 SQL;
  - stats via two `GROUP BY` aggregates instead of loading 5,000 ORM rows.
- `models.py`
  - composite indexes for list ordering, status/priority paths, assignee and tag lookup.
- `database.py`
  - `CREATE INDEX IF NOT EXISTS` at startup so an existing `taskboard.db` is upgraded without reseeding.

Frontend (`starter/web/src/`):

- `App.tsx`
  - server-side pagination with `page_size=50`;
  - TanStack Virtual renders about 15 row nodes for a 50-row page;
  - first/previous/next/last controls while preserving search, filters, clear and inline status update;
  - query keys include filters and page.
- `styles.css`
  - grid-based virtual row layout and pagination bar.

Measured on the delivery machine: `limit=50` P95 7.58 ms / 4 SQL; `tag=frontend&limit=50` 10.31 ms / 4 SQL; UI first row 129 ms / 15 DOM rows.

## `alt_impl.patch` (independent alternative)

Backend:

- `joinedload(Task.assignee)` + `subqueryload(Task.tags)`; a page uses 3 SQL statements.
- SQL filters/count/order/pagination and `GROUP BY` stats, but no model-level `Index(...)` declarations; indexes come from startup SQL.
- No `selectinload` and no model index definitions — a different query/plan combination from the reference.

Frontend:

- pages of 100 rows rendered in normal document flow (100 row nodes, no virtualizer);
- same observable behaviour: pagination controls, first row, filter, last-page task 1.

Measured: `limit=50` P95 6.17 ms / 3 SQL; UI first row 190 ms / 100 DOM rows. Both API (15 tests) and UI (8 checks) pass.
