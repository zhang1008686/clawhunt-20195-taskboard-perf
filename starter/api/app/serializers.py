from __future__ import annotations

from datetime import datetime


def iso(value: datetime | None) -> str | None:
    if value is None:
        return None
    return value.replace(microsecond=0).isoformat() + "Z"


def serialize_task(task) -> dict:
    # Accessing task.assignee and task.tags issues one lazy query per relation.
    # The starter keeps this as-is on purpose: it is the N+1 bottleneck.
    assignee = task.assignee
    return {
        "id": task.id,
        "title": task.title,
        "description": task.description,
        "status": task.status,
        "priority": task.priority,
        "assignee": None if assignee is None else {"id": assignee.id, "name": assignee.name},
        "tags": [{"id": tag.id, "name": tag.name, "color": tag.color} for tag in task.tags],
        "created_at": iso(task.created_at),
        "updated_at": iso(task.updated_at),
        "due_at": iso(task.due_at),
        "estimate_hours": task.estimate_hours,
    }


def serialize_task_list(items: list) -> list[dict]:
    return [serialize_task(task) for task in items]
