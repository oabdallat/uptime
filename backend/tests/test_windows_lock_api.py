import sys
from collections.abc import Generator
from typing import cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.api.dependencies import get_windows_verifier
from src.application.interfaces.i_windows_verifier import IWindowsVerifier, WindowsVerification
from src.i18n.keys import Keys
from src.infrastructure.services.security.key_holder import key_holder

if sys.platform != "win32":
    pytest.skip("The Windows lock routes exist only on Windows", allow_module_level=True)


class _FakeVerifier(IWindowsVerifier):
    def __init__(self) -> None:
        self.outcome: WindowsVerification = "verified"
        self.available = True
        self.reasons: list[str] = []

    async def is_available(self) -> bool:
        return self.available

    async def verify(self, reason: str) -> WindowsVerification:
        self.reasons.append(reason)
        return self.outcome


@pytest.fixture
def verifier(client: TestClient) -> Generator[_FakeVerifier, None, None]:
    fake = _FakeVerifier()
    app = cast(FastAPI, client.app)
    app.dependency_overrides[get_windows_verifier] = lambda: fake
    yield fake
    app.dependency_overrides.pop(get_windows_verifier, None)


def _status(client: TestClient, headers: dict) -> dict:
    return client.get("/api/v1/vault/status", headers=headers).json()


def _enable(client: TestClient, headers: dict):
    return client.post("/api/v1/vault/windows-lock", headers=headers)


def test_the_option_reports_whether_windows_can_be_asked(
    client: TestClient, launch_headers: dict, verifier: _FakeVerifier
):
    assert client.get("/api/v1/vault/windows-lock", headers=launch_headers).json() == {
        "isAvailable": True
    }
    verifier.available = False
    assert client.get("/api/v1/vault/windows-lock", headers=launch_headers).json() == {
        "isAvailable": False
    }


def test_enabling_asks_windows_first_and_keeps_the_vault_unlocked(
    client: TestClient, launch_headers: dict, verifier: _FakeVerifier
):
    response = _enable(client, launch_headers)

    assert response.status_code == 201
    assert response.json() == {
        "isProtected": True,
        "isUnlocked": True,
        "keyError": False,
        "unlockMethod": "windows",
    }
    assert len(verifier.reasons) == 1
    assert _status(client, launch_headers)["unlockMethod"] == "windows"


@pytest.mark.parametrize(
    ("outcome", "status_code", "code"),
    [
        ("denied", 401, Keys.vault.windows_denied),
        ("unavailable", 409, Keys.vault.windows_unavailable),
    ],
)
def test_enabling_is_refused_unless_windows_confirms(
    client: TestClient,
    launch_headers: dict,
    verifier: _FakeVerifier,
    outcome: WindowsVerification,
    status_code: int,
    code: str,
):
    verifier.outcome = outcome

    response = _enable(client, launch_headers)

    assert response.status_code == status_code
    assert response.json()["message_code"] == code
    assert _status(client, launch_headers)["unlockMethod"] == "none"


def test_enabling_needs_the_vault_unlocked(
    client: TestClient, launch_headers: dict, verifier: _FakeVerifier
):
    key_holder.clear()

    response = _enable(client, launch_headers)

    assert response.status_code == 423
    assert verifier.reasons == []


def test_a_master_password_and_the_windows_lock_exclude_each_other(
    client: TestClient, launch_headers: dict, verifier: _FakeVerifier
):
    client.post("/api/v1/vault/password", json={"newPassword": "hunter22"}, headers=launch_headers)
    refused = _enable(client, launch_headers)
    assert refused.status_code == 409
    assert refused.json()["message_code"] == Keys.vault.password_protected

    client.request(
        "DELETE", "/api/v1/vault/password", json={"currentPassword": "hunter22"}, headers=launch_headers
    )
    assert _enable(client, launch_headers).status_code == 201

    refused = client.post(
        "/api/v1/vault/password", json={"newPassword": "hunter22"}, headers=launch_headers
    )
    assert refused.status_code == 409
    assert refused.json()["message_code"] == Keys.vault.windows_lock_enabled


def test_locking_then_unlocking_goes_through_windows(
    client: TestClient, launch_headers: dict, verifier: _FakeVerifier
):
    _enable(client, launch_headers)

    locked = client.post("/api/v1/vault/lock", headers=launch_headers)
    assert locked.json() == {
        "isProtected": True,
        "isUnlocked": False,
        "keyError": False,
        "unlockMethod": "windows",
    }
    assert key_holder.is_unlocked() is False

    verifier.outcome = "denied"
    denied = client.post("/api/v1/vault/unlock/windows", headers=launch_headers)
    assert denied.status_code == 401
    assert key_holder.is_unlocked() is False

    verifier.outcome = "unavailable"
    unavailable = client.post("/api/v1/vault/unlock/windows", headers=launch_headers)
    assert unavailable.status_code == 409
    assert key_holder.is_unlocked() is False

    verifier.outcome = "verified"
    unlocked = client.post("/api/v1/vault/unlock/windows", headers=launch_headers)
    assert unlocked.status_code == 200
    assert unlocked.json()["isUnlocked"] is True
    assert key_holder.is_unlocked() is True


def test_unlocking_with_windows_needs_the_lock_to_be_on(
    client: TestClient, launch_headers: dict, verifier: _FakeVerifier
):
    response = client.post("/api/v1/vault/unlock/windows", headers=launch_headers)

    assert response.status_code == 409
    assert response.json()["message_code"] == Keys.vault.windows_lock_not_enabled
    assert verifier.reasons == []


def test_the_password_unlock_does_not_open_a_windows_locked_vault(
    client: TestClient, launch_headers: dict, verifier: _FakeVerifier
):
    _enable(client, launch_headers)
    client.post("/api/v1/vault/lock", headers=launch_headers)

    response = client.post("/api/v1/vault/unlock", json={"password": "anything1"}, headers=launch_headers)

    assert response.status_code == 409
    assert key_holder.is_unlocked() is False


def test_turning_the_lock_off_asks_windows_too(
    client: TestClient, launch_headers: dict, verifier: _FakeVerifier
):
    _enable(client, launch_headers)

    verifier.outcome = "denied"
    refused = client.delete("/api/v1/vault/windows-lock", headers=launch_headers)
    assert refused.status_code == 401
    assert _status(client, launch_headers)["unlockMethod"] == "windows"

    verifier.outcome = "verified"
    response = client.delete("/api/v1/vault/windows-lock", headers=launch_headers)
    assert response.status_code == 200
    assert response.json() == {
        "isProtected": False,
        "isUnlocked": True,
        "keyError": False,
        "unlockMethod": "none",
    }
    assert client.post("/api/v1/vault/lock", headers=launch_headers).status_code == 409


def test_turning_off_a_lock_that_is_not_on_returns_409(
    client: TestClient, launch_headers: dict, verifier: _FakeVerifier
):
    response = client.delete("/api/v1/vault/windows-lock", headers=launch_headers)

    assert response.status_code == 409
    assert response.json()["message_code"] == Keys.vault.windows_lock_not_enabled
