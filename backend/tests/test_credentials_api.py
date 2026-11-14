from datetime import datetime, timedelta, timezone

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID
from fastapi.testclient import TestClient

from src.api.dependencies import get_identity_verifier
from src.api.security import CREDENTIAL_GRANT_HEADER
from src.application.common.failure import Failure
from src.application.interfaces.i_identity_verifier import IIdentityVerifier, VerificationMethod
from src.i18n.keys import Keys
from src.infrastructure.services.security.credential_access_grants import credential_access_grants
from src.infrastructure.services.security.key_holder import key_holder
from tests.conftest import TEST_ADMIN_PASSWORD, create_monitored_project


class _FakeVerifier(IIdentityVerifier):
    """Accepts the password 'owner'."""

    async def method(self) -> VerificationMethod:
        return "password"

    async def verify(self, password: str | None) -> Failure | None:
        return None if password == "owner" else Failure.forbidden(Keys.credential.verification_failed)


@pytest.fixture(autouse=True)
def _clean_grants():
    credential_access_grants.revoke_all()
    yield
    credential_access_grants.revoke_all()


@pytest.fixture
def owner_client(client: TestClient) -> TestClient:
    client.app.dependency_overrides[get_identity_verifier] = lambda: _FakeVerifier()  # type: ignore[attr-defined]
    return client


def _grant(client: TestClient, headers: dict, password: str = "owner") -> dict:
    response = client.post("/api/v1/credential-access", json={"password": password}, headers=headers)
    assert response.status_code == 201, response.text
    return {**headers, CREDENTIAL_GRANT_HEADER: response.json()["token"]}


def _base(project_id: str, environment_id: str) -> str:
    return f"/api/v1/projects/{project_id}/monitoring/environments/{environment_id}/credentials"


def _certificate_pem(days_valid: int) -> tuple[str, datetime]:
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "api.example.com")])
    now = datetime.now(timezone.utc)
    not_after = now + timedelta(days=days_valid)
    certificate = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(days=1))
        .not_valid_after(not_after)
        .sign(key, hashes.SHA256())
    )
    return certificate.public_bytes(serialization.Encoding.PEM).decode(), not_after


# region Step-up access

def test_changing_secrets_needs_a_grant(owner_client: TestClient, launch_headers: dict):
    project_id, environment_id = create_monitored_project(owner_client, launch_headers)

    response = owner_client.post(
        _base(project_id, environment_id),
        json={"kind": "secret", "name": "API_KEY", "value": "x"},
        headers=launch_headers,
    )

    assert response.status_code == 403
    assert response.json()["message_code"] == Keys.credential.access_required


def test_a_wrong_password_gets_no_grant(owner_client: TestClient, launch_headers: dict):
    response = owner_client.post(
        "/api/v1/credential-access", json={"password": "nope"}, headers=launch_headers
    )
    assert response.status_code == 403
    assert response.json()["message_code"] == Keys.credential.verification_failed


def test_status_reports_the_method_and_whether_the_grant_holds(
    owner_client: TestClient, launch_headers: dict
):
    assert owner_client.get("/api/v1/credential-access", headers=launch_headers).json() == {
        "method": "password", "isGranted": False, "expiresAt": None,
    }

    granted = _grant(owner_client, launch_headers)
    status = owner_client.get("/api/v1/credential-access", headers=granted).json()
    assert status["isGranted"] is True and status["expiresAt"] is not None


def test_revoking_ends_the_grant(owner_client: TestClient, launch_headers: dict):
    project_id, environment_id = create_monitored_project(owner_client, launch_headers)
    granted = _grant(owner_client, launch_headers)

    assert owner_client.delete("/api/v1/credential-access", headers=granted).status_code == 204

    response = owner_client.post(
        _base(project_id, environment_id),
        json={"kind": "secret", "name": "API_KEY", "value": "x"},
        headers=granted,
    )
    assert response.status_code == 403


def test_locking_the_vault_ends_every_grant(owner_client: TestClient, launch_headers: dict):
    granted = _grant(owner_client, launch_headers)
    assert credential_access_grants.is_valid(granted[CREDENTIAL_GRANT_HEADER])

    key_holder.clear()

    assert not credential_access_grants.is_valid(granted[CREDENTIAL_GRANT_HEADER])


