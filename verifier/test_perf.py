from __future__ import annotations

import math
import time

MAX_SQL_PER_PAGE = 6
MAX_P95_MS = 300.0


def p95(values: list[float]) -> float:
    ordered = sorted(values)
    return ordered[max(0, math.ceil(0.95 * len(ordered)) - 1)]


def count_sql(client, sql_counter, params: dict) -> tuple[int, dict]:
    sql_counter["count"] = 0
    response = client.get("/api/tasks", params=params)
    assert response.status_code == 200, response.text
    return sql_counter["count"], response.json()


def test_page_query_count_budget(client, sql_counter):
    count, body = count_sql(client, sql_counter, {"limit": 50})
    assert len(body["items"]) == 50
    assert count <= MAX_SQL_PER_PAGE, f"expected <= {MAX_SQL_PER_PAGE} SQL, got {count}"


def test_filtered_page_query_count_budget(client, sql_counter):
    count, body = count_sql(client, sql_counter, {"tag": "frontend", "limit": 50})
    assert body["total"] > 0
    assert count <= MAX_SQL_PER_PAGE, f"expected <= {MAX_SQL_PER_PAGE} SQL, got {count}"


def test_query_count_does_not_grow_with_limit(client, sql_counter):
    small, _ = count_sql(client, sql_counter, {"limit": 20})
    large, _ = count_sql(client, sql_counter, {"limit": 200})
    assert small <= MAX_SQL_PER_PAGE
    assert large <= MAX_SQL_PER_PAGE
    assert large <= small + 2, f"SQL grew from {small} to {large} when limit grew 10x"


def test_list_p95_under_300ms(client):
    params = {"limit": 50, "status": "in_progress", "priority": "high"}
    for _ in range(5):
        assert client.get("/api/tasks", params=params).status_code == 200
    timings: list[float] = []
    for _ in range(20):
        started = time.perf_counter()
        response = client.get("/api/tasks", params=params)
        timings.append((time.perf_counter() - started) * 1000)
        assert response.status_code == 200
    measured = p95(timings)
    assert measured <= MAX_P95_MS, f"p95 {measured:.1f}ms exceeds {MAX_P95_MS}ms"


def test_cursor_query_count_budget(client, sql_counter):
    first = client.get("/api/tasks", params={"limit": 50}).json()
    count, body = count_sql(client, sql_counter, {"limit": 50, "cursor": first["next_cursor"]})
    assert len(body["items"]) == 50
    assert count <= MAX_SQL_PER_PAGE, f"expected <= {MAX_SQL_PER_PAGE} SQL, got {count}"
