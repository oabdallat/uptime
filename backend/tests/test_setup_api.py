from fastapi.testclient import TestClient


def test_setup_without_launch_token_returns_401(client: TestClient):
    assert client.get("/api/v1/setup").status_code == 401
    assert client.post("/api/v1/setup/complete").status_code == 401


def test_setup_starts_incomplete(client: TestClient, launch_headers: dict):
    response = client.get("/api/v1/setup", headers=launch_headers)
    assert response.status_code == 200
    assert response.json() == {"isCompleted": False}


def test_complete_setup_is_persisted_and_idempotent(client: TestClient, launch_headers: dict):
    first = client.post("/api/v1/setup/complete", headers=launch_headers)
    assert first.status_code == 200
    assert first.json() == {"isCompleted": True}

    second = client.post("/api/v1/setup/complete", headers=launch_headers)
    assert second.json() == {"isCompleted": True}

    assert client.get("/api/v1/setup", headers=launch_headers).json() == {"isCompleted": True}


def test_setup_is_readable_while_the_vault_is_locked(client: TestClient, launch_headers: dict):
    client.post("/api/v1/vault/password", json={"newPassword": "hunter22"}, headers=launch_headers)
    client.post("/api/v1/vault/lock", headers=launch_headers)

    assert client.get("/api/v1/setup", headers=launch_headers).status_code == 200
