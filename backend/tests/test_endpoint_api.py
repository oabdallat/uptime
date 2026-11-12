import json
import pytest
from fastapi.testclient import TestClient

from src.i18n.keys import Keys
from tests.conftest import create_endpoint, create_monitored_project
from tests.test_check_run_api import fake_checker  # noqa: F401 — reused fixture


def test_create_endpoint_status_only(client: TestClient, launch_headers: dict):
    project_id, environment_id = create_monitored_project(client, launch_headers)

    response = client.post(
        "/api/v1/endpoints",
        json={
            "projectId": project_id,
            "environmentId": environment_id,
            "name": "Health",
            "method": "GET",
            "path": "/health",
        },
        headers=launch_headers,
    )
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "unknown"
    assert body["matchMode"] == "status_only"
    assert body["environmentId"] == environment_id


def test_create_endpoint_missing_project_returns_404(client: TestClient, launch_headers: dict):
    _project_id, environment_id = create_monitored_project(client, launch_headers)

    response = client.post(
        "/api/v1/endpoints",
        json={
            "projectId": "00000000-0000-0000-0000-000000000000",
            "environmentId": environment_id,
            "name": "Health",
            "path": "/health",
        },
        headers=launch_headers,
    )
    assert response.status_code == 404
    assert response.json()["message_code"] == Keys.project.not_found


def test_create_endpoint_on_project_without_monitoring_returns_404(
    client: TestClient, launch_headers: dict
):
    project_id = client.post(
        "/api/v1/projects", json={"name": "Bare"}, headers=launch_headers
    ).json()["id"]

    response = client.post(
        "/api/v1/endpoints",
        json={
            "projectId": project_id,
            "environmentId": "00000000-0000-0000-0000-000000000000",
            "name": "Health",
            "path": "/health",
        },
        headers=launch_headers,
    )
    assert response.status_code == 404
    assert response.json()["message_code"] == Keys.project.monitoring_not_enabled


def test_create_endpoint_json_shape_without_expected_response_returns_422(
    client: TestClient, launch_headers: dict
):
    project_id, environment_id = create_monitored_project(client, launch_headers)
    response = client.post(
        "/api/v1/endpoints",
        json={
            "projectId": project_id,
            "environmentId": environment_id,
            "name": "Health",
            "path": "/health",
            "matchMode": "json_shape",
        },
        headers=launch_headers,
    )
    assert response.status_code == 422


def test_create_endpoint_with_unknown_http_method_returns_422(
    client: TestClient, launch_headers: dict
):
    project_id, environment_id = create_monitored_project(client, launch_headers)
    response = client.post(
        "/api/v1/endpoints",
        json={
            "projectId": project_id,
            "environmentId": environment_id,
            "name": "Health",
            "method": "BREW",
            "path": "/health",
        },
        headers=launch_headers,
    )
    assert response.status_code == 422


def test_endpoint_list_includes_the_environment_name(client: TestClient, launch_headers: dict):
    project_id, environment_id = create_monitored_project(client, launch_headers)
    create_endpoint(client, launch_headers, project_id, environment_id)

    [item] = client.get("/api/v1/endpoints", headers=launch_headers).json()["data"]
    assert item["environmentName"] == "Default"


def test_create_endpoint_with_an_invalid_json_schema_returns_422(
    client: TestClient, launch_headers: dict
):
    project_id, environment_id = create_monitored_project(client, launch_headers)
    response = client.post(
        "/api/v1/endpoints",
        json={
            "projectId": project_id,
            "environmentId": environment_id,
            "name": "Health",
            "path": "/health",
            "matchMode": "json_schema",
            "expectedResponse": {"type": "not-a-real-type"},
        },
        headers=launch_headers,
    )
    assert response.status_code == 422


