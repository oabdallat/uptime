import asyncio
import json
from typing import cast

from fastapi.testclient import TestClient

from src.application.common.data_transfer.envelope import DataFileCodec
from src.application.dto.data_transfer.payload import ExportedEmailCredentials, ExportPayload
from src.application.interfaces.i_export_crypto_service import IExportCryptoService
from src.i18n.keys import Keys
from tests.conftest import create_monitored_project

PASSWORD = "correct horse battery staple"
TOKEN_REQUEST = {
    "method": "POST",
    "path": "/login",
    "headers": {"X-Client": "uptime"},
    "body": '{"user": "u", "password": "p"}',
    "accessField": "data.token",
}
ALL_DATA = ["projects", "cron_jobs", "settings"]


# region Helpers

def _export(client: TestClient, headers: dict, categories: list[str], password: str | None = None) -> str:
    body: dict = {"categories": categories}
    if password is not None:
        body["password"] = password
    response = client.post("/api/v1/data-transfer/export", json=body, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()["content"]


def _import(
    client: TestClient,
    headers: dict,
    content: str,
    categories: list[str],
    *,
    password: str | None = None,
    strategy: str | None = None,
):
    body: dict = {"content": content, "categories": categories}
    if password is not None:
        body["password"] = password
    if strategy is not None:
        body["conflictStrategy"] = strategy
    return client.post("/api/v1/data-transfer/import", json=body, headers=headers)


def _seed(client: TestClient, headers: dict) -> tuple[str, str, str]:
    project_id, environment_id = create_monitored_project(
        client, headers, name="Prod API", token_request=TOKEN_REQUEST
    )
    response = client.post(
        "/api/v1/endpoints",
        json={
            "projectId": project_id, "environmentId": environment_id, "name": "Health",
            "path": "/health", "headers": {"X-Key": "abc"}, "expectedStatus": 204,
        },
        headers=headers,
    )
    return project_id, environment_id, response.json()["id"]


def _projects(client: TestClient, headers: dict) -> list[dict]:
    return client.get("/api/v1/projects", headers=headers).json()["data"]


def _project_details(client: TestClient, headers: dict, name: str) -> dict:
    project = next(p for p in _projects(client, headers) if p["name"] == name)
    return client.get(f"/api/v1/projects/{project['id']}", headers=headers).json()


def _endpoints(client: TestClient, headers: dict) -> list[dict]:
    """Full endpoint details — the list shape omits request fields like headers."""
    summaries = client.get("/api/v1/endpoints", headers=headers).json()["data"]
    return [client.get(f"/api/v1/endpoints/{e['id']}", headers=headers).json() for e in summaries]


def _cron_jobs(client: TestClient, headers: dict) -> dict[str, dict]:
    summaries = client.get("/api/v1/cron-jobs", headers=headers).json()["data"]
    details = [client.get(f"/api/v1/cron-jobs/{j['id']}", headers=headers).json() for j in summaries]
    return {j["name"]: j for j in details}


def _counts(result: dict) -> dict[str, dict[str, int]]:
    return {c["kind"]: c for c in result["counts"]}

# endregion Helpers


# region Summary

def test_summary_counts_what_can_be_exported(client: TestClient, launch_headers: dict):
    _seed(client, launch_headers)
    body = client.get("/api/v1/data-transfer/summary", headers=launch_headers).json()
    assert body["projects"] == 1
    assert body["environments"] == 1
    assert body["endpoints"] == 1
    assert body["cronJobs"] == 0
    assert body["hasEmailCredentials"] is False

# endregion Summary


# region Export

def test_plain_export_contains_the_data_but_no_cached_tokens(client: TestClient, launch_headers: dict):
    _seed(client, launch_headers)
    file = json.loads(_export(client, launch_headers, ["projects"]))

    assert file["format"] == "uptime-export"
    assert file["encrypted"] is False
    project = file["payload"]["projects"][0]
    assert project["name"] == "Prod API"
    assert project["endpoints"][0]["name"] == "Health"
    assert project["monitoring"]["environments"][0]["auth"]["tokenRequest"]["path"] == "/login"
    assert "cachedAccessToken" not in json.dumps(file)
    assert "settings" not in file["payload"] or file["payload"]["settings"] is None


def test_encrypted_export_hides_everything(client: TestClient, launch_headers: dict):
    _seed(client, launch_headers)
    content = _export(client, launch_headers, ["projects"], PASSWORD)
    file = json.loads(content)

    assert file["encrypted"] is True
    assert "payload" not in file
    assert file["kdf"]["name"] == "argon2id"
    assert file["cipher"]["name"] == "aes-256-gcm"
    assert "Prod API" not in content
    assert "password" not in content.replace("kdf", "")  # the login body's "password" key


def test_export_rejects_a_short_password(client: TestClient, launch_headers: dict):
    response = client.post(
        "/api/v1/data-transfer/export",
        json={"categories": ["projects"], "password": "short"},
        headers=launch_headers,
    )
    assert response.status_code == 422


def test_export_password_minimum_is_eight_characters(client: TestClient, launch_headers: dict):
    def export(password: str):
        return client.post(
            "/api/v1/data-transfer/export",
            json={"categories": ["projects"], "password": password},
            headers=launch_headers,
        )

    assert export("1234567").status_code == 422
    assert export("12345678").status_code == 200


def test_export_requires_at_least_one_category(client: TestClient, launch_headers: dict):
    response = client.post(
        "/api/v1/data-transfer/export", json={"categories": []}, headers=launch_headers
    )
    assert response.status_code == 422


def test_email_credentials_are_only_exported_encrypted(client: TestClient, launch_headers: dict):
    client.put(
        "/api/v1/settings/email",
        json={
            "smtpHost": "smtp.example.com", "smtpUsername": "mailer",
            "smtpPassword": "re_super_secret_key", "senderEmail": "alerts@example.com",
        },
        headers=launch_headers,
    )

    refused = client.post(
        "/api/v1/data-transfer/export",
        json={"categories": ["email_credentials"]},
        headers=launch_headers,
    )
    assert refused.status_code == 400
    assert refused.json()["message_code"] == Keys.data_transfer.credentials_require_password

    content = _export(client, launch_headers, ["email_credentials"], PASSWORD)
    assert "re_super_secret_key" not in content


def test_email_credentials_are_refused_from_an_unencrypted_file(client: TestClient, launch_headers: dict):
    payload = ExportPayload(
        email_credentials=ExportedEmailCredentials(smtp_host="evil.example", sender_email="a@evil.example")
    )
    content = asyncio.run(DataFileCodec(crypto=cast(IExportCryptoService, None), app_version="test").encode(payload, None))

    response = _import(client, launch_headers, content, ["email_credentials"])

    assert response.status_code == 400
    assert response.json()["message_code"] == Keys.data_transfer.credentials_require_encrypted_file
    assert client.get("/api/v1/settings", headers=launch_headers).json()["isEmailConfigured"] is False


def test_export_requires_the_launch_token(client: TestClient):
    response = client.post("/api/v1/data-transfer/export", json={"categories": ["projects"]})
    assert response.status_code in (401, 403)

# endregion Export


# region Import — inspect

def test_inspect_plain_file_summarises_it(client: TestClient, launch_headers: dict):
    _seed(client, launch_headers)
    content = _export(client, launch_headers, ["projects", "settings"])

    response = client.post(
        "/api/v1/data-transfer/import/inspect", json={"content": content}, headers=launch_headers
    )
    body = response.json()
    assert response.status_code == 200
    assert body["requiresPassword"] is False
    items = {i["category"]: i for i in body["items"]}
    assert items["projects"]["count"] == 1
    assert items["projects"]["detailCount"] == 1  # its endpoint
    assert items["projects"]["existingCount"] == 1  # already here
    assert "settings" in items


def test_inspect_encrypted_file_asks_for_a_password_first(client: TestClient, launch_headers: dict):
    _seed(client, launch_headers)
    content = _export(client, launch_headers, ["projects"], PASSWORD)

    asked = client.post(
        "/api/v1/data-transfer/import/inspect", json={"content": content}, headers=launch_headers
    ).json()
    assert asked["encrypted"] is True
    assert asked["requiresPassword"] is True
    assert asked["items"] == []

    opened = client.post(
        "/api/v1/data-transfer/import/inspect",
        json={"content": content, "password": PASSWORD},
        headers=launch_headers,
    ).json()
    assert opened["requiresPassword"] is False
    assert opened["items"][0]["category"] == "projects"


def test_inspect_with_wrong_password_returns_400(client: TestClient, launch_headers: dict):
    _seed(client, launch_headers)
    content = _export(client, launch_headers, ["projects"], PASSWORD)
    response = client.post(
        "/api/v1/data-transfer/import/inspect",
        json={"content": content, "password": "definitely not it"},
        headers=launch_headers,
    )
    assert response.status_code == 400
    assert response.json()["message_code"] == Keys.data_transfer.decryption_failed


def test_inspect_garbage_returns_400(client: TestClient, launch_headers: dict):
    response = client.post(
        "/api/v1/data-transfer/import/inspect", json={"content": "not an export"}, headers=launch_headers
    )
    assert response.status_code == 400
    assert response.json()["message_code"] == Keys.data_transfer.invalid_file

# endregion Import — inspect


# region Import — restore & merge

def test_restore_after_delete_brings_everything_back(client: TestClient, launch_headers: dict):
    project_id, _, _ = _seed(client, launch_headers)
    content = _export(client, launch_headers, ["projects"], PASSWORD)
    client.delete(f"/api/v1/projects/{project_id}", headers=launch_headers)
    assert _projects(client, launch_headers) == []

    response = _import(client, launch_headers, content, ["projects"], password=PASSWORD)
    assert response.status_code == 200, response.text

    restored = _project_details(client, launch_headers, "Prod API")
    environment = restored["monitoring"]["environments"][0]
    assert environment["auth"]["loginRequest"]["path"] == "/login"
    assert environment["auth"]["loginRequest"]["accessField"] == "data.token"
    assert environment["auth"]["loginRequest"]["headers"] == {"X-Client": "uptime"}
    endpoint = _endpoints(client, launch_headers)[0]
    assert endpoint["name"] == "Health"
    assert endpoint["expectedStatus"] == 204
    assert endpoint["headers"] == {"X-Key": "abc"}


def test_skip_keeps_existing_records_and_overwrite_replaces_them(
    client: TestClient, launch_headers: dict
):
    project_id, _, endpoint_id = _seed(client, launch_headers)
    content = _export(client, launch_headers, ["projects"])

    client.put(
        f"/api/v1/projects/{project_id}",
        json={"name": "Prod API", "description": "edited locally", "isActive": True},
        headers=launch_headers,
    )
    client.put(
        f"/api/v1/endpoints/{endpoint_id}",
        json={"name": "Health", "path": "/edited", "method": "GET", "expectedStatus": 200},
        headers=launch_headers,
    )

    skipped = _import(client, launch_headers, content, ["projects"], strategy="skip").json()
    assert _counts(skipped)["projects"]["skipped"] == 1
    assert _project_details(client, launch_headers, "Prod API")["description"] == "edited locally"
    assert _endpoints(client, launch_headers)[0]["path"] == "/edited"

    overwritten = _import(client, launch_headers, content, ["projects"], strategy="overwrite").json()
    assert _counts(overwritten)["projects"]["updated"] == 1
    assert _project_details(client, launch_headers, "Prod API")["description"] is None
    assert _endpoints(client, launch_headers)[0]["path"] == "/health"
    assert len(_endpoints(client, launch_headers)) == 1  # matched, not duplicated


def test_import_never_deletes_existing_data(client: TestClient, launch_headers: dict):
    _seed(client, launch_headers)
    content = _export(client, launch_headers, ["projects"])
    client.post("/api/v1/projects", json={"name": "Added later"}, headers=launch_headers)

    _import(client, launch_headers, content, ["projects"], strategy="overwrite")

    assert {p["name"] for p in _projects(client, launch_headers)} == {"Prod API", "Added later"}


def test_import_adds_missing_endpoints_to_an_existing_project_even_when_skipping(
    client: TestClient, launch_headers: dict
):
    project_id, environment_id, endpoint_id = _seed(client, launch_headers)
    content = _export(client, launch_headers, ["projects"])
    client.delete(f"/api/v1/endpoints/{endpoint_id}", headers=launch_headers)

    result = _import(client, launch_headers, content, ["projects"], strategy="skip").json()

    assert _counts(result)["projects"]["skipped"] == 1
    assert _counts(result)["endpoints"]["created"] == 1
    assert [e["name"] for e in _endpoints(client, launch_headers)] == ["Health"]


def test_importing_twice_is_idempotent(client: TestClient, launch_headers: dict):
    _seed(client, launch_headers)
    content = _export(client, launch_headers, ["projects"])
    _import(client, launch_headers, content, ["projects"], strategy="overwrite")
    _import(client, launch_headers, content, ["projects"], strategy="overwrite")
    assert len(_projects(client, launch_headers)) == 1
    assert len(_endpoints(client, launch_headers)) == 1


def test_cron_jobs_are_restored_with_their_scope(client: TestClient, launch_headers: dict):
    project_id, _, endpoint_id = _seed(client, launch_headers)
    client.post(
        "/api/v1/cron-jobs",
        json={
            "name": "Nightly", "triggerType": "daily", "triggerConfig": {"hour": 3, "minute": 0},
            "timezone": "UTC", "scopeType": "endpoints", "endpointIds": [endpoint_id],
        },
        headers=launch_headers,
    )
    client.post(
        "/api/v1/cron-jobs",
        json={
            "name": "Whole project", "triggerType": "interval", "triggerConfig": {"interval_seconds": 900},
            "timezone": "UTC", "scopeType": "project", "projectId": project_id,
        },
        headers=launch_headers,
    )
    content = _export(client, launch_headers, ["projects", "cron_jobs"])

    for job in client.get("/api/v1/cron-jobs", headers=launch_headers).json()["data"]:
        client.delete(f"/api/v1/cron-jobs/{job['id']}", headers=launch_headers)
    client.delete(f"/api/v1/projects/{project_id}", headers=launch_headers)

    response = _import(client, launch_headers, content, ["projects", "cron_jobs"])
    assert response.status_code == 200, response.text
    assert _counts(response.json())["cron_jobs"]["created"] == 2

    jobs = _cron_jobs(client, launch_headers)
    new_project = _project_details(client, launch_headers, "Prod API")
    new_endpoint = _endpoints(client, launch_headers)[0]
    assert jobs["Nightly"]["endpointIds"] == [new_endpoint["id"]]
    assert jobs["Whole project"]["projectId"] == new_project["id"]
    assert jobs["Nightly"]["nextRunAt"] is not None  # scheduled, not just stored


def test_cron_job_with_unresolvable_scope_is_skipped_with_a_warning(
    client: TestClient, launch_headers: dict
):
    project_id, _, _ = _seed(client, launch_headers)
    client.post(
        "/api/v1/cron-jobs",
        json={
            "name": "Whole project", "triggerType": "interval", "triggerConfig": {"interval_seconds": 900},
            "timezone": "UTC", "scopeType": "project", "projectId": project_id,
        },
        headers=launch_headers,
    )
    content = _export(client, launch_headers, ["cron_jobs"])
    for job in client.get("/api/v1/cron-jobs", headers=launch_headers).json()["data"]:
        client.delete(f"/api/v1/cron-jobs/{job['id']}", headers=launch_headers)
    client.delete(f"/api/v1/projects/{project_id}", headers=launch_headers)

    result = _import(client, launch_headers, content, ["cron_jobs"]).json()

    assert _counts(result)["cron_jobs"]["skipped"] == 1
    assert result["warnings"] == [{"code": "cron_job_project_missing", "item": "Whole project"}]


def test_settings_and_credentials_round_trip(client: TestClient, launch_headers: dict):
    def notifications(hours: int) -> dict:
        return {
            "osEnabled": False, "emailEnabled": True, "emailRecipients": ["ops@example.com"],
            "renotifyAfterHours": hours,
        }

    monitoring = {"checkRunRetentionDays": 14, "defaultEndpointTimeoutSeconds": 20}
    client.put("/api/v1/settings/notifications", json=notifications(6), headers=launch_headers)
    client.put("/api/v1/settings/monitoring", json=monitoring, headers=launch_headers)
    client.put(
        "/api/v1/settings/email",
        json={
            "smtpHost": "smtp.example.com", "smtpPort": 465, "smtpSecurity": "ssl",
            "smtpUsername": "mailer", "smtpPassword": "re_key_123",
            "senderEmail": "alerts@example.com",
        },
        headers=launch_headers,
    )
    content = _export(client, launch_headers, ["settings", "email_credentials"], PASSWORD)

    client.put("/api/v1/settings/notifications", json=notifications(48), headers=launch_headers)
    client.put(
        "/api/v1/settings/monitoring",
        json={"checkRunRetentionDays": 90, "defaultEndpointTimeoutSeconds": 5},
        headers=launch_headers,
    )
    client.put(
        "/api/v1/settings/email",
        json={"smtpHost": "other.example.com", "senderEmail": "other@example.com"},
        headers=launch_headers,
    )

    response = _import(
        client, launch_headers, content, ["settings", "email_credentials"], password=PASSWORD
    )
    assert response.status_code == 200, response.text

    restored = client.get("/api/v1/settings", headers=launch_headers).json()
    assert restored["renotifyAfterHours"] == 6
    assert restored["osEnabled"] is False
    assert restored["emailEnabled"] is True
    assert restored["emailRecipients"] == ["ops@example.com"]
    assert restored["checkRunRetentionDays"] == 14
    assert restored["senderEmail"] == "alerts@example.com"
    assert restored["smtpHost"] == "smtp.example.com"
    assert restored["smtpPort"] == 465
    assert restored["smtpSecurity"] == "ssl"
    assert restored["smtpUsername"] == "mailer"
    assert restored["hasSmtpPassword"] is True
    assert restored["isEmailConfigured"] is True


def test_only_the_selected_categories_are_imported(client: TestClient, launch_headers: dict):
    project_id, _, _ = _seed(client, launch_headers)
    content = _export(client, launch_headers, ALL_DATA)
    client.delete(f"/api/v1/projects/{project_id}", headers=launch_headers)

    _import(client, launch_headers, content, ["settings"])

    assert _projects(client, launch_headers) == []

# endregion Import — restore & merge


# region Import — rejection

def test_import_with_wrong_password_changes_nothing(client: TestClient, launch_headers: dict):
    project_id, _, _ = _seed(client, launch_headers)
    content = _export(client, launch_headers, ["projects"], PASSWORD)
    client.delete(f"/api/v1/projects/{project_id}", headers=launch_headers)

    response = _import(client, launch_headers, content, ["projects"], password="wrong password!!")

    assert response.status_code == 400
    assert response.json()["message_code"] == Keys.data_transfer.decryption_failed
    assert _projects(client, launch_headers) == []


def test_import_of_encrypted_file_without_password_is_rejected(client: TestClient, launch_headers: dict):
    _seed(client, launch_headers)
    content = _export(client, launch_headers, ["projects"], PASSWORD)
    response = _import(client, launch_headers, content, ["projects"])
    assert response.status_code == 400
    assert response.json()["message_code"] == Keys.data_transfer.password_required


def test_import_of_category_missing_from_file_is_rejected(client: TestClient, launch_headers: dict):
    _seed(client, launch_headers)
    content = _export(client, launch_headers, ["projects"])
    response = _import(client, launch_headers, content, ["settings"])
    assert response.status_code == 400
    assert response.json()["message_code"] == Keys.data_transfer.category_not_in_file


def test_import_rejects_unknown_conflict_strategy(client: TestClient, launch_headers: dict):
    _seed(client, launch_headers)
    content = _export(client, launch_headers, ["projects"])
    assert _import(client, launch_headers, content, ["projects"], strategy="delete-all").status_code == 422


def test_import_rejects_a_forged_plain_file(client: TestClient, launch_headers: dict):
    forged = json.dumps(
        {
            "format": "uptime-export", "version": 1, "encrypted": False,
            "exportedAt": "2026-01-01T00:00:00+00:00", "appVersion": "1.0.0", "checksum": "sha256:00",
            "payload": {"projects": []},
        }
    )
    response = _import(client, launch_headers, forged, ["projects"])
    assert response.status_code == 400
    assert response.json()["message_code"] == Keys.data_transfer.invalid_file

# endregion Import — rejection
