from __future__ import annotations

STATUSES = {"todo", "in_progress", "blocked", "done"}
PRIORITIES = {"low", "medium", "high", "urgent"}


def test_healthz(client):
    response = client.get("/api/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_default_list_contract_and_order(client):
    response = client.get("/api/tasks")
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 5000
    assert body["page"] == 1
    assert body["page_size"] == 50
    assert body["total_pages"] == 100
    assert len(body["items"]) == 50
    assert body["has_more"] is True
    assert [item["id"] for item in body["items"][:3]] == [5000, 4999, 4998]

    item = body["items"][0]
    assert set(item) == {
        "id", "title", "description", "status", "priority", "assignee", "tags",
        "created_at", "updated_at", "due_at", "estimate_hours",
    }
    assert item["status"] in STATUSES
    assert item["priority"] in PRIORITIES


def test_pagination_and_last_page(client):
    second = client.get("/api/tasks", params={"page": 2, "page_size": 50}).json()
    assert second["items"][0]["id"] == 4950
    assert second["page"] == 2

    last = client.get("/api/tasks", params={"page": 100, "page_size": 50}).json()
    assert len(last["items"]) == 50
    assert last["items"][-1]["id"] == 1
    assert last["has_more"] is False
    assert last["next_cursor"] is None


def test_limit_alias(client):
    body = client.get("/api/tasks", params={"limit": 10}).json()
    assert body["page_size"] == 10
    assert len(body["items"]) == 10


def test_filter_status(client):
    body = client.get("/api/tasks", params={"status": "blocked", "limit": 5000}).json()
    assert body["total"] > 0
    assert all(item["status"] == "blocked" for item in body["items"])
    assert body["total"] == len(body["items"])


def test_filter_priority(client):
    body = client.get("/api/tasks", params={"priority": "urgent", "limit": 5000}).json()
    assert body["total"] > 0
    assert all(item["priority"] == "urgent" for item in body["items"])


def test_filter_tag(client):
    body = client.get("/api/tasks", params={"tag": "frontend", "limit": 5000}).json()
    assert body["total"] > 0
    assert all("frontend" in {tag["name"] for tag in item["tags"]} for item in body["items"])


def test_search_query(client):
    body = client.get("/api/tasks", params={"q": "batch 0042", "limit": 50}).json()
    assert body["total"] >= 1
    assert any(item["id"] == 42 for item in body["items"])


def test_combined_filters(client):
    body = client.get(
        "/api/tasks",
        params={"status": "done", "priority": "urgent", "limit": 5000},
    ).json()
    assert body["total"] > 0
    assert all(item["status"] == "done" and item["priority"] == "urgent" for item in body["items"])


def test_cursor_pagination_is_stable(client):
    first = client.get("/api/tasks", params={"limit": 20}).json()
    cursor = first["next_cursor"]
    assert cursor
    second = client.get("/api/tasks", params={"limit": 20, "cursor": cursor}).json()
    first_ids = [item["id"] for item in first["items"]]
    second_ids = [item["id"] for item in second["items"]]
    assert not set(first_ids) & set(second_ids)
    assert second_ids[0] < first_ids[-1]
    assert second["total"] == 5000


def test_get_task_detail(client):
    response = client.get("/api/tasks/123")
    assert response.status_code == 200
    body = response.json()
    assert body["id"] == 123
    assert body["title"].endswith("0123")
    assert isinstance(body["tags"], list) and len(body["tags"]) == 2


def test_get_missing_task(client):
    response = client.get("/api/tasks/999999")
    assert response.status_code == 404


def test_update_status_and_invalid_input(client):
    before = client.get("/api/tasks/17").json()["status"]
    target = "done" if before != "done" else "todo"
    updated = client.patch("/api/tasks/17/status", json={"status": target})
    assert updated.status_code == 200
    assert updated.json()["status"] == target
    assert client.get("/api/tasks/17").json()["status"] == target

    restored = client.patch("/api/tasks/17/status", json={"status": before})
    assert restored.status_code == 200

    assert client.patch("/api/tasks/17/status", json={"status": "nope"}).status_code == 422
    assert client.patch("/api/tasks/999999/status", json={"status": "done"}).status_code == 404


def test_stats(client):
    body = client.get("/api/stats").json()
    assert body["total"] == 5000
    assert sum(body["by_status"].values()) == 5000
    assert sum(body["by_priority"].values()) == 5000
    assert set(body["by_status"]) == STATUSES
    assert set(body["by_priority"]) == PRIORITIES


def test_tags(client):
    body = client.get("/api/tags").json()
    assert len(body) == 20
    names = [item["name"] for item in body]
    assert names == sorted(names)
    assert len(set(names)) == 20


def test_validation_errors(client):
    assert client.get("/api/tasks", params={"status": "bad"}).status_code == 422
    assert client.get("/api/tasks", params={"priority": "bad"}).status_code == 422
    assert client.get("/api/tasks", params={"page": 0}).status_code == 422
    assert client.get("/api/tasks", params={"limit": 0}).status_code == 422
    assert client.get("/api/tasks", params={"cursor": "not-a-cursor"}).status_code == 422
