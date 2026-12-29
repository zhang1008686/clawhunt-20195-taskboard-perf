"""Measure the starter baseline: latency and SQL statements per request.

Run from the delivery root with the project venv:
    python starter/bench/baseline.py
"""
from __future__ import annotations

import json
import math
import os
import statistics
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
API_DIR = ROOT / "starter" / "api"
sys.path.insert(0, str(API_DIR))


def p95(values: list[float]) -> float:
    ordered = sorted(values)
    index = max(0, math.ceil(0.95 * len(ordered)) - 1)
    return ordered[index]


def main() -> None:
    from fastapi.testclient import TestClient
    from sqlalchemy import event

    from app.database import engine
    from app.main import app
    from app.seed import seed_db

    with tempfile.TemporaryDirectory() as tmp:
        os.environ["TASKBOARD_DB"] = str(Path(tmp) / "bench.db")
        seed_db(reset=False)

    count = {"sql": 0}

    def before_cursor_execute(conn, cursor, statement, parameters, context, executemany):
        count["sql"] += 1

    event.listen(engine, "before_cursor_execute", before_cursor_execute)
    results: dict[str, dict] = {}
    try:
        with TestClient(app) as client:
            client.get("/api/healthz")
            for label, params, samples, warmups in [
                ("limit_50", {"limit": 50}, 15, 3),
                ("limit_5000", {"limit": 5000}, 5, 1),
                ("tag_filter_limit_50", {"tag": "frontend", "limit": 50}, 8, 1),
            ]:
                for _ in range(warmups):
                    client.get("/api/tasks", params=params)
                timings: list[float] = []
                sql_counts: list[int] = []
                payload_bytes: list[int] = []
                for _ in range(samples):
                    count["sql"] = 0
                    started = time.perf_counter()
                    response = client.get("/api/tasks", params=params)
                    elapsed_ms = (time.perf_counter() - started) * 1000
                    assert response.status_code == 200, response.text
                    timings.append(elapsed_ms)
                    sql_counts.append(count["sql"])
                    payload_bytes.append(len(response.content))
                results[label] = {
                    "samples": samples,
                    "p50_ms": round(statistics.median(timings), 2),
                    "p95_ms": round(p95(timings), 2),
                    "min_ms": round(min(timings), 2),
                    "max_ms": round(max(timings), 2),
                    "sql_per_request": max(set(sql_counts), key=sql_counts.count),
                    "sql_all_equal": len(set(sql_counts)) == 1,
                    "response_bytes": max(payload_bytes),
                }
    finally:
        event.remove(engine, "before_cursor_execute", before_cursor_execute)
        engine.dispose()

    print(json.dumps(results, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