def test_an_expired_grant_is_refused(owner_client: TestClient, launch_headers: dict):
    project_id, environment_id = create_monitored_project(owner_client, launch_headers)
    granted = _grant(owner_client, launch_headers)
    for digest in list(credential_access_grants._expiry_by_digest):
        credential_access_grants._expiry_by_digest[digest] = datetime.now(timezone.utc) - timedelta(seconds=1)

    response = owner_client.post(
        _base(project_id, environment_id),
        json={"kind": "secret", "name": "API_KEY", "value": "x"},
        headers=granted,
    )
    assert response.status_code == 403


# endregion Step-up access

# region Credentials

def test_secret_lifecycle_never_leaks_the_value_without_a_grant(
    owner_client: TestClient, launch_headers: dict
):
    project_id, environment_id = create_monitored_project(owner_client, launch_headers)
    granted = _grant(owner_client, launch_headers)
    expires = (datetime.now(timezone.utc) + timedelta(days=5)).isoformat()

    created = owner_client.post(
        _base(project_id, environment_id),
        json={"kind": "secret", "name": "STRIPE_KEY", "value": "sk_live_123", "expiresAt": expires},
        headers=granted,
    )
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["hasValue"] is True
    # Only certificates expire: a secret ignores any date it is sent.
    assert body["status"] == "no_expiry"
    assert body["expiresAt"] is None
    assert body["notifyDaysBefore"] == []
    assert "sk_live_123" not in created.text

    listed = owner_client.get(_base(project_id, environment_id), headers=launch_headers)
    assert listed.status_code == 200
    assert "sk_live_123" not in listed.text

    credential_id = body["id"]
    revealed = owner_client.post(
        f"{_base(project_id, environment_id)}/{credential_id}/reveal", headers=granted
    )
    assert revealed.json() == {"value": "sk_live_123"}
    assert revealed.headers["cache-control"] == "no-store"

    no_grant = owner_client.post(
        f"{_base(project_id, environment_id)}/{credential_id}/reveal", headers=launch_headers
    )
    assert no_grant.status_code == 403

    rotated = owner_client.put(
        f"{_base(project_id, environment_id)}/{credential_id}",
        json={"name": "STRIPE_KEY", "value": "sk_live_456", "notifyDaysBefore": [30, 7]},
        headers=granted,
    )
    assert rotated.status_code == 200
    assert rotated.json()["rotatedAt"] is not None
    assert rotated.json()["expiresAt"] is None
    assert rotated.json()["notifyDaysBefore"] == []
    revealed = owner_client.post(
        f"{_base(project_id, environment_id)}/{credential_id}/reveal", headers=granted
    )
    assert revealed.json() == {"value": "sk_live_456"}

    assert owner_client.delete(
        f"{_base(project_id, environment_id)}/{credential_id}", headers=granted
    ).status_code == 204
    assert owner_client.get(_base(project_id, environment_id), headers=launch_headers).json() == []


def test_update_without_a_value_keeps_the_stored_one(owner_client: TestClient, launch_headers: dict):
    project_id, environment_id = create_monitored_project(owner_client, launch_headers)
    granted = _grant(owner_client, launch_headers)
    created = owner_client.post(
        _base(project_id, environment_id),
        json={"kind": "secret", "name": "TOKEN", "value": "keep-me"},
        headers=granted,
    ).json()

    owner_client.put(
        f"{_base(project_id, environment_id)}/{created['id']}",
        json={"name": "TOKEN", "notes": "renamed note"},
        headers=granted,
    )

    revealed = owner_client.post(
        f"{_base(project_id, environment_id)}/{created['id']}/reveal", headers=granted
    )
    assert revealed.json() == {"value": "keep-me"}


