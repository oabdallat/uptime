from fastapi.testclient import TestClient

from tests.conftest import TEST_ADMIN_PASSWORD, TEST_ADMIN_USERNAME
from src.api.security import CSRF_HEADER, CSRF_VALUE, SESSION_COOKIE
from src.i18n.keys import Keys
from src.infrastructure.services.security.session_service import SessionService
from src.infrastructure.services.security.unlock_throttle import login_throttle

_CSRF = {CSRF_HEADER: CSRF_VALUE}


def _credentials() -> dict:
    return {"username": TEST_ADMIN_USERNAME, "password": TEST_ADMIN_PASSWORD}


def test_status_is_public_and_reports_unauthenticated(ready_server_client: TestClient):
    response = ready_server_client.get("/api/v1/session")

    assert response.status_code == 200
    assert response.json() == {"isAuthenticated": False}


def test_login_sets_an_http_only_strict_cookie_and_authenticates(ready_server_client: TestClient):
    response = ready_server_client.post("/api/v1/session", json=_credentials(), headers=_CSRF)

    assert response.status_code == 201
    cookie = response.headers["set-cookie"].lower()
    assert f"{SESSION_COOKIE}=" in cookie and "httponly" in cookie and "samesite=strict" in cookie
    assert ready_server_client.get("/api/v1/session").json() == {"isAuthenticated": True}
    assert ready_server_client.get("/api/v1/vault/status").status_code == 200


def test_wrong_password_returns_401_and_no_cookie(ready_server_client: TestClient):
    response = ready_server_client.post("/api/v1/session", json={"username": TEST_ADMIN_USERNAME, "password": "nope"}, headers=_CSRF)

    assert response.status_code == 401
    assert response.json()["message_code"] == Keys.session.invalid_credentials
    assert SESSION_COOKIE not in response.headers.get("set-cookie", "")


def test_login_without_the_csrf_header_is_rejected(ready_server_client: TestClient):
    response = ready_server_client.post("/api/v1/session", json=_credentials())

    assert response.status_code == 403


def test_repeated_failures_are_throttled(ready_server_client: TestClient):
    for _ in range(3):
        ready_server_client.post("/api/v1/session", json={"username": TEST_ADMIN_USERNAME, "password": "nope"}, headers=_CSRF)

    assert login_throttle.delay_seconds() > 0


def test_unsafe_requests_need_the_csrf_header(ready_server_client: TestClient, auth_headers: dict):
    response = ready_server_client.post("/api/v1/vault/lock")

    assert response.status_code == 403
    assert response.json()["message_code"] == Keys.session.bad_origin


def test_cross_origin_unsafe_requests_are_rejected(ready_server_client: TestClient, auth_headers: dict):
    response = ready_server_client.post(
        "/api/v1/vault/lock", headers={**auth_headers, "Origin": "https://evil.example"}
    )

    assert response.status_code == 403


def test_logout_revokes_the_session(ready_server_client: TestClient, auth_headers: dict):
    assert ready_server_client.delete("/api/v1/session", headers=auth_headers).status_code == 200

    assert ready_server_client.get("/api/v1/session").json()["isAuthenticated"] is False
    assert ready_server_client.get("/api/v1/vault/status").status_code == 401


def test_a_tampered_or_expired_token_is_rejected():
    service = SessionService()
    token = service.issue_token()

    assert service.is_valid(token)
    assert not service.is_valid(token[:-2] + "xx")
    assert not service.is_valid(None)
    assert not service.is_valid("1.abc.def")
