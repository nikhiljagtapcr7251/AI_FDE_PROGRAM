import logging

from fastapi.testclient import TestClient

from app.config import ACCESS_TOKEN_EXPIRE_MINUTES


def register_and_login(
    client: TestClient,
    username: str = "alice",
) -> dict[str, str]:
    registration = client.post(
        "/auth/register",
        json={"username": username, "password": "correct-horse-42"},
    )
    assert registration.status_code == 201
    assert "password_hash" not in registration.json()

    login = client.post(
        "/auth/token",
        json={"username": username, "password": "correct-horse-42"},
    )
    assert login.status_code == 200
    assert login.json()["expires_in"] == ACCESS_TOKEN_EXPIRE_MINUTES * 60
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_health_middleware_and_cors(client: TestClient) -> None:
    response = client.get("/health", headers={"Origin": "http://localhost:3000"})

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert float(response.headers["X-Process-Time"]) >= 0
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"


def test_register_login_and_task_crud(client: TestClient, caplog) -> None:
    caplog.set_level(logging.INFO, logger="app.background")
    headers = register_and_login(client)

    created = client.post(
        "/tasks/",
        json={"title": "Learn FastAPI", "description": "Build a small REST API"},
        headers=headers,
    )
    assert created.status_code == 201
    task_id = created.json()["id"]
    assert created.json()["completed"] is False
    assert f"task id={task_id}" in caplog.text

    listed = client.get("/tasks/?completed=false&limit=5", headers=headers)
    assert listed.status_code == 200
    assert [task["id"] for task in listed.json()] == [task_id]

    fetched = client.get(f"/tasks/{task_id}", headers=headers)
    assert fetched.status_code == 200

    updated = client.patch(
        f"/tasks/{task_id}",
        json={"completed": True},
        headers=headers,
    )
    assert updated.status_code == 200
    assert updated.json()["completed"] is True

    completed = client.get("/tasks/?completed=true", headers=headers)
    assert [task["id"] for task in completed.json()] == [task_id]

    deleted = client.delete(f"/tasks/{task_id}", headers=headers)
    assert deleted.status_code == 204
    assert client.get(f"/tasks/{task_id}", headers=headers).status_code == 404


def test_validation_authentication_and_user_isolation(client: TestClient) -> None:
    assert client.post("/tasks/", json={"title": "No token"}).status_code == 401

    alice_headers = register_and_login(client, "alice")
    bob_headers = register_and_login(client, "bob")
    task = client.post(
        "/tasks/",
        json={"title": "Private task"},
        headers=alice_headers,
    ).json()

    assert client.get(f"/tasks/{task['id']}", headers=bob_headers).status_code == 404
    assert client.post(
        "/tasks/",
        json={"title": ""},
        headers=alice_headers,
    ).status_code == 422
    assert client.patch(
        f"/tasks/{task['id']}",
        json={},
        headers=alice_headers,
    ).status_code == 422
    assert client.post(
        "/auth/register",
        json={"username": "alice", "password": "correct-horse-42"},
    ).status_code == 409
    assert client.post(
        "/auth/token",
        json={"username": "alice", "password": "wrong-password"},
    ).status_code == 401
