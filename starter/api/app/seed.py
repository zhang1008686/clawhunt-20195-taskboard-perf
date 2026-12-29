from __future__ import annotations

import random
from datetime import datetime, timedelta

from sqlalchemy import delete, func, insert, select

from app.database import SessionLocal, init_db
from app.models import Tag, Task, User, task_tags

SEED = 42
TASK_COUNT = 5000
TAGS_PER_TASK = 2

STATUSES = ["todo", "in_progress", "blocked", "done"]
PRIORITIES = ["low", "medium", "high", "urgent"]
TAG_NAMES = [
    "frontend", "backend", "api", "database", "performance", "bug", "feature",
    "refactor", "testing", "docs", "design", "security", "mobile", "devops",
    "analytics", "billing", "search", "onboarding", "accessibility", "content",
]
TAG_COLORS = {
    "frontend": "#2563eb", "backend": "#7c3aed", "api": "#0891b2", "database": "#0f766e",
    "performance": "#ea580c", "bug": "#dc2626", "feature": "#16a34a", "refactor": "#4f46e5",
    "testing": "#ca8a04", "docs": "#64748b", "design": "#db2777", "security": "#b91c1c",
    "mobile": "#0d9488", "devops": "#9333ea", "analytics": "#0284c7", "billing": "#a16207",
    "search": "#be185d", "onboarding": "#15803d", "accessibility": "#4338ca", "content": "#57534e",
}
USERS = [
    "Avery Chen", "Maya Patel", "Noah Williams", "Sofia Rossi", "Liam Okafor",
    "Hana Sato", "Diego Alvarez", "Priya Nair", "Ethan Brooks", "Zoe Martin",
]


def seed_db(reset: bool = True) -> dict[str, int]:
    init_db()
    rng = random.Random(SEED)
    with SessionLocal() as db:
        if db.scalar(select(func.count()).select_from(Task)) and not reset:
            return {"tasks": db.scalar(select(func.count()).select_from(Task)) or 0}

        if reset:
            db.execute(delete(task_tags))
            db.execute(delete(Task))
            db.execute(delete(Tag))
            db.execute(delete(User))
            db.commit()

        users = [User(id=i + 1, name=name, role="member" if i else "lead") for i, name in enumerate(USERS)]
        tags = [
            Tag(id=i + 1, name=name, color=TAG_COLORS[name])
            for i, name in enumerate(TAG_NAMES)
        ]
        db.add_all(users)
        db.add_all(tags)
        db.flush()

        base = datetime(2025, 1, 1, 8, 0, 0)
        tasks: list[Task] = []
        links: list[dict[str, int]] = []
        for i in range(1, TASK_COUNT + 1):
            created = base + timedelta(minutes=17 * i)
            status = STATUSES[i % len(STATUSES)] if i % 7 else rng.choice(STATUSES)
            priority = PRIORITIES[(i * 3) % len(PRIORITIES)]
            assignee_id = None if i % 13 == 0 else ((i * 7) % len(users)) + 1
            title_prefix = ["Build", "Fix", "Refactor", "Review", "Ship"][i % 5]
            area = ["task board", "report export", "billing view", "search flow", "tag picker"][i % 5]
            task = Task(
                id=i,
                title=f"{title_prefix} {area} batch {i:04d}",
                description=(
                    f"Seeded task {i:04d}. Verify the board filter, ownership and status flow. "
                    "This description is intentionally long enough to resemble a real backlog item."
                ),
                status=status,
                priority=priority,
                assignee_id=assignee_id,
                created_at=created,
                updated_at=created + timedelta(hours=(i % 9)),
                due_at=created + timedelta(days=3 + (i % 10)) if i % 5 else None,
                estimate_hours=(i % 8) + 1,
            )
            tasks.append(task)
            chosen = {((i * 7 + j * 5) % len(tags)) + 1 for j in range(TAGS_PER_TASK)}
            while len(chosen) < TAGS_PER_TASK:
                chosen.add(rng.randint(1, len(tags)))
            for tag_id in chosen:
                links.append({"task_id": i, "tag_id": tag_id})

        db.add_all(tasks)
        db.flush()
        db.execute(insert(task_tags), links)
        db.commit()
        return {"users": len(users), "tags": len(tags), "tasks": len(tasks), "task_tags": len(links)}


if __name__ == "__main__":
    print(seed_db())
