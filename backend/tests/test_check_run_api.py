import asyncio

import pytest
from fastapi.testclient import TestClient

from src.api.dependencies import get_http_checker_service
from src.application.interfaces.i_http_checker_service import (
    EndpointCheckOutcome,
    IHttpCheckerService,
)
from src.domain.entities.aggregates.endpoint.endpoint import Endpoint
from src.domain.enums.endpoint_status_enum import EndpointStatusEnum
from src.domain.entities.project_environment import ProjectEnvironment
from src.i18n.keys import Keys
from tests.conftest import create_endpoint, create_monitored_project


class _FakeHttpCheckerService(IHttpCheckerService):
    async def check_endpoint(
        self,
        environment: ProjectEnvironment,
        endpoint: Endpoint,
    ) -> EndpointCheckOutcome:
        return EndpointCheckOutcome(
            status=EndpointStatusEnum.HEALTHY,
            http_status=200,
            duration_ms=1,
            error=None,
            response_snapshot=None,
        )


@pytest.fixture
def fake_checker(client: TestClient):
    client.app.dependency_overrides[get_http_checker_service] = lambda: _FakeHttpCheckerService()  # type: ignore[union-attr]
    yield
    client.app.dependency_overrides.pop(get_http_checker_service, None)  # type: ignore[union-attr]


def _create_project_and_endpoint(client: TestClient, headers: dict) -> tuple[str, str]:
    project_id, environment_id = create_monitored_project(client, headers)
    return project_id, create_endpoint(client, headers, project_id, environment_id)


def test_endpoint_test_now_creates_check_run(client: TestClient, launch_headers: dict, fake_checker):
    _project_id, endpoint_id = _create_project_and_endpoint(client, launch_headers)

    response = client.post(f"/api/v1/endpoints/{endpoint_id}/test-now", headers=launch_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["totalCount"] == 1
    assert body["healthyCount"] == 1
    assert body["results"][0]["endpointId"] == endpoint_id

    endpoint_response = client.get(f"/api/v1/endpoints/{endpoint_id}", headers=launch_headers)
    assert endpoint_response.json()["status"] == "healthy"


def test_cron_job_run_now_creates_check_run(client: TestClient, launch_headers: dict, fake_checker):
    _create_project_and_endpoint(client, launch_headers)

    cron_job_id = client.post(
        "/api/v1/cron-jobs",
        json={
            "name": "Job",
            "triggerType": "interval",
            "triggerConfig": {"interval_seconds": 900},
            "timezone": "UTC",
            "scopeType": "all",
        },
        headers=launch_headers,
    ).json()["id"]

    response = client.post(f"/api/v1/cron-jobs/{cron_job_id}/run-now", headers=launch_headers)
    assert response.status_code == 200
    assert response.json()["totalCount"] == 1

    job_response = client.get(f"/api/v1/cron-jobs/{cron_job_id}", headers=launch_headers)
    assert job_response.json()["lastRunAt"] is not None


def test_run_now_missing_cron_job_returns_404(client: TestClient, launch_headers: dict, fake_checker):
    response = client.post(
        "/api/v1/cron-jobs/00000000-0000-0000-0000-000000000000/run-now", headers=launch_headers
    )
    assert response.status_code == 404
    assert response.json()["message_code"] == Keys.cron_job.not_found


def test_check_runs_list_and_get(client: TestClient, launch_headers: dict, fake_checker):
    _project_id, endpoint_id = _create_project_and_endpoint(client, launch_headers)
    client.post(f"/api/v1/endpoints/{endpoint_id}/test-now", headers=launch_headers)

    list_response = client.get("/api/v1/check-runs", headers=launch_headers)
    assert list_response.status_code == 200
    body = list_response.json()
    assert body["totalCount"] == 1
    check_run_id = body["data"][0]["id"]

    detail_response = client.get(f"/api/v1/check-runs/{check_run_id}", headers=launch_headers)
    assert detail_response.status_code == 200
    assert len(detail_response.json()["results"]) == 1


class _ConcurrencyTrackingChecker(IHttpCheckerService):
    def __init__(self) -> None:
        self.max_concurrent = 0
        self._active = 0

    async def check_endpoint(
        self,
        environment: ProjectEnvironment,
        endpoint: Endpoint,
    ) -> EndpointCheckOutcome:
        self._active += 1
        self.max_concurrent = max(self.max_concurrent, self._active)
        await asyncio.sleep(0.05)
        self._active -= 1
        return EndpointCheckOutcome(
            status=EndpointStatusEnum.HEALTHY,
            http_status=200,
            duration_ms=1,
            error=None,
            response_snapshot=None,
        )


def test_cron_job_run_now_checks_endpoints_concurrently(client: TestClient, launch_headers: dict):
    project_id, environment_id = create_monitored_project(client, launch_headers)
    for i in range(3):
        create_endpoint(client, launch_headers, project_id, environment_id, path=f"/health-{i}")

    checker = _ConcurrencyTrackingChecker()
    client.app.dependency_overrides[get_http_checker_service] = lambda: checker  # type: ignore[union-attr]
    try:
        cron_job_id = client.post(
            "/api/v1/cron-jobs",
            json={
                "name": "Job",
                "triggerType": "interval",
                "triggerConfig": {"interval_seconds": 900},
                "timezone": "UTC",
                "scopeType": "all",
            },
            headers=launch_headers,
        ).json()["id"]

        response = client.post(f"/api/v1/cron-jobs/{cron_job_id}/run-now", headers=launch_headers)
        assert response.status_code == 200
        assert response.json()["totalCount"] == 3
    finally:
        client.app.dependency_overrides.pop(get_http_checker_service, None)  # type: ignore[union-attr]

    assert checker.max_concurrent > 1


def test_get_missing_check_run_returns_404(client: TestClient, launch_headers: dict):
    response = client.get(
        "/api/v1/check-runs/00000000-0000-0000-0000-000000000000", headers=launch_headers
    )
    assert response.status_code == 404
    assert response.json()["message_code"] == Keys.check_run.not_found


def test_cron_job_next_run_time_is_populated(client: TestClient, launch_headers: dict):
    response = client.post(
        "/api/v1/cron-jobs",
        json={
            "name": "Job",
            "triggerType": "daily",
            "triggerConfig": {"hour": 8, "minute": 0},
            "timezone": "UTC",
            "scopeType": "all",
        },
        headers=launch_headers,
    )
    assert response.json()["nextRunAt"] is not None

    disable_response = client.post(
        f"/api/v1/cron-jobs/{response.json()['id']}/disable", headers=launch_headers
    )
    assert disable_response.json()["nextRunAt"] is None
