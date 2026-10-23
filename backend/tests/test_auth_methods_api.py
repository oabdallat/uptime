import json

from fastapi.testclient import TestClient
from httpx import Response

from src.application.common.data_transfer.envelope import FORMAT_NAME, FORMAT_VERSION, _checksum

from src.i18n.keys import Keys
from tests.conftest import create_monitored_project

_ENVIRONMENTS = "/api/v1/projects/{project_id}/monitoring/environments/{environment_id}"
_BEARER = {"type": "bearer", "token": "super-secret-token"}


def _environment_body(auth: dict | None) -> dict:
    body: dict = {"name": "Default", "baseUrl": "https://api.example.com", "isDefault": True}
    if auth is not None:
        body["auth"] = auth
    return body


def _update_environment(client: TestClient, headers: dict, ids: tuple[str, str], auth: dict | None):
    project_id, environment_id = ids
    return client.put(
        _ENVIRONMENTS.format(project_id=project_id, environment_id=environment_id),
        json=_environment_body(auth),
        headers=headers,
    )


def _environment_auth(client: TestClient, headers: dict, project_id: str) -> dict:
    details = client.get(f"/api/v1/projects/{project_id}", headers=headers).json()
    return details["monitoring"]["environments"][0]["auth"]


# region Environment auth

def test_a_new_environment_has_no_auth(client: TestClient, launch_headers: dict):
    project_id, _ = create_monitored_project(client, launch_headers)
    assert _environment_auth(client, launch_headers, project_id) == {
        "type": "none", "config": {}, "secretsSet": [], "hasCachedToken": False, "loginRequest": None,
    }


def test_secrets_are_never_returned(client: TestClient, launch_headers: dict):
    project_id, _ = create_monitored_project(client, launch_headers, auth=_BEARER)

    response = client.get(f"/api/v1/projects/{project_id}", headers=launch_headers)

    assert "super-secret-token" not in response.text
    auth = _environment_auth(client, launch_headers, project_id)
    assert auth["type"] == "bearer"
    assert auth["config"] == {"prefix": "Bearer"}
    assert auth["secretsSet"] == ["token"]


def test_every_method_round_trips_its_visible_settings(client: TestClient, launch_headers: dict):
    ids = create_monitored_project(client, launch_headers)
    cases = {
        "basic": {"type": "basic", "username": "ada", "password": "pw"},
        "api_key": {"type": "api_key", "name": "X-Api-Key", "value": "k", "location": "query"},
        "oauth2": {
            "type": "oauth2", "grantType": "password", "tokenUrl": "https://auth.example.com/token",
            "clientId": "cid", "clientSecret": "cs", "username": "ada", "password": "pw",
            "clientAuthentication": "basic_header", "scope": "read write",
        },
    }
    for expected_type, auth in cases.items():
        response = _update_environment(client, launch_headers, ids, auth)
        assert response.status_code == 200, response.text
        returned = response.json()["auth"]
        assert returned["type"] == expected_type
        assert all(secret not in str(returned["config"]) for secret in ("pw", "cs"))

    config = returned["config"]
    assert config["grantType"] == "password"
    assert config["tokenUrl"] == "https://auth.example.com/token"
    assert config["scope"] == "read write"
    assert returned["secretsSet"] == ["clientSecret", "password"]


def test_omitting_a_secret_on_update_keeps_the_stored_one(client: TestClient, launch_headers: dict):
    ids = create_monitored_project(client, launch_headers, auth=_BEARER)

    response = _update_environment(client, launch_headers, ids, {"type": "bearer", "prefix": "Token"})

    assert response.status_code == 200
    assert response.json()["auth"]["secretsSet"] == ["token"]
    assert response.json()["auth"]["config"] == {"prefix": "Token"}


def test_a_secret_is_required_when_the_method_changes(client: TestClient, launch_headers: dict):
    ids = create_monitored_project(client, launch_headers, auth=_BEARER)

    response = _update_environment(client, launch_headers, ids, {"type": "basic", "username": "ada"})

    assert response.status_code == 400
    assert response.json()["message_code"] == Keys.project.auth_secret_required


def test_switching_to_none_forgets_the_credentials(client: TestClient, launch_headers: dict):
    ids = create_monitored_project(client, launch_headers, auth=_BEARER)

    _update_environment(client, launch_headers, ids, {"type": "none"})
    response = _update_environment(client, launch_headers, ids, {"type": "bearer"})

    assert response.status_code == 400  # the old token was not kept around


def test_invalid_settings_are_rejected(client: TestClient, launch_headers: dict):
    ids = create_monitored_project(client, launch_headers)
    invalid = [
        {"type": "basic", "username": "a:b", "password": "pw"},
        {"type": "bearer", "token": "line\nbreak"},
        {"type": "bearer", "token": "t", "prefix": "two words"},
        {"type": "api_key", "name": "bad header", "value": "v"},
        {"type": "oauth2", "tokenUrl": "ftp://auth.example.com", "clientId": "c"},
        {"type": "oauth2", "tokenUrl": "https://auth.example.com/token"},
        {"type": "oauth2", "grantType": "password", "tokenUrl": "https://auth.example.com/token"},
        {"type": "kerberos"},
    ]
    for auth in invalid:
        response = _update_environment(client, launch_headers, ids, auth)
        assert response.status_code == 422, auth

