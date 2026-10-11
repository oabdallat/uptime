from fastapi.testclient import TestClient

from src.i18n.keys import Keys


def test_status_without_launch_token_returns_401(client: TestClient):
    response = client.get("/api/v1/vault/status")
    assert response.status_code == 401
    assert response.json()["message_code"] == Keys.vault.invalid_launch_token


def test_status_starts_unprotected_and_unlocked(client: TestClient, launch_headers: dict):
    response = client.get("/api/v1/vault/status", headers=launch_headers)
    assert response.status_code == 200
    body = response.json()
    assert body == {"isProtected": False, "isUnlocked": True, "keyError": False, "unlockMethod": "none"}


def test_set_password_protects_and_stays_unlocked(client: TestClient, launch_headers: dict):
    response = client.post(
        "/api/v1/vault/password", json={"newPassword": "hunter22"}, headers=launch_headers
    )
    assert response.status_code == 201
    assert response.json() == {"isProtected": True, "isUnlocked": True, "keyError": False, "unlockMethod": "password"}

    status_response = client.get("/api/v1/vault/status", headers=launch_headers)
    assert status_response.json() == {"isProtected": True, "isUnlocked": True, "keyError": False, "unlockMethod": "password"}


def test_set_password_twice_returns_409(client: TestClient, launch_headers: dict):
    client.post("/api/v1/vault/password", json={"newPassword": "hunter22"}, headers=launch_headers)
    response = client.post(
        "/api/v1/vault/password", json={"newPassword": "another11"}, headers=launch_headers
    )
    assert response.status_code == 409
    assert response.json()["message_code"] == Keys.vault.already_setup


def test_lock_then_unlock_round_trip(client: TestClient, launch_headers: dict):
    client.post("/api/v1/vault/password", json={"newPassword": "hunter22"}, headers=launch_headers)

    lock_response = client.post("/api/v1/vault/lock", headers=launch_headers)
    assert lock_response.status_code == 200
    assert lock_response.json() == {"isProtected": True, "isUnlocked": False, "keyError": False, "unlockMethod": "password"}

    status_response = client.get("/api/v1/vault/status", headers=launch_headers)
    assert status_response.json() == {"isProtected": True, "isUnlocked": False, "keyError": False, "unlockMethod": "password"}

    wrong_unlock = client.post(
        "/api/v1/vault/unlock", json={"password": "wrong-password"}, headers=launch_headers
    )
    assert wrong_unlock.status_code == 401
    assert wrong_unlock.json()["message_code"] == Keys.vault.incorrect_password

    unlock_response = client.post(
        "/api/v1/vault/unlock", json={"password": "hunter22"}, headers=launch_headers
    )
    assert unlock_response.status_code == 200
    assert unlock_response.json() == {"isProtected": True, "isUnlocked": True, "keyError": False, "unlockMethod": "password"}


def test_lock_without_protection_returns_409(client: TestClient, launch_headers: dict):
    response = client.post("/api/v1/vault/lock", headers=launch_headers)
    assert response.status_code == 409
    assert response.json()["message_code"] == Keys.vault.not_protected


def test_change_password_then_old_password_no_longer_unlocks(
    client: TestClient, launch_headers: dict
):
    client.post("/api/v1/vault/password", json={"newPassword": "hunter22"}, headers=launch_headers)

    wrong_change = client.put(
        "/api/v1/vault/password",
        json={"currentPassword": "not-it", "newPassword": "newpass99"},
        headers=launch_headers,
    )
    assert wrong_change.status_code == 401

    change_response = client.put(
        "/api/v1/vault/password",
        json={"currentPassword": "hunter22", "newPassword": "newpass99"},
        headers=launch_headers,
    )
    assert change_response.status_code == 200
    assert change_response.json() == {"isProtected": True, "isUnlocked": True, "keyError": False, "unlockMethod": "password"}

    client.post("/api/v1/vault/lock", headers=launch_headers)

    old_unlock = client.post(
        "/api/v1/vault/unlock", json={"password": "hunter22"}, headers=launch_headers
    )
    assert old_unlock.status_code == 401

    new_unlock = client.post(
        "/api/v1/vault/unlock", json={"password": "newpass99"}, headers=launch_headers
    )
    assert new_unlock.status_code == 200


def test_remove_password_reverts_to_unprotected(client: TestClient, launch_headers: dict):
    client.post("/api/v1/vault/password", json={"newPassword": "hunter22"}, headers=launch_headers)

    wrong_remove = client.request(
        "DELETE",
        "/api/v1/vault/password",
        json={"currentPassword": "not-it"},
        headers=launch_headers,
    )
    assert wrong_remove.status_code == 401

    remove_response = client.request(
        "DELETE",
        "/api/v1/vault/password",
        json={"currentPassword": "hunter22"},
        headers=launch_headers,
    )
    assert remove_response.status_code == 200
    assert remove_response.json() == {"isProtected": False, "isUnlocked": True, "keyError": False, "unlockMethod": "none"}


def test_weak_password_returns_422(client: TestClient, launch_headers: dict):
    response = client.post(
        "/api/v1/vault/password", json={"newPassword": "short"}, headers=launch_headers
    )
    assert response.status_code == 422