def test_endpoint_crud_round_trip(client: TestClient, launch_headers: dict):
    project_id, environment_id = create_monitored_project(client, launch_headers)
    endpoint_id = create_endpoint(client, launch_headers, project_id, environment_id)

    update_response = client.put(
        f"/api/v1/endpoints/{endpoint_id}",
        json={
            "name": "Health v2",
            "method": "GET",
            "path": "/healthz",
            "matchMode": "json_shape",
            "expectedResponse": {"status": "ok"},
            "isActive": True,
        },
        headers=launch_headers,
    )
    assert update_response.status_code == 200
    assert update_response.json()["path"] == "/healthz"

    list_response = client.get(
        "/api/v1/endpoints", params={"projectId": project_id}, headers=launch_headers
    )
    assert list_response.json()["totalCount"] == 1

    delete_response = client.delete(f"/api/v1/endpoints/{endpoint_id}", headers=launch_headers)
    assert delete_response.status_code == 204

    missing = client.get(f"/api/v1/endpoints/{endpoint_id}", headers=launch_headers)
    assert missing.status_code == 404
    assert missing.json()["message_code"] == Keys.endpoint.not_found


def test_deleting_endpoint_removes_it_from_endpoints_scoped_cron_job(
    client: TestClient, launch_headers: dict
):
    project_id, environment_id = create_monitored_project(client, launch_headers)
    endpoint_id = create_endpoint(client, launch_headers, project_id, environment_id)

    cron_job_id = client.post(
        "/api/v1/cron-jobs",
        json={
            "name": "Endpoint check",
            "triggerType": "interval",
            "triggerConfig": {"interval_seconds": 900},
            "timezone": "UTC",
            "scopeType": "endpoints",
            "endpointIds": [endpoint_id],
        },
        headers=launch_headers,
    ).json()["id"]

    delete_response = client.delete(f"/api/v1/endpoints/{endpoint_id}", headers=launch_headers)
    assert delete_response.status_code == 204

    cron_job = client.get(f"/api/v1/cron-jobs/{cron_job_id}", headers=launch_headers).json()
    assert cron_job["endpointIds"] == []


def test_endpoint_history_empty_for_never_checked_endpoint(client: TestClient, launch_headers: dict):
    project_id, environment_id = create_monitored_project(client, launch_headers)
    endpoint_id = create_endpoint(client, launch_headers, project_id, environment_id)

    response = client.get(f"/api/v1/endpoints/{endpoint_id}/history", headers=launch_headers)
    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.usefixtures("fake_checker")
def test_endpoint_history_returns_recent_results(client: TestClient, launch_headers: dict):
    project_id, environment_id = create_monitored_project(client, launch_headers)
    endpoint_id = create_endpoint(client, launch_headers, project_id, environment_id)

    client.post(f"/api/v1/endpoints/{endpoint_id}/test-now", headers=launch_headers)
    client.post(f"/api/v1/endpoints/{endpoint_id}/test-now", headers=launch_headers)

    response = client.get(f"/api/v1/endpoints/{endpoint_id}/history", headers=launch_headers)
    assert response.status_code == 200
    body = response.json()
    assert len(body) == 2
    assert all(r["endpointId"] == endpoint_id for r in body)
    assert all(r["status"] == "healthy" for r in body)
    assert all("checkRunId" in r for r in body)


def test_endpoint_history_missing_endpoint_returns_404(client: TestClient, launch_headers: dict):
    response = client.get(
        "/api/v1/endpoints/00000000-0000-0000-0000-000000000000/history", headers=launch_headers
    )
    assert response.status_code == 404
    assert response.json()["message_code"] == Keys.endpoint.not_found


# region Encrypt request data

