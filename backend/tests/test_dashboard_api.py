import pytest
from fastapi.testclient import TestClient

from src.api.dependencies import get_http_checker_service
from src.application.interfaces.i_http_checker_service import (
    EndpointCheckOutcome,
    IHttpCheckerService,
)
from src.domain.enums.endpoint_status_enum import EndpointStatusEnum
from tests.conftest import create_endpoint, create_monitored_project
from tests.test_check_run_api import fake_checker  # noqa: F401 — reused fixture


def test_dashboard_summary_counts_endpoints_by_status(client: TestClient, launch_headers: dict):
    project_id, environment_id = create_monitored_project(client, launch_headers, name="P")
    create_endpoint(client, launch_headers, project_id, environment_id, name="E1", path="/a")
    create_endpoint(client, launch_headers, project_id, environment_id, name="E2", path="/b")

    response = client.get("/api/v1/dashboard", headers=launch_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["totalProjects"] == 1
    assert body["activeProjects"] == 1
    assert body["totalEndpoints"] == 2
    assert body["unknownCount"] == 2
    assert body["healthyCount"] == 0
    assert body["recentCheckRuns"] == []


def test_dashboard_ignores_projects_without_monitoring(client: TestClient, launch_headers: dict):
    create_monitored_project(client, launch_headers, name="Monitored")
    client.post(
        "/api/v1/projects",
        json={"name": "Bare"},
        headers=launch_headers,
    )

    body = client.get("/api/v1/dashboard", headers=launch_headers).json()
    assert body["totalProjects"] == 1
    assert body["activeProjects"] == 1


def test_dashboard_requires_unlocked_vault(client: TestClient, launch_headers: dict):
    client.post("/api/v1/vault/password", json={"newPassword": "hunter22"}, headers=launch_headers)
    client.post("/api/v1/vault/lock", headers=launch_headers)

    response = client.get("/api/v1/dashboard", headers=launch_headers)
    assert response.status_code == 423


@pytest.mark.usefixtures("fake_checker")
def test_dashboard_reports_endpoint_uptime_and_latency(client: TestClient, launch_headers: dict):
    project_id, environment_id = create_monitored_project(client, launch_headers)
    endpoint_id = create_endpoint(client, launch_headers, project_id, environment_id)
    client.post(f"/api/v1/endpoints/{endpoint_id}/test-now", headers=launch_headers)
    client.post(f"/api/v1/endpoints/{endpoint_id}/test-now", headers=launch_headers)

    [row] = client.get("/api/v1/dashboard", headers=launch_headers).json()["endpointUptime"]
    assert row["endpointId"] == endpoint_id
    assert row["uptimeDay"] == row["uptimeWeek"] == row["uptimeMonth"] == 100.0
    assert len(row["recentLatencyMs"]) == 2  # one entry per call, not per hour
    assert row["avgLatencyMs"] is not None


def test_dashboard_endpoint_without_checks_has_no_uptime(client: TestClient, launch_headers: dict):
    project_id, environment_id = create_monitored_project(client, launch_headers)
    create_endpoint(client, launch_headers, project_id, environment_id)

    [row] = client.get("/api/v1/dashboard", headers=launch_headers).json()["endpointUptime"]
    assert row["uptimeDay"] is None
    assert row["avgLatencyMs"] is None


def test_dashboard_recent_latency_is_capped_per_endpoint(client: TestClient, launch_headers: dict):
    class _Checker(IHttpCheckerService):
        async def check_endpoint(self, environment, endpoint) -> EndpointCheckOutcome:
            duration = 5 if endpoint.path == "/busy" else 1000
            return EndpointCheckOutcome(EndpointStatusEnum.HEALTHY, 200, duration, None, None)

    client.app.dependency_overrides[get_http_checker_service] = _Checker  # type: ignore[union-attr]
    try:
        project_id, environment_id = create_monitored_project(client, launch_headers)
        busy = create_endpoint(client, launch_headers, project_id, environment_id, name="B", path="/busy")
        other = create_endpoint(client, launch_headers, project_id, environment_id, name="O", path="/other")
        for _ in range(25):
            client.post(f"/api/v1/endpoints/{busy}/test-now", headers=launch_headers)
        client.post(f"/api/v1/endpoints/{other}/test-now", headers=launch_headers)
    finally:
        client.app.dependency_overrides.pop(get_http_checker_service, None)  # type: ignore[union-attr]

    rows = {
        r["endpointId"]: r
        for r in client.get("/api/v1/dashboard", headers=launch_headers).json()["endpointUptime"]
    }
    assert rows[busy]["recentLatencyMs"] == [5] * 20
    assert rows[other]["recentLatencyMs"] == [1000]  # another endpoint's calls don't leak in
