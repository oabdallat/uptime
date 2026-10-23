from fastapi.testclient import TestClient

from src.i18n.keys import Keys
from tests.conftest import create_endpoint, create_monitored_project


def _monitoring_body(base_url: str = "https://api.example.com") -> dict:
    return {"environments": [{"name": "Default", "baseUrl": base_url, "isDefault": True}]}


# region Identity CRUD

def test_projects_require_unlocked_vault(client: TestClient, launch_headers: dict):
    client.post("/api/v1/vault/password", json={"newPassword": "hunter22"}, headers=launch_headers)
    client.post("/api/v1/vault/lock", headers=launch_headers)

    response = client.get("/api/v1/projects", headers=launch_headers)
    assert response.status_code == 423
    assert response.json()["message_code"] == Keys.vault.locked


def test_create_project_without_capabilities(client: TestClient, launch_headers: dict):
    response = client.post("/api/v1/projects", json={"name": "Bare"}, headers=launch_headers)
    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Bare"
    assert body["monitoring"] is None


def test_create_project_duplicate_name_returns_409(client: TestClient, launch_headers: dict):
    payload = {"name": "Prod API"}
    client.post("/api/v1/projects", json=payload, headers=launch_headers)
    response = client.post("/api/v1/projects", json=payload, headers=launch_headers)
    assert response.status_code == 409
    assert response.json()["message_code"] == Keys.project.already_exists


def test_get_update_delete_project_round_trip(client: TestClient, launch_headers: dict):
    project_id = client.post(
        "/api/v1/projects", json={"name": "Prod API"}, headers=launch_headers
    ).json()["id"]

    get_response = client.get(f"/api/v1/projects/{project_id}", headers=launch_headers)
    assert get_response.status_code == 200
    assert get_response.json()["name"] == "Prod API"

    update_response = client.put(
        f"/api/v1/projects/{project_id}",
        json={"name": "Prod API v2", "icon": "pi pi-server", "isActive": False},
        headers=launch_headers,
    )
    assert update_response.status_code == 200
    assert update_response.json()["name"] == "Prod API v2"
    assert update_response.json()["icon"] == "pi pi-server"
    assert update_response.json()["isActive"] is False

    delete_response = client.delete(f"/api/v1/projects/{project_id}", headers=launch_headers)
    assert delete_response.status_code == 204

    missing_response = client.get(f"/api/v1/projects/{project_id}", headers=launch_headers)
    assert missing_response.status_code == 404
    assert missing_response.json()["message_code"] == Keys.project.not_found


