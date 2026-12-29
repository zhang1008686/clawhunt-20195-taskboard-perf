from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
API_DIR = ROOT / "starter" / "api"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))


@pytest.fixture(scope="session")
def client(tmp_path_factory):
    db_path = tmp_path_factory.mktemp("verifier") / "verifier.db"
    os.environ["TASKBOARD_DB"] = str(db_path)

    from fastapi.testclient import TestClient
    from app.main import app
    from app.seed import seed_db

    info = seed_db(reset=True)
    assert info["tasks"] == 5000
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def sql_counter(client):
    from sqlalchemy import event
    from app.database import engine

    state = {"count": 0}

    def before_cursor_execute(conn, cursor, statement, parameters, context, executemany):
        state["count"] += 1

    event.listen(engine, "before_cursor_execute", before_cursor_execute)
    try:
        yield state
    finally:
        event.remove(engine, "before_cursor_execute", before_cursor_execute)
