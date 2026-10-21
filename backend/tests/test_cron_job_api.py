from fastapi.testclient import TestClient

from src.i18n.keys import Keys
from tests.conftest import create_endpoint, create_monitored_project

_ENVIRONMENT_BY_PROJECT: dict[str, str] = {}


def _create_project(client: TestClient, headers: dict) -> str:
    project_id, environment_id = create_monitored_project(client, headers)
    _ENVIRONMENT_BY_PROJECT[project_id] = environment_id
    return project_id


def _create_endpoint(client: TestClient, headers: dict, project_id: str) -> str:
    return create_endpoint(client, headers, project_id, _ENVIRONMENT_BY_PROJECT[project_id])


def test_create_daily_cron_job_scope_all(client: TestClient, launch_headers: dict):
    response = client.post(
        "/api/v1/cron-jobs",
        json={
            "name": "Morning check",
            "triggerType": "daily",
            "triggerConfig": {"hour": 8, "minute": 0},
            "timezone": "UTC",
            "scopeType": "all",
        },
        headers=launch_headers,
    )
    assert response.status_code == 201
    body = response.json()
    assert body["triggerType"] == "daily"
    assert body["scopeType"] == "all"
    assert body["isEnabled"] is True


def test_create_cron_job_invalid_trigger_config_returns_400(client: TestClient, launch_headers: dict):
    response = client.post(
        "/api/v1/cron-jobs",
        json={
            "name": "Bad",
            "triggerType": "daily",
            "triggerConfig": {"hour": 25, "minute": 0},
            "timezone": "UTC",
            "scopeType": "all",
        },
        headers=launch_headers,
    )
    assert response.status_code == 400
    assert response.json()["message_code"] == Keys.cron_job.invalid_trigger_config


def _create_payload(trigger_type: str, trigger_config: dict, timezone: str = "UTC") -> dict:
    return {
        "name": "Bad",
        "triggerType": trigger_type,
        "triggerConfig": trigger_config,
        "timezone": timezone,
        "scopeType": "all",
    }


def test_create_cron_job_unparseable_expression_is_rejected_before_saving(
    client: TestClient, launch_headers: dict
):
    response = client.post(
        "/api/v1/cron-jobs",
        json=_create_payload("cron", {"expression": "not a cron"}),
        headers=launch_headers,
    )
    assert response.status_code == 400
    assert response.json()["message_code"] == Keys.cron_job.invalid_trigger_config
    assert client.get("/api/v1/cron-jobs", headers=launch_headers).json()["totalCount"] == 0


def test_create_cron_job_unknown_timezone_is_rejected(client: TestClient, launch_headers: dict):
    response = client.post(
        "/api/v1/cron-jobs",
        json=_create_payload("daily", {"hour": 8, "minute": 0}, "Mars/Olympus"),
        headers=launch_headers,
    )
    assert response.status_code == 400
    assert response.json()["message_code"] == Keys.cron_job.invalid_trigger_config


def test_create_cron_job_every_minute_expression_is_below_the_minimum_frequency(
    client: TestClient, launch_headers: dict
):
    response = client.post(
        "/api/v1/cron-jobs",
        json=_create_payload("cron", {"expression": "* * * * *"}),
        headers=launch_headers,
    )
    assert response.status_code == 400
    assert response.json()["message_code"] == Keys.cron_job.invalid_trigger_config


def test_create_cron_job_project_scope_missing_project_id_returns_422(
    client: TestClient, launch_headers: dict
):
    response = client.post(
        "/api/v1/cron-jobs",
        json={
            "name": "Bad",
            "triggerType": "daily",
            "triggerConfig": {"hour": 8, "minute": 0},
            "timezone": "UTC",
            "scopeType": "project",
        },
        headers=launch_headers,
    )
    assert response.status_code == 422


def test_create_cron_job_endpoints_scope_with_no_valid_endpoints_returns_invalid_scope(
    client: TestClient, launch_headers: dict
):
    response = client.post(
        "/api/v1/cron-jobs",
        json={
            "name": "Endpoint check",
            "triggerType": "interval",
            "triggerConfig": {"interval_seconds": 900},
            "timezone": "UTC",
            "scopeType": "endpoints",
            "endpointIds": ["00000000-0000-0000-0000-000000000000"],
        },
        headers=launch_headers,
    )
    assert response.status_code == 400
    assert response.json()["message_code"] == Keys.cron_job.invalid_scope


def test_create_cron_job_endpoints_scope(client: TestClient, launch_headers: dict):
    project_id = _create_project(client, launch_headers)
    endpoint_id = _create_endpoint(client, launch_headers, project_id)

    response = client.post(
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
    )
    assert response.status_code == 201
    assert response.json()["endpointIds"] == [endpoint_id]


def test_enable_disable_and_delete_cron_job(client: TestClient, launch_headers: dict):
    create_response = client.post(
        "/api/v1/cron-jobs",
        json={
            "name": "Job",
            "triggerType": "cron",
            "triggerConfig": {"expression": "0 8 * * *"},
            "timezone": "UTC",
            "scopeType": "all",
        },
        headers=launch_headers,
    )
    cron_job_id = create_response.json()["id"]

    disable_response = client.post(f"/api/v1/cron-jobs/{cron_job_id}/disable", headers=launch_headers)
    assert disable_response.status_code == 200
    assert disable_response.json()["isEnabled"] is False

    enable_response = client.post(f"/api/v1/cron-jobs/{cron_job_id}/enable", headers=launch_headers)
    assert enable_response.status_code == 200
    assert enable_response.json()["isEnabled"] is True

    delete_response = client.delete(f"/api/v1/cron-jobs/{cron_job_id}", headers=launch_headers)
    assert delete_response.status_code == 204

    missing = client.get(f"/api/v1/cron-jobs/{cron_job_id}", headers=launch_headers)
    assert missing.status_code == 404
    assert missing.json()["message_code"] == Keys.cron_job.not_found


def test_create_cron_job_interval_below_15_minutes_returns_422(client: TestClient, launch_headers: dict):
    project_id = _create_project(client, launch_headers)
    response = client.post(
        "/api/v1/cron-jobs",
        json={
            "name": "Too fast",
            "triggerType": "interval",
            "triggerConfig": {"interval_seconds": 899},
            "timezone": "UTC",
            "scopeType": "project",
            "projectId": project_id,
        },
        headers=launch_headers,
    )
    assert response.status_code == 422
