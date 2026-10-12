from collections.abc import Generator
from typing import cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.api.dependencies import get_autostart_service
from src.application.interfaces.i_autostart_service import IAutostartService
from src.i18n.keys import Keys


class _FakeAutostart(IAutostartService):
    def __init__(self, *, available: bool = True, fail: bool = False) -> None:
        self.available = available
        self.fail = fail
        self.enabled = False

    def is_available(self) -> bool:
        return self.available

    def is_enabled(self) -> bool:
        return self.enabled

    def set_enabled(self, enabled: bool) -> None:
        if self.fail:
            raise PermissionError("registry is read-only")
        self.enabled = enabled


@pytest.fixture
def fake(client: TestClient) -> Generator[_FakeAutostart, None, None]:
    app = cast(FastAPI, client.app)
    service = _FakeAutostart()
    app.dependency_overrides[get_autostart_service] = lambda: service
    yield service
    app.dependency_overrides.pop(get_autostart_service, None)


def test_autostart_without_launch_token_returns_401(client: TestClient):
    assert client.get("/api/v1/autostart").status_code == 401


def test_autostart_is_unavailable_outside_the_installed_app(client: TestClient, launch_headers: dict):
    assert client.get("/api/v1/autostart", headers=launch_headers).json() == {
        "isAvailable": False,
        "isEnabled": False,
    }
    response = client.put("/api/v1/autostart", json={"enabled": True}, headers=launch_headers)
    assert response.status_code == 409
    assert response.json()["message_code"] == Keys.autostart.unavailable


def test_autostart_round_trip(client: TestClient, launch_headers: dict, fake: _FakeAutostart):
    on = client.put("/api/v1/autostart", json={"enabled": True}, headers=launch_headers)
    assert on.status_code == 200
    assert on.json() == {"isAvailable": True, "isEnabled": True}
    assert fake.enabled is True
    assert client.get("/api/v1/autostart", headers=launch_headers).json()["isEnabled"] is True

    off = client.put("/api/v1/autostart", json={"enabled": False}, headers=launch_headers)
    assert off.json() == {"isAvailable": True, "isEnabled": False}


def test_autostart_write_failure_returns_500_with_a_translatable_code(
    client: TestClient, launch_headers: dict, fake: _FakeAutostart
):
    fake.fail = True
    response = client.put("/api/v1/autostart", json={"enabled": True}, headers=launch_headers)
    assert response.status_code == 500
    assert response.json()["message_code"] == Keys.autostart.failed


def test_autostart_requires_an_unlocked_vault(client: TestClient, launch_headers: dict, fake: _FakeAutostart):
    client.post("/api/v1/vault/password", json={"newPassword": "hunter22"}, headers=launch_headers)
    client.post("/api/v1/vault/lock", headers=launch_headers)

    assert client.get("/api/v1/autostart", headers=launch_headers).status_code == 423