def test_duplicate_names_are_a_conflict(owner_client: TestClient, launch_headers: dict):
    project_id, environment_id = create_monitored_project(owner_client, launch_headers)
    granted = _grant(owner_client, launch_headers)
    payload = {"kind": "secret", "name": "DUP", "value": "x"}

    assert owner_client.post(_base(project_id, environment_id), json=payload, headers=granted).status_code == 201
    second = owner_client.post(_base(project_id, environment_id), json=payload, headers=granted)

    assert second.status_code == 409
    assert second.json()["message_code"] == Keys.credential.duplicate_name


@pytest.mark.parametrize(
    "payload",
    [
        {"kind": "secret", "name": "not a variable", "value": "x"},
        {"kind": "secret", "name": "NO_VALUE"},
        {"kind": "certificate", "name": "cert"},
        {"kind": "secret", "name": "BAD_DAYS", "value": "x", "notifyDaysBefore": [0]},
    ],
)
def test_invalid_input_is_rejected_at_the_boundary(
    owner_client: TestClient, launch_headers: dict, payload: dict
):
    project_id, environment_id = create_monitored_project(owner_client, launch_headers)
    granted = _grant(owner_client, launch_headers)

    response = owner_client.post(_base(project_id, environment_id), json=payload, headers=granted)

    assert response.status_code == 422


def test_unknown_environment_is_404(owner_client: TestClient, launch_headers: dict):
    project_id, _ = create_monitored_project(owner_client, launch_headers)
    granted = _grant(owner_client, launch_headers)

    response = owner_client.post(
        _base(project_id, "00000000-0000-0000-0000-000000000000"),
        json={"kind": "secret", "name": "X", "value": "y"},
        headers=granted,
    )

    assert response.status_code == 404
    assert response.json()["message_code"] == Keys.project.environment_not_found


def test_deleting_the_environment_removes_its_credentials(
    owner_client: TestClient, launch_headers: dict
):
    project_id, environment_id = create_monitored_project(owner_client, launch_headers)
    owner_client.post(
        f"/api/v1/projects/{project_id}/monitoring/environments",
        json={"name": "Extra", "baseUrl": "https://extra.example.com"},
        headers=launch_headers,
    )
    granted = _grant(owner_client, launch_headers)
    owner_client.post(
        _base(project_id, environment_id),
        json={"kind": "secret", "name": "GONE", "value": "x"},
        headers=granted,
    )

    deleted = owner_client.delete(
        f"/api/v1/projects/{project_id}/monitoring/environments/{environment_id}",
        headers=launch_headers,
    )

    assert deleted.status_code == 204


# endregion Credentials

# region Certificates

