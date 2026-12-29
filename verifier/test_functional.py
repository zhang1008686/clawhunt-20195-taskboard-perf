from __future__ import annotations

STATUSES = {"todo", "in_progress", "blocked", "done"}
PRIORITIES = {"low", "medium", "high", "urgent"}


def test_health_contract(client):
    assert client.get("/api/healthz").json() == {"status": "ok"}


def test_task_list_contract(client):
    response = client.get("/api/tasks")
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 5000
    assert body["page"] == 1
    assert body["page_size"] == 50
    assert body["total_pages"] == 100
    assert len(body["items"]) == 50
    assert [item["id"] for item in body["items"][:4]] == [5000, 4999, 4998, 4997]
    required = {
        "id", "title", "description", "status", "priority", "assignee", "tags",
        "created_at", "updated_at", "due_at", "estimate_hours",
    }
    assert set(body["items"][0]) == required


def test_pagination_boundaries(client):
    page2 = client.get("/api/tasks", params={"page": 2}).json()
    assert page2["items"][0]["id"] == 4950
    page100 = client.get("/api/tasks", params={"page": 100}).json()
    assert len(page100["items"]) == 50
    assert page100["items"][-1]["id"] == 1
    assert page100["has_more"] is False
    assert page100["next_cursor"] is None


def test_filters(client):
    for params, field, value in [
        ({"status": "blocked", "limit": 5000}, "status", "blocked"),
        ({"priority": "urgent", "limit": 5000}, "priority", "urgent"),
    ]:
        body = client.get("/api/tasks", params=params).json()
        assert body["total"] > 0
        assert all(item[field] == value for item in body["items"])

    tagged = client.get("/api/tasks", params={"tag": "frontend", "limit": 5000}).json()
    assert tagged["total"] > 0
    assert all("frontend" in {tag["name"] for tag in item["tags"]} for item in tagged["items"])

    searched = client.get("/api/tasks", params={"q": "batch 0042"}).json()
    assert any(item["id"] == 42 for item in searched["items"])

    combined = client.get(
        "/api/tasks", params={"status": "done", "priority": "urgent", "limit": 5000}
    ).json()
    assert combined["total"] > 0
    assert all(item["status"] == "done" and item["priority"] == "urgent" for item in combined["items"])


def test_cursor_pagination(client):
    first = client.get("/api/tasks", params={"limit": 25}).json()
    assert first["next_cursor"]
    second = client.get("/api/tasks", params={"limit": 25, "cursor": first["next_cursor"]}).json()
    first_ids = [item["id"] for item in first["items"]]
    second_ids = [item["id"] for item in second["items"]]
    assert not set(first_ids) & set(second_ids)
    assert second_ids[0] < first_ids[-1]
    assert second["total"] == 5000


def test_task_detail(client):
    ok = client.get("/api/tasks/321")
    assert ok.status_code == 200
    assert ok.json()["id"] == 321
    assert len(ok.json()["tags"]) == 2
    assert client.get("/api/tasks/999999").status_code == 404


def test_status_update_roundtrip_and_validation(client):
    before = client.get("/api/tasks/33").json()["status"]
    target = "done" if before != "done" else "todo"
    response = client.patch("/api/tasks/33/status", json={"status": target})
    assert response.status_code == 200
    assert response.json()["status"] == target
    assert client.get("/api/tasks/33").json()["status"] == target

    restore = client.patch("/api/tasks/33/status", json={"status": before})
    assert restore.status_code == 200

    assert client.patch("/api/tasks/33/status", json={"status": "invalid"}).status_code == 422
    assert client.patch("/api/tasks/999999/status", json={"status": "done"}).status_code == 404


def test_stats_consistency(client):
    body = client.get("/api/stats").json()
    assert body["total"] == 5000
    assert sum(body["by_status"].values()) == 5000
    assert sum(body["by_priority"].values()) == 5000
    assert set(body["by_status"]) == STATUSES
    assert set(body["by_priority"]) == PRIORITIES


def test_tags_endpoint(client):
    body = client.get("/api/tags").json()
    assert len(body) == 20
    assert [item["name"] for item in body] == sorted(item["name"] for item in body)


def test_request_validation(client):
    cases = [
        {"status": "bad"},
        {"priority": "bad"},
        {"page": 0},
        {"limit": 0},
        {"cursor": "not-a-cursor"},
    ]
    for params in cases:
        assert client.get("/api/tasks", params=params).status_code == 422
