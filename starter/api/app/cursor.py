from __future__ import annotations

import base64
import json
from datetime import datetime


def encode_cursor(task) -> str:
    payload = {"created_at": task.created_at.isoformat(), "id": task.id}
    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def decode_cursor(value: str) -> tuple[datetime, int]:
    try:
        padded = value + "=" * (-len(value) % 4)
        payload = json.loads(base64.urlsafe_b64decode(padded.encode("ascii")))
        return datetime.fromisoformat(payload["created_at"]), int(payload["id"])
    except Exception as exc:  # noqa: BLE001
        raise ValueError("invalid cursor") from exc