def test_list_projects_reflects_created_projects(client: TestClient, launch_headers: dict):
    client.post("/api/v1/projects", json={"name": "A"}, headers=launch_headers)
    client.post("/api/v1/projects", json={"name": "B"}, headers=launch_headers)

    response = client.get("/api/v1/projects", headers=launch_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["totalCount"] == 2
    assert {p["name"] for p in body["data"]} == {"A", "B"}


def test_list_projects_reports_correct_endpoint_count_per_project(
    client: TestClient, launch_headers: dict
):
    project_a_id, environment_a_id = create_monitored_project(client, launch_headers, name="A")
    project_b_id, environment_b_id = create_monitored_project(client, launch_headers, name="B")
    client.post("/api/v1/projects", json={"name": "C"}, headers=launch_headers)

    create_endpoint(client, launch_headers, project_a_id, environment_a_id, path="/one")
    create_endpoint(client, launch_headers, project_a_id, environment_a_id, path="/two")
    create_endpoint(client, launch_headers, project_b_id, environment_b_id, path="/one")

    response = client.get("/api/v1/projects", headers=launch_headers)
    assert response.status_code == 200
    counts_by_name = {p["name"]: p["endpointCount"] for p in response.json()["data"]}
    assert counts_by_name == {"A": 2, "B": 1, "C": 0}

# endregion Identity CRUD


# region Monitoring capability

def test_create_project_with_monitoring_enables_it_in_one_call(
    client: TestClient, launch_headers: dict
):
    response = client.post(
        "/api/v1/projects",
        json={"name": "Prod API", "monitoring": _monitoring_body()},
        headers=launch_headers,
    )
    assert response.status_code == 201
    monitoring = response.json()["monitoring"]
    assert [e["baseUrl"] for e in monitoring["environments"]] == ["https://api.example.com"]
    assert monitoring["environments"][0]["auth"]["type"] == "none"


def test_add_environment_with_a_login_request_returns_it_in_the_clear(
    client: TestClient, launch_headers: dict
):
    project_id, _ = create_monitored_project(client, launch_headers, name="Token API")

    response = client.post(
        f"/api/v1/projects/{project_id}/monitoring/environments",
        json={
            "name": "Staging",
            "baseUrl": "https://staging.example.com",
            "auth": {
                "type": "login_request",
                "tokenRequest": {
                    "path": "/token",
                    "headers": {"Client-Id": "abc"},
                    "body": "client_secret=not-so-secret-value",
                },
            },
        },
        headers=launch_headers,
    )
    assert response.status_code == 201
    auth = response.json()["auth"]
    assert auth["type"] == "login_request"
    assert auth["loginRequest"]["path"] == "/token"
    assert auth["loginRequest"]["headers"] == {"Client-Id": "abc"}
    assert auth["loginRequest"]["body"] == "client_secret=not-so-secret-value"


def test_enable_monitoring_on_existing_project(client: TestClient, launch_headers: dict):
    project_id = client.post(
        "/api/v1/projects", json={"name": "Bare"}, headers=launch_headers
    ).json()["id"]

    response = client.post(
        f"/api/v1/projects/{project_id}/monitoring",
        json=_monitoring_body(),
        headers=launch_headers,
    )
    assert response.status_code == 201
    assert len(response.json()["environments"]) == 1

    details = client.get(f"/api/v1/projects/{project_id}", headers=launch_headers).json()
    assert details["monitoring"] is not None


def test_enable_monitoring_twice_returns_409(client: TestClient, launch_headers: dict):
    project_id, _ = create_monitored_project(client, launch_headers)

    response = client.post(
        f"/api/v1/projects/{project_id}/monitoring",
        json=_monitoring_body(),
        headers=launch_headers,
    )
    assert response.status_code == 409
    assert response.json()["message_code"] == Keys.project.monitoring_already_enabled


def test_update_environment_replaces_its_token_request(
    client: TestClient, launch_headers: dict
):
    project_id, environment_id = create_monitored_project(
        client, launch_headers, token_request={"path": "/token"}
    )

    response = client.put(
        f"/api/v1/projects/{project_id}/monitoring/environments/{environment_id}",
        json={
            "name": "Default", "baseUrl": "https://api.example.com", "isDefault": True,
            "auth": {
                "type": "login_request",
                "tokenRequest": {"path": "/v2/token", "headers": {"X-Api-Key": "new-value"}},
            },
        },
        headers=launch_headers,
    )
    assert response.status_code == 200
    login = response.json()["auth"]["loginRequest"]
    assert login["path"] == "/v2/token"
    assert login["headers"] == {"X-Api-Key": "new-value"}


def test_update_environment_without_an_auth_field_clears_it(
    client: TestClient, launch_headers: dict
):
    project_id, environment_id = create_monitored_project(
        client,
        launch_headers,
        token_request={"path": "/token", "headers": {"Client-Id": "abc"}},
    )
    before = client.get(f"/api/v1/projects/{project_id}", headers=launch_headers).json()
    assert before["monitoring"]["environments"][0]["auth"]["type"] == "login_request"

    response = client.put(
        f"/api/v1/projects/{project_id}/monitoring/environments/{environment_id}",
        json={"name": "Default", "baseUrl": "https://api.example.com", "isDefault": True},
        headers=launch_headers,
    )
    assert response.status_code == 200
    assert response.json()["auth"]["type"] == "none"
    assert response.json()["auth"]["loginRequest"] is None

    after = client.get(f"/api/v1/projects/{project_id}", headers=launch_headers).json()
    assert after["monitoring"]["environments"][0]["auth"]["type"] == "none"


def test_a_login_request_without_a_path_is_rejected(
    client: TestClient, launch_headers: dict
):
    project_id, environment_id = create_monitored_project(
        client, launch_headers, token_request={"path": "/token"}
    )

    response = client.put(
        f"/api/v1/projects/{project_id}/monitoring/environments/{environment_id}",
        json={
            "name": "Default", "baseUrl": "https://api.example.com", "isDefault": True,
            "auth": {"type": "login_request", "tokenRequest": {"headers": {"X-Api-Key": "value"}}},
        },
        headers=launch_headers,
    )
    assert response.status_code == 422


def test_disable_monitoring_removes_the_profile(client: TestClient, launch_headers: dict):
    project_id, _ = create_monitored_project(client, launch_headers)

    response = client.delete(f"/api/v1/projects/{project_id}/monitoring", headers=launch_headers)
    assert response.status_code == 204

    details = client.get(f"/api/v1/projects/{project_id}", headers=launch_headers).json()
    assert details["monitoring"] is None

# endregion Monitoring capability


