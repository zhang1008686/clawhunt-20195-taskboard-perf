from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session, selectinload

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


def _conditions(status: str | None, priority: str | None, tag: str | None, q: str | None):
    conditions = []
    if status is not None:
        conditions.append(Task.status == status)
    if priority is not None:
        conditions.append(Task.priority == priority)
    if tag is not None:
        conditions.append(Task.tags.any(Tag.name == tag))
    if q:
        conditions.append(or_(Task.title.ilike(f"%{q}%"), Task.description.ilike(f"%{q}%")))
    return conditions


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
    conditions = _conditions(status, priority, tag, q)
    total = db.scalar(select(func.count()).select_from(Task).where(*conditions)) or 0

    query_conditions = list(conditions)
    if cursor is not None:
        try:
            cursor_created, cursor_id = decode_cursor(cursor)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail="invalid cursor") from exc
        query_conditions.append(
            or_(
                Task.created_at < cursor_created,
                and_(Task.created_at == cursor_created, Task.id < cursor_id),
            )
        )
        offset = 0
    else:
        offset = (page - 1) * size

    statement = (
        select(Task)
        .where(*query_conditions)
        .options(selectinload(Task.assignee), selectinload(Task.tags))
        .order_by(Task.created_at.desc(), Task.id.desc())
        .offset(offset)
        .limit(size)
    )
    page_rows = list(db.scalars(statement).all())
    items = [serialize_task(task) for task in page_rows]
    has_more = len(page_rows) == size and (offset + len(page_rows) < total)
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
    statement = (
        select(Task)
        .where(Task.id == task_id)
        .options(selectinload(Task.assignee), selectinload(Task.tags))
    )
    task = db.scalar(statement)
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
    by_status = {name: 0 for name in STATUSES}
    by_priority = {name: 0 for name in PRIORITIES}
    status_rows = db.execute(select(Task.status, func.count()).group_by(Task.status)).all()
    priority_rows = db.execute(select(Task.priority, func.count()).group_by(Task.priority)).all()
    for name, count in status_rows:
        by_status[name] = count
    for name, count in priority_rows:
        by_priority[name] = count
    return {
        "total": sum(by_status.values()),
        "by_status": by_status,
        "by_priority": by_priority,
    }


@app.get("/api/tags")
def list_tags(db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    rows = db.scalars(select(Tag).order_by(Tag.name)).all()
    return [{"id": row.id, "name": row.name, "color": row.color} for row in rows]