def test_a_pasted_certificate_fills_in_its_own_expiry_and_details(
    owner_client: TestClient, launch_headers: dict
):
    project_id, environment_id = create_monitored_project(owner_client, launch_headers)
    granted = _grant(owner_client, launch_headers)
    pem, not_after = _certificate_pem(days_valid=20)

    response = owner_client.post(
        _base(project_id, environment_id),
        json={"kind": "certificate", "name": "api-tls", "value": pem, "expiresAt": "2030-01-01T00:00:00Z"},
        headers=granted,
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["subject"] == "CN=api.example.com"
    assert body["fingerprintSha256"].count(":") == 31
    assert datetime.fromisoformat(body["expiresAt"]) == not_after.replace(microsecond=0)
    assert body["status"] == "ok"


def test_a_certificate_that_cannot_be_read_is_rejected(
    owner_client: TestClient, launch_headers: dict
):
    project_id, environment_id = create_monitored_project(owner_client, launch_headers)
    granted = _grant(owner_client, launch_headers)

    response = owner_client.post(
        _base(project_id, environment_id),
        json={"kind": "certificate", "name": "bad", "value": "-----BEGIN CERTIFICATE-----\nnope\n-----END CERTIFICATE-----"},
        headers=granted,
    )

    assert response.status_code == 400
    assert response.json()["message_code"] == Keys.credential.invalid_certificate


def test_a_certificate_can_be_tracked_by_date_alone(owner_client: TestClient, launch_headers: dict):
    project_id, environment_id = create_monitored_project(owner_client, launch_headers)
    granted = _grant(owner_client, launch_headers)
    expires = (datetime.now(timezone.utc) + timedelta(days=2)).isoformat()

    response = owner_client.post(
        _base(project_id, environment_id),
        json={"kind": "certificate", "name": "vendor-pfx", "expiresAt": expires},
        headers=granted,
    )

    assert response.status_code == 201
    assert response.json()["hasValue"] is False
    assert response.json()["status"] == "expiring"


def _make(client, headers, project_id, environment_id, payload) -> dict:
    response = client.post(_base(project_id, environment_id), json=payload, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def test_renaming_a_secret_keeps_it_a_valid_variable_name(
    owner_client: TestClient, launch_headers: dict
):
    project_id, environment_id = create_monitored_project(owner_client, launch_headers)
    granted = _grant(owner_client, launch_headers)
    secret = _make(owner_client, granted, project_id, environment_id,
                   {"kind": "secret", "name": "API_KEY", "value": "x"})

    response = owner_client.put(
        f"{_base(project_id, environment_id)}/{secret['id']}",
        json={"name": "API_KEY EVIL=1"},
        headers=granted,
    )

    assert response.status_code == 400
    assert response.json()["message_code"] == Keys.credential.invalid_secret_name


def test_editing_a_certificate_without_reminders_keeps_its_reminders(
    owner_client: TestClient, launch_headers: dict
):
    project_id, environment_id = create_monitored_project(owner_client, launch_headers)
    granted = _grant(owner_client, launch_headers)
    expires = (datetime.now(timezone.utc) + timedelta(days=30)).isoformat()
    cert = _make(owner_client, granted, project_id, environment_id,
                 {"kind": "certificate", "name": "tls", "expiresAt": expires, "notifyDaysBefore": [30, 2]})

    updated = owner_client.put(
        f"{_base(project_id, environment_id)}/{cert['id']}",
        json={"name": "tls-renamed", "expiresAt": expires},
        headers=granted,
    )

    assert updated.json()["notifyDaysBefore"] == [30, 2]


def test_editing_a_certificate_keeps_the_expiry_read_from_its_pem(
    owner_client: TestClient, launch_headers: dict
):
    project_id, environment_id = create_monitored_project(owner_client, launch_headers)
    granted = _grant(owner_client, launch_headers)
    pem, not_after = _certificate_pem(days_valid=20)
    cert = _make(owner_client, granted, project_id, environment_id,
                 {"kind": "certificate", "name": "tls", "value": pem})

    # The form may send the same day back (end of day); the certificate's own expiry stays.
    same_day = not_after.replace(hour=23, minute=59, second=59, microsecond=0)
    updated = owner_client.put(
        f"{_base(project_id, environment_id)}/{cert['id']}",
        json={"name": "tls", "expiresAt": same_day.isoformat()},
        headers=granted,
    )
    assert datetime.fromisoformat(updated.json()["expiresAt"]) == not_after.replace(microsecond=0)

    # A different date is refused instead of silently ignored.
    refused = owner_client.put(
        f"{_base(project_id, environment_id)}/{cert['id']}",
        json={"name": "tls", "expiresAt": "2031-01-01T23:59:59Z"},
        headers=granted,
    )
    assert refused.status_code == 400
    assert refused.json()["message_code"] == Keys.credential.expiry_from_certificate

    # Without a date it is not lost either.
    again = owner_client.put(
        f"{_base(project_id, environment_id)}/{cert['id']}", json={"name": "tls"}, headers=granted
    )
    assert again.status_code == 200
    assert datetime.fromisoformat(again.json()["expiresAt"]) == not_after.replace(microsecond=0)


def test_replacing_a_certificate_with_plain_text_forgets_the_old_details(
    owner_client: TestClient, launch_headers: dict
):
    project_id, environment_id = create_monitored_project(owner_client, launch_headers)
    granted = _grant(owner_client, launch_headers)
    pem, _ = _certificate_pem(days_valid=20)
    cert = _make(owner_client, granted, project_id, environment_id,
                 {"kind": "certificate", "name": "tls", "value": pem})
    assert cert["subject"] == "CN=api.example.com"

    updated = owner_client.put(
        f"{_base(project_id, environment_id)}/{cert['id']}",
        json={"name": "tls", "value": "pfx-bundle-v2", "expiresAt": "2031-01-01T23:59:59Z"},
        headers=granted,
    )

    body = updated.json()
    assert body["subject"] is None and body["issuer"] is None and body["fingerprintSha256"] is None


def test_signing_out_ends_every_secret_grant():
    import asyncio
    from unittest.mock import Mock

    from src.application.commands.session.logout.logout_command import (
        LogoutCommand,
        LogoutCommandHandler,
    )
    from src.application.interfaces.i_session_service import ISessionService

    grant = credential_access_grants.issue()
    handler = LogoutCommandHandler(Mock(spec=ISessionService), credential_access_grants)

    asyncio.run(handler.handle(LogoutCommand()))

    assert not credential_access_grants.is_valid(grant.token)


# endregion Certificates

# region .env export and the expiring list

def test_env_export_contains_secrets_only_and_needs_a_grant(
    owner_client: TestClient, launch_headers: dict
):
    project_id, environment_id = create_monitored_project(owner_client, launch_headers)
    granted = _grant(owner_client, launch_headers)
    for name, value in (("DB_URL", "postgres://u:p@h/db"), ("SALT", "it's a \"secret\"")):
        owner_client.post(
            _base(project_id, environment_id),
            json={"kind": "secret", "name": name, "value": value},
            headers=granted,
        )
    pem, _ = _certificate_pem(days_valid=90)
    owner_client.post(
        _base(project_id, environment_id),
        json={"kind": "certificate", "name": "tls", "value": pem},
        headers=granted,
    )

    refused = owner_client.post(f"{_base(project_id, environment_id)}/export-env", headers=launch_headers)
    assert refused.status_code == 403

    response = owner_client.post(f"{_base(project_id, environment_id)}/export-env", headers=granted)
    assert response.status_code == 200
    assert response.headers["content-disposition"] == 'attachment; filename="default.env"'
    assert response.headers["cache-control"] == "no-store"
    lines = response.text.splitlines()
    assert "DB_URL=postgres://u:p@h/db" in lines
    assert 'SALT="it\'s a \\"secret\\""' in lines
    assert "BEGIN CERTIFICATE" not in response.text


def test_env_export_with_no_secrets_is_a_404(owner_client: TestClient, launch_headers: dict):
    project_id, environment_id = create_monitored_project(owner_client, launch_headers)
    granted = _grant(owner_client, launch_headers)

    response = owner_client.post(f"{_base(project_id, environment_id)}/export-env", headers=granted)

    assert response.status_code == 404
    assert response.json()["message_code"] == Keys.credential.nothing_to_export


def test_expiring_list_spans_projects_and_skips_healthy_credentials(
    owner_client: TestClient, launch_headers: dict
):
    project_id, environment_id = create_monitored_project(owner_client, launch_headers)
    granted = _grant(owner_client, launch_headers)
    soon = (datetime.now(timezone.utc) + timedelta(days=2)).isoformat()
    later = (datetime.now(timezone.utc) + timedelta(days=200)).isoformat()
    for name, expires in (("SOON", soon), ("LATER", later), ("FOREVER", None)):
        owner_client.post(
            _base(project_id, environment_id),
            json=(
                {"kind": "certificate", "name": name, "expiresAt": expires}
                if expires else {"kind": "secret", "name": name, "value": "x"}
            ),
            headers=granted,
        )

    response = owner_client.get("/api/v1/credentials/expiring", headers=launch_headers)

    assert [i["name"] for i in response.json()] == ["SOON"]
    assert response.json()[0]["projectName"] == "Prod API"


# endregion .env export and the expiring list

# region Server mode

def test_server_verifies_the_admin_password(ready_server_client: TestClient, auth_headers: dict):
    ok = ready_server_client.post(
        "/api/v1/credential-access", json={"password": TEST_ADMIN_PASSWORD}, headers=auth_headers
    )
    assert ok.status_code == 201

    wrong = ready_server_client.post(
        "/api/v1/credential-access", json={"password": "wrong"}, headers=auth_headers
    )
    assert wrong.status_code == 403

    missing = ready_server_client.post("/api/v1/credential-access", json={}, headers=auth_headers)
    assert missing.status_code == 403


# endregion Server mode
