"""One codebase, two deployments: what each mode exposes, and how each one guards the API."""

import sys

import pytest
from fastapi.testclient import TestClient

from src.api.security import CSRF_HEADER, CSRF_VALUE
from src.i18n.keys import Keys

_DESKTOP_ONLY_ROUTES = [
    ("GET", "/api/v1/autostart"),
    ("GET", "/api/v1/vault/windows-lock"),
    ("POST", "/api/v1/vault/unlock/windows"),
]
_SERVER_ONLY_ROUTES = [("GET", "/api/v1/session")]


# region Capabilities

def test_desktop_capabilities_are_public_and_describe_the_desktop_app(client: TestClient):
    response = client.get("/api/v1/capabilities")  # no launch token

    assert response.status_code == 200
    assert response.json() == {
        "mode": "desktop",
        "setupRequired": False,
        "database": "sqlite",
        "backups": True,
        "loginRequired": False,
        "windowsLock": sys.platform == "win32",
        "osNotifications": True,
        "autostart": True,
        "nativeFileAccess": True,
    }


def test_server_capabilities_are_public_and_describe_a_hosted_server(server_client: TestClient):
    response = server_client.get("/api/v1/capabilities")  # no session

    assert response.status_code == 200
    assert response.json() == {
        "mode": "server",
        "setupRequired": True,
        "database": "sqlite",
        "backups": True,
        "loginRequired": True,
        "windowsLock": False,
        "osNotifications": False,
        "autostart": False,
        "nativeFileAccess": False,
    }

# endregion Capabilities


# region Routes per mode

@pytest.mark.parametrize(("method", "path"), _SERVER_ONLY_ROUTES)
def test_desktop_has_no_sign_in_route(client: TestClient, launch_headers: dict, method: str, path: str):
    assert client.request(method, path, headers=launch_headers).status_code == 404


@pytest.mark.parametrize(("method", "path"), _DESKTOP_ONLY_ROUTES)
def test_server_has_no_windows_routes(server_client: TestClient, auth_headers: dict, method: str, path: str):
    assert server_client.request(method, path, headers=auth_headers).status_code == 404


def test_desktop_backups_use_folders_on_this_computer(client: TestClient, launch_headers: dict):
    response = client.post("/api/v1/backups", json={}, headers=launch_headers)

    assert response.status_code == 422  # `directory` is required


def test_server_backups_are_downloads_so_no_folder_is_needed(server_client: TestClient, auth_headers: dict):
    response = server_client.post("/api/v1/backups", json={"password": "1234567"}, headers=auth_headers)

    assert response.status_code == 422  # only the password is validated, and it is too short

# endregion Routes per mode


# region Guards per mode

def test_desktop_rejects_a_request_that_is_not_from_the_app_window(client: TestClient):
    response = client.get("/api/v1/vault/status")

    assert response.status_code == 401
    assert response.json()["message_code"] == Keys.vault.invalid_launch_token


def test_desktop_ignores_the_servers_csrf_header(client: TestClient):
    response = client.get("/api/v1/vault/status", headers={CSRF_HEADER: CSRF_VALUE})

    assert response.status_code == 401


def test_server_rejects_a_request_without_a_session(server_client: TestClient):
    response = server_client.get("/api/v1/vault/status")

    assert response.status_code == 401
    assert response.json()["message_code"] == Keys.session.required


def test_server_ignores_the_desktop_launch_token(server_client: TestClient, launch_headers: dict):
    response = server_client.get("/api/v1/vault/status", headers=launch_headers)

    assert response.status_code == 401
    assert response.json()["message_code"] == Keys.session.required


def test_server_serves_the_api_once_signed_in(server_client: TestClient, auth_headers: dict):
    assert server_client.get("/api/v1/vault/status").status_code == 200
    assert server_client.get("/api/v1/projects").status_code == 200


def test_server_marks_responses_with_security_headers(server_client: TestClient):
    response = server_client.get("/api/v1/capabilities")

    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"

# endregion Guards per mode