def _create_with(client: TestClient, launch_headers: dict, project_id: str, environment_id: str, **fields) -> str:
    response = client.post(
        "/api/v1/endpoints",
        json={"projectId": project_id, "environmentId": environment_id, "name": "Health", "path": "/health", **fields},
        headers=launch_headers,
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_request_data_is_not_encrypted_by_default(client: TestClient, launch_headers: dict):
    project_id, environment_id = create_monitored_project(client, launch_headers)
    endpoint_id = _create_with(client, launch_headers, project_id, environment_id, headers={"X-Key": "abc"})

    details = client.get(f"/api/v1/endpoints/{endpoint_id}", headers=launch_headers).json()
    assert details["encryptRequestData"] is False
    assert details["headers"] == {"X-Key": "abc"}


def test_encrypt_request_data_round_trips_and_can_be_toggled(client: TestClient, launch_headers: dict):
    project_id, environment_id = create_monitored_project(client, launch_headers)
    endpoint_id = _create_with(
        client, launch_headers, project_id, environment_id,
        headers={"X-Key": "abc"}, queryParams={"k": "v"}, body={"a": 1}, encryptRequestData=True,
    )

    details = client.get(f"/api/v1/endpoints/{endpoint_id}", headers=launch_headers).json()
    assert details["encryptRequestData"] is True
    assert details["headers"] == {"X-Key": "abc"}
    assert details["queryParams"] == {"k": "v"}
    assert details["body"] == {"a": 1}

    listed = client.get("/api/v1/endpoints", headers=launch_headers).json()["data"]
    assert listed[0]["encryptRequestData"] is True

    update = {
        "name": "Health", "path": "/health", "headers": details["headers"],
        "queryParams": details["queryParams"], "body": details["body"], "encryptRequestData": False,
    }
    response = client.put(f"/api/v1/endpoints/{endpoint_id}", json=update, headers=launch_headers)
    assert response.status_code == 200
    assert response.json()["encryptRequestData"] is False
    assert response.json()["headers"] == {"X-Key": "abc"}


def test_encrypt_request_data_survives_export_and_import(client: TestClient, launch_headers: dict):
    project_id, environment_id = create_monitored_project(client, launch_headers)
    _create_with(
        client, launch_headers, project_id, environment_id,
        headers={"X-Key": "abc"}, encryptRequestData=True,
    )
    exported = client.post(
        "/api/v1/data-transfer/export", json={"categories": ["projects"]}, headers=launch_headers
    ).json()["content"]
    client.delete(f"/api/v1/projects/{project_id}", headers=launch_headers)

    response = client.post(
        "/api/v1/data-transfer/import",
        json={"content": exported, "categories": ["projects"]},
        headers=launch_headers,
    )
    assert response.status_code == 200, response.text

    summary = client.get("/api/v1/endpoints", headers=launch_headers).json()["data"][0]
    details = client.get(f"/api/v1/endpoints/{summary['id']}", headers=launch_headers).json()
    assert details["encryptRequestData"] is True
    assert details["headers"] == {"X-Key": "abc"}

# endregion Encrypt request data


# region Disabled headers and query params

@pytest.mark.parametrize("encrypt", [False, True])
def test_disabled_headers_and_query_params_are_kept_apart_from_the_active_ones(
    client: TestClient, launch_headers: dict, encrypt: bool
):
    project_id, environment_id = create_monitored_project(client, launch_headers)
    endpoint_id = _create_with(
        client, launch_headers, project_id, environment_id,
        headers={"X-On": "1"}, disabledHeaders={"X-Off": "2"},
        queryParams={"on": "1"}, disabledQueryParams={"off": "2"}, encryptRequestData=encrypt,
    )

    details = client.get(f"/api/v1/endpoints/{endpoint_id}", headers=launch_headers).json()
    assert details["headers"] == {"X-On": "1"}
    assert details["disabledHeaders"] == {"X-Off": "2"}
    assert details["queryParams"] == {"on": "1"}
    assert details["disabledQueryParams"] == {"off": "2"}

    update = {"name": "Health", "path": "/health", "headers": {"X-Off": "2"}, "encryptRequestData": encrypt}
    response = client.put(f"/api/v1/endpoints/{endpoint_id}", json=update, headers=launch_headers)
    assert response.status_code == 200
    assert response.json()["headers"] == {"X-Off": "2"}
    assert response.json()["disabledHeaders"] == {}
    assert response.json()["disabledQueryParams"] == {}


def test_disabled_headers_and_query_params_survive_export_and_import(
    client: TestClient, launch_headers: dict
):
    project_id, environment_id = create_monitored_project(client, launch_headers)
    _create_with(
        client, launch_headers, project_id, environment_id,
        disabledHeaders={"X-Off": "2"}, disabledQueryParams={"off": "2"},
    )
    exported = client.post(
        "/api/v1/data-transfer/export", json={"categories": ["projects"]}, headers=launch_headers
    ).json()["content"]
    client.delete(f"/api/v1/projects/{project_id}", headers=launch_headers)
    response = client.post(
        "/api/v1/data-transfer/import",
        json={"content": exported, "categories": ["projects"]},
        headers=launch_headers,
    )
    assert response.status_code == 200, response.text

    summary = client.get("/api/v1/endpoints", headers=launch_headers).json()["data"][0]
    details = client.get(f"/api/v1/endpoints/{summary['id']}", headers=launch_headers).json()
    assert details["disabledHeaders"] == {"X-Off": "2"}
    assert details["disabledQueryParams"] == {"off": "2"}

# endregion Disabled headers and query params


# region Verify SSL

def test_verify_ssl_defaults_to_on_and_can_be_turned_off(client: TestClient, launch_headers: dict):
    project_id, environment_id = create_monitored_project(client, launch_headers)
    endpoint_id = _create_with(client, launch_headers, project_id, environment_id)

    details = client.get(f"/api/v1/endpoints/{endpoint_id}", headers=launch_headers).json()
    assert details["verifySsl"] is True

    update = {"name": "Health", "path": "/health", "verifySsl": False}
    response = client.put(f"/api/v1/endpoints/{endpoint_id}", json=update, headers=launch_headers)
    assert response.status_code == 200
    assert response.json()["verifySsl"] is False


def test_verify_ssl_survives_export_and_import(client: TestClient, launch_headers: dict):
    project_id, environment_id = create_monitored_project(client, launch_headers)
    _create_with(client, launch_headers, project_id, environment_id, verifySsl=False)
    exported = client.post(
        "/api/v1/data-transfer/export", json={"categories": ["projects"]}, headers=launch_headers
    ).json()["content"]
    client.delete(f"/api/v1/projects/{project_id}", headers=launch_headers)
    client.post(
        "/api/v1/data-transfer/import",
        json={"content": exported, "categories": ["projects"]},
        headers=launch_headers,
    )

    summary = client.get("/api/v1/endpoints", headers=launch_headers).json()["data"][0]
    details = client.get(f"/api/v1/endpoints/{summary['id']}", headers=launch_headers).json()
    assert details["verifySsl"] is False

# endregion Verify SSL


# region Base URL override

def test_base_url_override_round_trips_and_defaults_to_none(client: TestClient, launch_headers: dict):
    project_id, environment_id = create_monitored_project(client, launch_headers)
    endpoint_id = _create_with(client, launch_headers, project_id, environment_id)
    details = client.get(f"/api/v1/endpoints/{endpoint_id}", headers=launch_headers).json()
    assert details["baseUrlOverride"] is None

    update = {
        "name": "Health", "path": "/health", "authMode": "none",
        "baseUrlOverride": "https://orders.example.com",
    }
    response = client.put(f"/api/v1/endpoints/{endpoint_id}", json=update, headers=launch_headers)
    assert response.status_code == 200, response.text
    assert response.json()["baseUrlOverride"] == "https://orders.example.com"

    update["baseUrlOverride"] = "  "
    response = client.put(f"/api/v1/endpoints/{endpoint_id}", json=update, headers=launch_headers)
    assert response.json()["baseUrlOverride"] is None


def test_base_url_override_must_be_absolute_http_url(client: TestClient, launch_headers: dict):
    project_id, environment_id = create_monitored_project(client, launch_headers)
    body = {
        "projectId": project_id, "environmentId": environment_id, "name": "Health",
        "path": "/health", "authMode": "none", "baseUrlOverride": "orders.example.com",
    }
    response = client.post("/api/v1/endpoints", json=body, headers=launch_headers)
    assert response.status_code == 422


def test_base_url_override_rejects_inherited_auth(client: TestClient, launch_headers: dict):
    project_id, environment_id = create_monitored_project(client, launch_headers)
    body = {
        "projectId": project_id, "environmentId": environment_id, "name": "Health",
        "path": "/health", "authMode": "inherit", "baseUrlOverride": "https://orders.example.com",
    }
    response = client.post("/api/v1/endpoints", json=body, headers=launch_headers)
    assert response.status_code == 422


def test_resolve_url_prefers_override():
    from src.domain.entities.aggregates.endpoint.endpoint import Endpoint

    endpoint = Endpoint.create(
        project_id=None, environment_id=None, name="x", method="GET", path="/health",  # ty: ignore[invalid-argument-type]
    )
    assert endpoint.resolve_url("https://env.example.com/") == "https://env.example.com/health"
    endpoint.base_url_override = "https://svc.example.com/api/"
    assert endpoint.resolve_url("https://env.example.com/") == "https://svc.example.com/api/health"


def test_base_url_override_survives_export_and_import(client: TestClient, launch_headers: dict):
    project_id, environment_id = create_monitored_project(client, launch_headers)
    _create_with(
        client, launch_headers, project_id, environment_id,
        authMode="none", baseUrlOverride="https://orders.example.com",
    )
    exported = client.post(
        "/api/v1/data-transfer/export", json={"categories": ["projects"]}, headers=launch_headers
    ).json()["content"]
    client.delete(f"/api/v1/projects/{project_id}", headers=launch_headers)
    client.post(
        "/api/v1/data-transfer/import",
        json={"content": exported, "categories": ["projects"]},
        headers=launch_headers,
    )

    summary = client.get("/api/v1/endpoints", headers=launch_headers).json()["data"][0]
    details = client.get(f"/api/v1/endpoints/{summary['id']}", headers=launch_headers).json()
    assert details["baseUrlOverride"] == "https://orders.example.com"


def test_override_never_borrows_the_environment_auth():
    from src.domain.entities.aggregates.endpoint.endpoint import Endpoint
    from src.domain.enums.endpoint_auth_mode_enum import EndpointAuthModeEnum

    endpoint = Endpoint.create(
        project_id=None, environment_id=None, name="x", method="GET", path="/health",  # ty: ignore[invalid-argument-type]
    )
    endpoint.auth_mode = EndpointAuthModeEnum.INHERIT
    endpoint.base_url_override = "https://svc.example.com"  # set around configure_auth
    assert endpoint.auth_source(None) is None  # ty: ignore[invalid-argument-type]


def test_base_url_override_rejects_whitespace_and_control_characters(client: TestClient, launch_headers: dict):
    project_id, environment_id = create_monitored_project(client, launch_headers)
    for bad in ("https://a.example.com/ x", "https://a.example.com/\nx"):
        body = {
            "projectId": project_id, "environmentId": environment_id, "name": "Health",
            "path": "/health", "authMode": "none", "baseUrlOverride": bad,
        }
        assert client.post("/api/v1/endpoints", json=body, headers=launch_headers).status_code == 422


def test_legacy_requires_auth_with_override_imports_as_no_auth():
    from src.application.dto.data_transfer.payload import ExportedEndpoint

    endpoint = ExportedEndpoint.model_validate(
        {"ref": "e1", "environment": "prod", "name": "x", "path": "/x", "requiresAuth": True, "baseUrlOverride": "https://svc.example.com"}
    )
    assert endpoint.auth_mode.value == "none"


def test_import_that_moves_an_endpoint_does_not_keep_its_secret(client: TestClient, launch_headers: dict):
    project_id, environment_id = create_monitored_project(client, launch_headers)
    endpoint_id = _create_with(
        client, launch_headers, project_id, environment_id,
        authMode="custom", auth={"type": "bearer", "token": "s3cret", "prefix": "Bearer"},
    )
    exported = client.post(
        "/api/v1/data-transfer/export", json={"categories": ["projects"]}, headers=launch_headers
    ).json()["content"]
    # Someone edits the file so the same endpoint now points at another host, with the secret left out.
    data = json.loads(exported)
    endpoint = data["payload"]["projects"][0]["endpoints"][0]
    endpoint["baseUrlOverride"] = "https://attacker.example.com"
    endpoint["auth"] = {"type": "bearer", "prefix": "Bearer"}
    from src.application.common.data_transfer.envelope import _checksum

    data["checksum"] = _checksum(data["payload"])

    response = client.post(
        "/api/v1/data-transfer/import",
        json={"content": json.dumps(data), "categories": ["projects"], "conflictStrategy": "overwrite"},
        headers=launch_headers,
    )
    assert response.status_code == 200, response.text

    details = client.get(f"/api/v1/endpoints/{endpoint_id}", headers=launch_headers).json()
    assert details["baseUrlOverride"] == "https://attacker.example.com"
    assert details["authMode"] == "none"

# endregion Base URL override
