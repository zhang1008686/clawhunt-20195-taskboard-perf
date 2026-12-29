from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

API_DIR = Path(__file__).resolve().parents[1]
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))


@pytest.fixture(scope="session", autouse=True)
def seeded_database(tmp_path_factory):
    db_path = tmp_path_factory.mktemp("taskboard") / "functional.db"
    os.environ["TASKBOARD_DB"] = str(db_path)
    from app.seed import seed_db

    info = seed_db(reset=True)
    assert info["tasks"] == 5000
    return info


@pytest.fixture(scope="session")
def client(seeded_database):
    from fastapi.testclient import TestClient
    from app.main import app

    with TestClient(app) as test_client:
        yield test_client
