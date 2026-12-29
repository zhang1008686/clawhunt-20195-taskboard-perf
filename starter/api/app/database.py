from __future__ import annotations

import os
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

API_DIR = Path(__file__).resolve().parents[1]
DEFAULT_DB = API_DIR / "taskboard.db"


def database_url() -> str:
    raw = os.getenv("TASKBOARD_DB", str(DEFAULT_DB))
    if raw.startswith("sqlite:///") or "://" in raw:
        return raw
    return "sqlite:///" + str(Path(raw).resolve())


DATABASE_URL = database_url()
engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {},
    future=True,
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


INDEX_STATEMENTS = (
    "CREATE INDEX IF NOT EXISTS ix_tasks_created_id ON tasks (created_at, id)",
    "CREATE INDEX IF NOT EXISTS ix_tasks_status_created_id ON tasks (status, created_at, id)",
    "CREATE INDEX IF NOT EXISTS ix_tasks_priority_created_id ON tasks (priority, created_at, id)",
    "CREATE INDEX IF NOT EXISTS ix_tasks_assignee_id ON tasks (assignee_id)",
    "CREATE INDEX IF NOT EXISTS ix_task_tags_tag_id_task_id ON task_tags (tag_id, task_id)",
)


def init_db() -> None:
    import app.models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    with engine.begin() as connection:
        for statement in INDEX_STATEMENTS:
            connection.exec_driver_sql(statement)
