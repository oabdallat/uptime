"""Server mode: a backup is downloaded to the browser and uploaded back to restore, never read from a path."""

from pathlib import Path
from typing import cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.api.dependencies import get_backup_service
from src.api.routers.backup_upload import _STAGING_DIR
from src.application.common.backup.backup_codec import FILE_EXTENSION
from src.i18n.keys import Keys
from tests.test_backup import _PASSWORD, _make_database, _service


@pytest.fixture
def backup_api(server_client: TestClient, tmp_path: Path) -> TestClient:
    db_path = tmp_path / "app.db"
    _make_database(db_path)
    service = _service(tmp_path, db_path)
    cast(FastAPI, server_client.app).dependency_overrides[get_backup_service] = lambda: service
    return server_client


def _download(client: TestClient, headers: dict, password: str | None = None):
    return client.post("/api/v1/backups", json={"password": password} if password else {}, headers=headers)


def _upload(
    client: TestClient,
    route: str,
    headers: dict,
    blob: bytes,
    password: str | None = None,
    filename: str = "backup.uptimebackup",
):
    return client.post(
        f"/api/v1/backups/{route}",
        files={"file": (filename, blob, "application/octet-stream")},
        data={"password": password} if password else {},
        headers=headers,
    )


def test_backup_api_round_trip(backup_api: TestClient, auth_headers: dict):
    created = _download(backup_api, auth_headers, _PASSWORD)
    assert created.status_code == 200, created.text
    assert "attachment" in created.headers["content-disposition"]
    assert created.headers["content-disposition"].endswith(f'{FILE_EXTENSION}"')

    inspected = _upload(backup_api, "inspect", auth_headers, created.content, _PASSWORD)
    assert inspected.status_code == 200, inspected.text
    assert inspected.json()["counts"]["projects"] == 1

    restored = _upload(backup_api, "restore", auth_headers, created.content, _PASSWORD)
    assert restored.status_code == 200, restored.text
    assert restored.json()["requiresUnlock"] is False
    assert restored.json()["safetyBackupPath"]


def test_backup_api_without_a_password_is_unencrypted_and_needs_none_to_restore(
    backup_api: TestClient, auth_headers: dict
):
    created = _download(backup_api, auth_headers)
    assert created.status_code == 200, created.text

    inspected = _upload(backup_api, "inspect", auth_headers, created.content)
    restored = _upload(backup_api, "restore", auth_headers, created.content)

    assert inspected.json()["encrypted"] is False
    assert inspected.json()["requiresPassword"] is False
    assert restored.status_code == 200


def test_backup_api_asks_for_the_password_of_an_encrypted_backup(backup_api: TestClient, auth_headers: dict):
    blob = _download(backup_api, auth_headers, _PASSWORD).content

    inspected = _upload(backup_api, "inspect", auth_headers, blob)
    restored = _upload(backup_api, "restore", auth_headers, blob)

    assert inspected.status_code == 200
    assert inspected.json()["requiresPassword"] is True
    assert inspected.json()["encrypted"] is True
    assert restored.status_code == 400
    assert restored.json()["message_code"] == Keys.backup.password_required


def test_backup_api_wrong_password_returns_400(backup_api: TestClient, auth_headers: dict):
    blob = _download(backup_api, auth_headers, _PASSWORD).content

    response = _upload(backup_api, "restore", auth_headers, blob, "wrong wrong wrong")

    assert response.status_code == 400
    assert response.json()["message_code"] == Keys.backup.decryption_failed


def test_backup_api_validates_input(server_client: TestClient, auth_headers: dict):
    short = _download(server_client, auth_headers, "1234567")
    wrong_type = _upload(server_client, "inspect", auth_headers, b"hello", filename="notes.txt")

    assert short.status_code == 422
    assert wrong_type.status_code == 400
    assert wrong_type.json()["message_code"] == Keys.backup.invalid_path


def test_backup_api_leaves_no_staged_files_behind(backup_api: TestClient, auth_headers: dict):
    blob = _download(backup_api, auth_headers).content
    _upload(backup_api, "inspect", auth_headers, blob)
    _upload(backup_api, "restore", auth_headers, blob)

    assert not any(_STAGING_DIR.iterdir())


def test_backup_api_requires_unlocked_vault(server_client: TestClient, auth_headers: dict):
    server_client.post("/api/v1/vault/password", json={"newPassword": "hunter22"}, headers=auth_headers)
    server_client.post("/api/v1/vault/lock", headers=auth_headers)

    response = _download(server_client, auth_headers, _PASSWORD)

    assert response.status_code == 423
