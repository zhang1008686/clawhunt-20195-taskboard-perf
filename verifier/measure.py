"""Print latency and SQL-count measurements for the current starter code."""
from __future__ import annotations

import argparse
import json
import math
import os
import statistics
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
API_DIR = ROOT / "starter" / "api"
sys.path.insert(0, str(API_DIR))


def p95(values: list[float]) -> float:
    ordered = sorted(values)
    return ordered[max(0, math.ceil(0.95 * len(ordered)) - 1)]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--label", default="current")
    args = parser.parse_args()

    with tempfile.TemporaryDirectory() as tmp:
        os.environ["TASKBOARD_DB"] = str(Path(tmp) / "measure.db")
        from fastapi.testclient import TestClient
        from sqlalchemy import event

        from app.database import engine
        from app.main import app
        from app.seed import seed_db

        seed_db(reset=True)
        state = {"sql": 0}

        def before_cursor_execute(conn, cursor, statement, parameters, context, executemany):
            state["sql"] += 1

        event.listen(engine, "before_cursor_execute", before_cursor_execute)
        results: dict[str, dict] = {}
        try:
            with TestClient(app) as client:
                client.get("/api/healthz")
                cases = [
                    ("limit_50", {"limit": 50}, 15, 5),
                    ("limit_5000", {"limit": 5000}, 5, 1),
                    ("tag_filter_limit_50", {"tag": "frontend", "limit": 50}, 8, 2),
                ]
                for name, params, samples, warmups in cases:
                    for _ in range(warmups):
                        client.get("/api/tasks", params=params)
                    timings: list[float] = []
                    sql_counts: list[int] = []
                    response_bytes = 0
                    for _ in range(samples):
                        state["sql"] = 0
                        started = time.perf_counter()
                        response = client.get("/api/tasks", params=params)
                        elapsed_ms = (time.perf_counter() - started) * 1000
                        assert response.status_code == 200, response.text
                        timings.append(elapsed_ms)
                        sql_counts.append(state["sql"])
                        response_bytes = len(response.content)
                    results[name] = {
                        "samples": samples,
                        "p50_ms": round(statistics.median(timings), 2),
                        "p95_ms": round(p95(timings), 2),
                        "min_ms": round(min(timings), 2),
                        "max_ms": round(max(timings), 2),
                        "sql_per_request": max(set(sql_counts), key=sql_counts.count),
                        "sql_all_equal": len(set(sql_counts)) == 1,
                        "response_bytes": response_bytes,
                    }
        finally:
            event.remove(engine, "before_cursor_execute", before_cursor_execute)
            engine.dispose()

        print(json.dumps({"label": args.label, "metrics": results}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