# endregion Environment auth


# region Endpoint auth

def _create(client: TestClient, headers: dict, ids: tuple[str, str], **extra) -> Response:
    project_id, environment_id = ids
    return client.post(
        "/api/v1/endpoints",
        json={"projectId": project_id, "environmentId": environment_id, "name": "E", "path": "/e", **extra},
        headers=headers,
    )


def test_endpoints_inherit_by_default(client: TestClient, launch_headers: dict):
    ids = create_monitored_project(client, launch_headers, auth=_BEARER)
    body = _create(client, launch_headers, ids).json()
    assert body["authMode"] == "inherit"
    assert body["auth"] is None


def test_a_custom_endpoint_has_its_own_masked_auth(client: TestClient, launch_headers: dict):
    ids = create_monitored_project(client, launch_headers, auth=_BEARER)
    auth = {"type": "api_key", "name": "X-Key", "value": "endpoint-secret"}

    response = _create(client, launch_headers, ids, authMode="custom", auth=auth)

    assert response.status_code == 201
    assert "endpoint-secret" not in response.text
    body = response.json()
    assert body["authMode"] == "custom"
    assert body["auth"]["type"] == "api_key"
    assert body["auth"]["secretsSet"] == ["value"]

    listed = client.get("/api/v1/endpoints", headers=launch_headers).json()["data"][0]
    assert (listed["authMode"], listed["authType"]) == ("custom", "api_key")


def test_custom_needs_an_endpoint_level_method(client: TestClient, launch_headers: dict):
    ids = create_monitored_project(client, launch_headers)
    for auth in (None, {"type": "none"}, {"type": "login_request", "tokenRequest": {"path": "/t"}}):
        extra = {"authMode": "custom", **({"auth": auth} if auth else {})}
        assert _create(client, launch_headers, ids, **extra).status_code == 422, auth


def test_auth_sent_without_custom_mode_is_ignored(client: TestClient, launch_headers: dict):
    ids = create_monitored_project(client, launch_headers)
    body = _create(client, launch_headers, ids, authMode="none", auth=_BEARER).json()
    assert body["authMode"] == "none"
    assert body["auth"] is None


def test_updating_an_endpoint_can_keep_its_secret_or_drop_custom_auth(
    client: TestClient, launch_headers: dict
):
    ids = create_monitored_project(client, launch_headers)
    endpoint_id = _create(
        client, launch_headers, ids, authMode="custom", auth={"type": "bearer", "token": "secret"}
    ).json()["id"]
    update = {"name": "E", "path": "/e", "authMode": "custom", "auth": {"type": "bearer", "prefix": "Token"}}

    kept = client.put(f"/api/v1/endpoints/{endpoint_id}", json=update, headers=launch_headers)
    assert kept.json()["auth"]["secretsSet"] == ["token"]
    assert kept.json()["auth"]["config"] == {"prefix": "Token"}

    dropped = client.put(
        f"/api/v1/endpoints/{endpoint_id}",
        json={"name": "E", "path": "/e", "authMode": "inherit"},
        headers=launch_headers,
    )
    assert dropped.json()["authMode"] == "inherit"
    assert dropped.json()["auth"] is None


def test_a_custom_endpoint_without_its_secret_is_rejected(client: TestClient, launch_headers: dict):
    ids = create_monitored_project(client, launch_headers)
    response = _create(client, launch_headers, ids, authMode="custom", auth={"type": "bearer"})
    assert response.status_code == 400
    assert response.json()["message_code"] == Keys.endpoint.auth_secret_required

# endregion Endpoint auth


# region Export / import

def _export(client: TestClient, headers: dict, password: str | None) -> str:
    body: dict = {"categories": ["projects"], **({"password": password} if password else {})}
    return client.post("/api/v1/data-transfer/export", json=body, headers=headers).json()["content"]


def _import_overwriting(client: TestClient, headers: dict, content: str, password: str | None):
    body: dict = {"content": content, "categories": ["projects"], "conflictStrategy": "overwrite"}
    if password:
        body["password"] = password
    return client.post("/api/v1/data-transfer/import", json=body, headers=headers)


def _seed_authenticated_project(client: TestClient, headers: dict) -> tuple[str, str]:
    ids = create_monitored_project(client, headers, auth=_BEARER)
    _create(client, headers, ids, authMode="custom", auth={"type": "basic", "username": "u", "password": "endpoint-pw"})
    return ids


def test_a_plain_export_leaves_secrets_out(client: TestClient, launch_headers: dict):
    _seed_authenticated_project(client, launch_headers)

    content = _export(client, launch_headers, password=None)

    assert "super-secret-token" not in content
    assert "endpoint-pw" not in content
    assert '"username": "u"' in content


