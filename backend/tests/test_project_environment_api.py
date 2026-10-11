from fastapi.testclient import TestClient

from src.i18n.keys import Keys
from tests.conftest import create_endpoint, create_monitored_project


def test_environment_crud_round_trip(client: TestClient, launch_headers: dict):
    project_id, _ = create_monitored_project(client, launch_headers)

    add_response = client.post(
        f"/api/v1/projects/{project_id}/monitoring/environments",
        json={"name": "Staging", "baseUrl": "https://staging.example.com", "sortOrder": 1},
        headers=launch_headers,
    )
    assert add_response.status_code == 201
    environment_id = add_response.json()["id"]
    assert add_response.json()["baseUrl"] == "https://staging.example.com"

    update_response = client.put(
        f"/api/v1/projects/{project_id}/monitoring/environments/{environment_id}",
        json={
            "name": "Staging 2",
            "baseUrl": "https://staging2.example.com",
            "isDefault": True,
            "sortOrder": 2,
        },
        headers=launch_headers,
    )
    assert update_response.status_code == 200
    assert update_response.json()["name"] == "Staging 2"
    assert update_response.json()["isDefault"] is True

    details = client.get(f"/api/v1/projects/{project_id}", headers=launch_headers).json()
    environments = details["monitoring"]["environments"]
    assert len(environments) == 2
    # Making one default clears the flag on its siblings.
    assert [e["isDefault"] for e in environments].count(True) == 1

    delete_response = client.delete(
        f"/api/v1/projects/{project_id}/monitoring/environments/{environment_id}",
        headers=launch_headers,
    )
    assert delete_response.status_code == 204

    details = client.get(f"/api/v1/projects/{project_id}", headers=launch_headers).json()
    assert len(details["monitoring"]["environments"]) == 1


def test_duplicate_environment_name_returns_409(client: TestClient, launch_headers: dict):
    project_id, _ = create_monitored_project(client, launch_headers)

    response = client.post(
        f"/api/v1/projects/{project_id}/monitoring/environments",
        json={"name": "Default", "baseUrl": "https://other.example.com"},
        headers=launch_headers,
    )
    assert response.status_code == 409
    assert response.json()["message_code"] == Keys.project.duplicate_environment_name


def test_delete_environment_in_use_returns_409(client: TestClient, launch_headers: dict):
    project_id, environment_id = create_monitored_project(client, launch_headers)
    create_endpoint(client, launch_headers, project_id, environment_id)

    response = client.delete(
        f"/api/v1/projects/{project_id}/monitoring/environments/{environment_id}",
        headers=launch_headers,
    )
    assert response.status_code == 409
    assert response.json()["message_code"] == Keys.project.environment_in_use


def test_disable_monitoring_while_an_environment_is_in_use_returns_409(
    client: TestClient, launch_headers: dict
):
    project_id, environment_id = create_monitored_project(client, launch_headers)
    create_endpoint(client, launch_headers, project_id, environment_id)

    response = client.delete(f"/api/v1/projects/{project_id}/monitoring", headers=launch_headers)
    assert response.status_code == 409
    assert response.json()["message_code"] == Keys.project.environment_in_use


def test_delete_unknown_environment_returns_404(client: TestClient, launch_headers: dict):
    project_id, _ = create_monitored_project(client, launch_headers)

    response = client.delete(
        f"/api/v1/projects/{project_id}/monitoring/environments/"
        "00000000-0000-0000-0000-000000000000",
        headers=launch_headers,
    )
    assert response.status_code == 404
    assert response.json()["message_code"] == Keys.project.environment_not_found


def test_add_environment_without_monitoring_returns_404(client: TestClient, launch_headers: dict):
    project_id = client.post(
        "/api/v1/projects", json={"name": "Bare"}, headers=launch_headers
    ).json()["id"]

    response = client.post(
        f"/api/v1/projects/{project_id}/monitoring/environments",
        json={"name": "Staging", "baseUrl": "https://staging.example.com"},
        headers=launch_headers,
    )
    assert response.status_code == 404
    assert response.json()["message_code"] == Keys.project.monitoring_not_enabled


def test_create_endpoint_with_unknown_environment_returns_404(
    client: TestClient, launch_headers: dict
):
    project_id, _ = create_monitored_project(client, launch_headers)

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
    assert response.json()["message_code"] == Keys.project.environment_not_found
