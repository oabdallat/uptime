from fastapi.testclient import TestClient

from src.api.security import CSRF_HEADER, CSRF_VALUE, SESSION_COOKIE
from src.i18n.keys import Keys
from src.infrastructure.database import server_config
from src.infrastructure.services.server_setup import server_setup_service

_CSRF = {CSRF_HEADER: CSRF_VALUE}
_SQLITE = {"kind": "sqlite"}


def _code() -> str:
    return server_setup_service._state.code


def _body(**overrides) -> dict:
    body = {"setupCode": _code(), "database": _SQLITE, "username": "Admin@Example.com", "password": "correct horse"}
    return {**body, **overrides}


def test_a_new_server_reports_setup_required_and_refuses_login(server_client: TestClient):
    assert server_client.get("/api/v1/server-setup").json() == {"required": True}
    assert server_client.get("/api/v1/capabilities").json()["setupRequired"] is True

    response = server_client.post(
        "/api/v1/session", json={"username": "a", "password": "b"}, headers=_CSRF
    )
    assert response.status_code == 409
    assert response.json()["message_code"] == Keys.session.setup_required


def test_setup_with_the_right_code_creates_the_admin_and_signs_in(server_client: TestClient):
    response = server_client.post("/api/v1/server-setup", json=_body(), headers=_CSRF)

    assert response.status_code == 201, response.text
    assert SESSION_COOKIE in response.headers["set-cookie"]
    assert server_client.get("/api/v1/server-setup").json() == {"required": False}
    assert server_client.get("/api/v1/vault/status").status_code == 200
    assert server_config.load() == server_config.DatabaseSettings(kind="sqlite")

    server_client.delete("/api/v1/session", headers=_CSRF)
    login = server_client.post(
        "/api/v1/session", json={"username": "admin@example.com", "password": "correct horse"}, headers=_CSRF
    )
    assert login.status_code == 201  # usernames are case-insensitive


def test_setup_with_a_wrong_code_is_refused_and_changes_nothing(server_client: TestClient):
    response = server_client.post("/api/v1/server-setup", json=_body(setupCode="nope"), headers=_CSRF)

    assert response.status_code == 403
    assert response.json()["message_code"] == Keys.server_setup.invalid_code
    assert server_config.load() is None
    assert server_client.get("/api/v1/server-setup").json() == {"required": True}


def test_setup_cannot_be_repeated(server_client: TestClient):
    code = _code()
    server_client.post("/api/v1/server-setup", json=_body(), headers=_CSRF)

    again = server_client.post("/api/v1/server-setup", json=_body(setupCode=code), headers=_CSRF)

    assert again.status_code == 409
    assert again.json()["message_code"] == Keys.server_setup.not_required


def test_setup_needs_the_csrf_header(server_client: TestClient):
    assert server_client.post("/api/v1/server-setup", json=_body()).status_code == 403


def test_setup_validates_the_account(server_client: TestClient):
    assert server_client.post("/api/v1/server-setup", json=_body(password="short"), headers=_CSRF).status_code == 422
    assert server_client.post("/api/v1/server-setup", json=_body(username="a b"), headers=_CSRF).status_code == 422


def test_an_unreachable_postgres_is_reported_and_setup_fails_safely(server_client: TestClient):
    unreachable = {"kind": "postgresql", "host": "127.0.0.1", "port": 1, "database": "x", "username": "u", "password": "p"}

    tested = server_client.post(
        "/api/v1/server-setup/test-database", json={"setupCode": _code(), "database": unreachable}, headers=_CSRF
    )
    assert tested.status_code == 200 and tested.json()["ok"] is False and tested.json()["message"]

    failed = server_client.post("/api/v1/server-setup", json=_body(database=unreachable), headers=_CSRF)
    assert failed.status_code == 409
    assert failed.json()["message_code"] == Keys.server_setup.failed
    assert server_config.load() is None
    assert server_client.get("/api/v1/server-setup").json() == {"required": True}


def test_the_database_settings_are_stored_encrypted(server_client: TestClient):
    settings = server_config.DatabaseSettings(kind="postgresql", host="db", database="uptime", username="u", password="s3cret")
    server_config.save(settings)

    assert b"s3cret" not in server_config.CONFIG_FILE.read_bytes()
    assert server_config.load() == settings
    assert "s3cret" not in str(settings.async_url())
    assert settings.async_url().drivername == "postgresql+asyncpg"
    assert settings.sync_url().drivername == "postgresql+psycopg2"