def test_an_encrypted_export_carries_secrets_through_a_round_trip(client: TestClient, launch_headers: dict):
    project_id, _ = _seed_authenticated_project(client, launch_headers)
    content = _export(client, launch_headers, password="correct horse battery staple")
    client.delete(f"/api/v1/projects/{project_id}", headers=launch_headers)

    response = _import_overwriting(client, launch_headers, content, "correct horse battery staple")
    assert response.status_code == 200, response.text

    project = next(
        p for p in client.get("/api/v1/projects", headers=launch_headers).json()["data"] if p["name"] == "Prod API"
    )
    details = client.get(f"/api/v1/projects/{project['id']}", headers=launch_headers).json()
    assert details["monitoring"]["environments"][0]["auth"]["secretsSet"] == ["token"]
    endpoint = client.get("/api/v1/endpoints", headers=launch_headers).json()["data"][0]
    assert (endpoint["authMode"], endpoint["authType"]) == ("custom", "basic")
    stored = client.get(f"/api/v1/endpoints/{endpoint['id']}", headers=launch_headers).json()
    assert stored["auth"]["secretsSet"] == ["password"]


def test_importing_a_plain_file_keeps_the_secrets_already_stored(client: TestClient, launch_headers: dict):
    project_id, _ = _seed_authenticated_project(client, launch_headers)
    content = _export(client, launch_headers, password=None)

    response = _import_overwriting(client, launch_headers, content, None)

    assert response.status_code == 200, response.text
    assert response.json()["warnings"] == []
    details = client.get(f"/api/v1/projects/{project_id}", headers=launch_headers).json()
    assert details["monitoring"]["environments"][0]["auth"]["secretsSet"] == ["token"]
    endpoint = client.get("/api/v1/endpoints", headers=launch_headers).json()["data"][0]
    stored = client.get(f"/api/v1/endpoints/{endpoint['id']}", headers=launch_headers).json()
    assert stored["auth"]["secretsSet"] == ["password"]


def test_importing_auth_that_lacks_its_secret_reports_a_warning_instead_of_failing(
    client: TestClient, launch_headers: dict
):
    payload = {
        "projects": [{
            "ref": "p1", "name": "Fresh",
            "monitoring": {"environments": [{
                "name": "Default", "baseUrl": "https://api.example.com", "isDefault": True,
                "auth": {"type": "bearer", "prefix": "Bearer"},
            }]},
            "endpoints": [{
                "ref": "e1", "environment": "Default", "name": "A", "path": "/a",
                "authMode": "custom", "auth": {"type": "basic", "username": "u"},
            }],
        }]
    }
    envelope = {
        "format": FORMAT_NAME, "version": FORMAT_VERSION, "encrypted": False,
        "exportedAt": "2026-01-01T00:00:00+00:00", "appVersion": "1.0.0",
        "checksum": _checksum(payload), "payload": payload,
    }

    response = _import_overwriting(client, launch_headers, json.dumps(envelope), None)

    assert response.status_code == 200, response.text
    assert sorted(w["code"] for w in response.json()["warnings"]) == [
        "endpoint_auth_invalid",
        "environment_auth_invalid",
    ]
    project = next(
        p for p in client.get("/api/v1/projects", headers=launch_headers).json()["data"] if p["name"] == "Fresh"
    )
    details = client.get(f"/api/v1/projects/{project['id']}", headers=launch_headers).json()
    assert details["monitoring"]["environments"][0]["auth"]["type"] == "none"
    endpoint = client.get("/api/v1/endpoints", headers=launch_headers).json()["data"][0]
    assert endpoint["authMode"] == "none"


def test_files_exported_before_auth_methods_still_import(client: TestClient, launch_headers: dict):
    legacy = {
        "projects": [{
            "ref": "p1", "name": "Legacy",
            "monitoring": {"environments": [{
                "name": "Default", "baseUrl": "https://api.example.com", "isDefault": True,
                "tokenRequest": {"path": "/login", "accessField": "token"},
            }]},
            "endpoints": [
                {"ref": "e1", "environment": "Default", "name": "A", "path": "/a", "requiresAuth": True},
                {"ref": "e2", "environment": "Default", "name": "B", "path": "/b", "requiresAuth": False},
            ],
        }]
    }
    envelope = {
        "format": FORMAT_NAME, "version": FORMAT_VERSION, "encrypted": False,
        "exportedAt": "2026-01-01T00:00:00+00:00", "appVersion": "1.0.0",
        "checksum": _checksum(legacy), "payload": legacy,
    }
    response = client.post(
        "/api/v1/data-transfer/import",
        json={"content": json.dumps(envelope), "categories": ["projects"]},
        headers=launch_headers,
    )
    assert response.status_code == 200, response.text

    project = next(
        p for p in client.get("/api/v1/projects", headers=launch_headers).json()["data"] if p["name"] == "Legacy"
    )
    details = client.get(f"/api/v1/projects/{project['id']}", headers=launch_headers).json()
    auth = details["monitoring"]["environments"][0]["auth"]
    assert auth["type"] == "login_request"
    assert auth["loginRequest"]["path"] == "/login"
    modes = {
        e["name"]: e["authMode"] for e in client.get("/api/v1/endpoints", headers=launch_headers).json()["data"]
    }
    assert modes == {"A": "inherit", "B": "none"}

# endregion Export / import
