from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.cursor import decode_cursor, encode_cursor
from app.database import get_db, init_db
from app.models import Tag, Task
from app.serializers import serialize_task

STATUSES = ["todo", "in_progress", "blocked", "done"]
PRIORITIES = ["low", "medium", "high", "urgent"]
MAX_PAGE_SIZE = 5000


class StatusUpdate(BaseModel):
    status: str


app = FastAPI(title="TaskBoard API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def _startup() -> None:
    init_db()


def _validate_enum(name: str, value: str | None, allowed: list[str]) -> None:
    if value is not None and value not in allowed:
        raise HTTPException(status_code=422, detail=f"invalid {name}: {value}")


def _filter_and_sort(tasks: list[Task], status: str | None, priority: str | None, tag: str | None, q: str | None) -> list[Task]:
    rows = list(tasks)
    if status is not None:
        rows = [task for task in rows if task.status == status]
    if priority is not None:
        rows = [task for task in rows if task.priority == priority]
    if tag is not None:
        needle = tag.lower()
        rows = [task for task in rows if any(item.name.lower() == needle for item in task.tags)]
    if q:
        needle = q.lower()
        rows = [
            task
            for task in rows
            if needle in task.title.lower() or needle in (task.description or "").lower()
        ]
    rows.sort(key=lambda task: (task.created_at, task.id), reverse=True)
    return rows


@app.get("/api/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/tasks")
def list_tasks(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=MAX_PAGE_SIZE),
    limit: int | None = Query(default=None, ge=1, le=MAX_PAGE_SIZE),
    status: str | None = None,
    priority: str | None = None,
    tag: str | None = None,
    q: str | None = None,
    cursor: str | None = None,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    _validate_enum("status", status, STATUSES)
    _validate_enum("priority", priority, PRIORITIES)
    size = limit if limit is not None else page_size

    # Deliberate starter behaviour: read every row into memory and do the
    # filtering, sorting and counting in Python instead of in SQL.
    all_tasks = db.scalars(select(Task)).all()
    rows = _filter_and_sort(all_tasks, status, priority, tag, q)
    total = len(rows)

    if cursor is not None:
        try:
            cursor_created, cursor_id = decode_cursor(cursor)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail="invalid cursor") from exc
        rows = [
            task
            for task in rows
            if (task.created_at, task.id) < (cursor_created, cursor_id)
        ]

    start = (page - 1) * size
    page_rows = rows[start : start + size]
    items = [serialize_task(task) for task in page_rows]
    has_more = start + len(page_rows) < total
    total_pages = max(1, math.ceil(total / size))

    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": size,
        "total_pages": total_pages,
        "has_more": has_more,
        "next_cursor": encode_cursor(page_rows[-1]) if has_more and page_rows else None,
    }


@app.get("/api/tasks/{task_id}")
def get_task(task_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    task = db.get(Task, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="task not found")
    return serialize_task(task)


@app.patch("/api/tasks/{task_id}/status")
def update_status(task_id: int, payload: StatusUpdate, db: Session = Depends(get_db)) -> dict[str, Any]:
    if payload.status not in STATUSES:
        raise HTTPException(status_code=422, detail=f"invalid status: {payload.status}")
    task = db.get(Task, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="task not found")
    task.status = payload.status
    task.updated_at = datetime.now(timezone.utc).replace(tzinfo=None)
    db.commit()
    db.refresh(task)
    return serialize_task(task)


@app.get("/api/stats")
def stats(db: Session = Depends(get_db)) -> dict[str, Any]:
    rows = db.scalars(select(Task)).all()
    by_status = {name: 0 for name in STATUSES}
    by_priority = {name: 0 for name in PRIORITIES}
    for task in rows:
        by_status[task.status] = by_status.get(task.status, 0) + 1
        by_priority[task.priority] = by_priority.get(task.priority, 0) + 1
    return {"total": len(rows), "by_status": by_status, "by_priority": by_priority}


@app.get("/api/tags")
def list_tags(db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    rows = db.scalars(select(Tag).order_by(Tag.name)).all()
    return [{"id": row.id, "name": row.name, "color": row.color} for row in rows]
