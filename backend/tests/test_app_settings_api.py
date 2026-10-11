from typing import cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.api.dependencies import get_email_test_service, get_os_notifier
from src.application.common.app_configurations.email_provider_settings import EmailProviderSettings
from src.application.interfaces.i_email_test_service import EmailTestResult, IEmailTestService
from src.application.interfaces.i_os_notifier import IOsNotifier


def test_get_default_settings(client: TestClient, launch_headers: dict):
    response = client.get("/api/v1/settings", headers=launch_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["isEmailConfigured"] is False
    assert body["smtpPort"] == 587
    assert body["smtpSecurity"] == "starttls"
    assert body["hasSmtpPassword"] is False
    assert body["osEnabled"] is True
    assert body["emailEnabled"] is False
    assert body["emailRecipients"] == []
    assert body["renotifyAfterHours"] == 24
    assert body["checkRunRetentionDays"] == 30


def test_update_notification_settings(client: TestClient, launch_headers: dict):
    response = client.put(
        "/api/v1/settings/notifications",
        json={
            "osEnabled": False,
            "emailEnabled": True,
            "emailRecipients": ["ops@example.com"],
            "renotifyAfterHours": 6,
        },
        headers=launch_headers,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["osEnabled"] is False
    assert body["emailEnabled"] is True
    assert body["emailRecipients"] == ["ops@example.com"]
    assert body["renotifyAfterHours"] == 6

    assert client.get("/api/v1/settings", headers=launch_headers).json()["renotifyAfterHours"] == 6


@pytest.mark.parametrize(
    "override",
    [{"renotifyAfterHours": 0}, {"renotifyAfterHours": 721}, {"emailRecipients": ["not-an-address"]}],
)
def test_invalid_notification_settings_return_422(
    client: TestClient, launch_headers: dict, override: dict
):
    body = {"osEnabled": True, "emailEnabled": True, "emailRecipients": [], "renotifyAfterHours": 24}
    response = client.put(
        "/api/v1/settings/notifications", json={**body, **override}, headers=launch_headers
    )
    assert response.status_code == 422


def test_update_monitoring_settings_keeps_notifications(client: TestClient, launch_headers: dict):
    client.put(
        "/api/v1/settings/notifications",
        json={"osEnabled": False, "emailEnabled": False, "emailRecipients": [], "renotifyAfterHours": 12},
        headers=launch_headers,
    )
    response = client.put(
        "/api/v1/settings/monitoring",
        json={"checkRunRetentionDays": 14, "defaultEndpointTimeoutSeconds": 20},
        headers=launch_headers,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["checkRunRetentionDays"] == 14
    assert body["renotifyAfterHours"] == 12
    assert body["osEnabled"] is False


def test_invalid_monitoring_settings_return_422(client: TestClient, launch_headers: dict):
    response = client.put(
        "/api/v1/settings/monitoring",
        json={"checkRunRetentionDays": 0, "defaultEndpointTimeoutSeconds": 30},
        headers=launch_headers,
    )
    assert response.status_code == 422


# region Test OS notification

class _FakeOsNotifier(IOsNotifier):
    def __init__(self, shown: bool) -> None:
        self.shown = shown
        self.calls: list[tuple[str, str]] = []

    async def notify(self, title: str, message: str) -> bool:
        self.calls.append((title, message))
        return self.shown


@pytest.mark.parametrize("shown", [True, False])
def test_send_test_os_notification_reports_whether_it_was_shown(
    client: TestClient, launch_headers: dict, shown: bool
):
    notifier = _FakeOsNotifier(shown)
    app = cast(FastAPI, client.app)
    app.dependency_overrides[get_os_notifier] = lambda: notifier
    try:
        response = client.post("/api/v1/settings/notifications/os/test", headers=launch_headers)
    finally:
        app.dependency_overrides.pop(get_os_notifier, None)

    assert response.status_code == 200
    assert response.json() == {"success": shown}
    assert len(notifier.calls) == 1

# endregion Test OS notification


_EMAIL = {
    "smtpHost": "smtp.example.com",
    "smtpPort": 465,
    "smtpSecurity": "ssl",
    "smtpUsername": "mailer",
    "smtpPassword": "super_secret_password",
    "senderEmail": "alerts@example.com",
}


def test_set_email_settings_never_exposes_password(client: TestClient, launch_headers: dict):
    response = client.put("/api/v1/settings/email", json=_EMAIL, headers=launch_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["isEmailConfigured"] is True
    assert body["hasSmtpPassword"] is True
    assert body["smtpHost"] == "smtp.example.com"
    assert body["smtpPort"] == 465
    assert body["smtpSecurity"] == "ssl"
    assert body["smtpUsername"] == "mailer"
    assert body["senderEmail"] == "alerts@example.com"
    assert "super_secret_password" not in response.text
    assert "smtpPassword" not in body


def test_omitting_password_keeps_existing_one(client: TestClient, launch_headers: dict):
    client.put("/api/v1/settings/email", json=_EMAIL, headers=launch_headers)
    response = client.put(
        "/api/v1/settings/email",
        json={**_EMAIL, "smtpPassword": None, "senderEmail": "b@example.com"},
        headers=launch_headers,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["hasSmtpPassword"] is True
    assert body["senderEmail"] == "b@example.com"


def test_empty_password_clears_it(client: TestClient, launch_headers: dict):
    client.put("/api/v1/settings/email", json=_EMAIL, headers=launch_headers)
    response = client.put(
        "/api/v1/settings/email", json={**_EMAIL, "smtpPassword": ""}, headers=launch_headers
    )
    assert response.status_code == 200
    assert response.json()["hasSmtpPassword"] is False


def test_email_is_not_configured_without_host_and_sender(client: TestClient, launch_headers: dict):
    response = client.put(
        "/api/v1/settings/email",
        json={"smtpHost": "smtp.example.com", "smtpPort": 587, "smtpSecurity": "starttls"},
        headers=launch_headers,
    )
    assert response.status_code == 200
    assert response.json()["isEmailConfigured"] is False


@pytest.mark.parametrize(
    "override",
    [{"smtpPort": 0}, {"smtpPort": 70000}, {"smtpSecurity": "plaintext"}],
)
def test_invalid_email_settings_return_422(client: TestClient, launch_headers: dict, override: dict):
    response = client.put(
        "/api/v1/settings/email", json={**_EMAIL, **override}, headers=launch_headers
    )
    assert response.status_code == 422


# region Test email

class _FakeEmailTestService(IEmailTestService):
    def __init__(self, result: EmailTestResult) -> None:
        self.result = result
        self.calls: list[tuple[EmailProviderSettings, str]] = []

    async def send_test(self, settings: EmailProviderSettings, recipient: str) -> EmailTestResult:
        self.calls.append((settings, recipient))
        return self.result


@pytest.fixture
def fake_email_test(client: TestClient):
    app = cast(FastAPI, client.app)
    fake = _FakeEmailTestService(EmailTestResult())
    app.dependency_overrides[get_email_test_service] = lambda: fake
    yield fake
    app.dependency_overrides.pop(get_email_test_service, None)


_TEST_EMAIL = {
    "smtpHost": "smtp.example.com",
    "smtpPort": 587,
    "smtpSecurity": "starttls",
    "smtpUsername": "mailer",
    "smtpPassword": "typed_password",
    "senderEmail": "alerts@example.com",
    "recipient": "me@example.com",
}


def test_send_test_email_reports_success_using_the_unsaved_form_values(
    client: TestClient, launch_headers: dict, fake_email_test: _FakeEmailTestService
):
    response = client.post("/api/v1/settings/email/test", json=_TEST_EMAIL, headers=launch_headers)

    assert response.status_code == 200
    assert response.json() == {"success": True, "errorCode": None, "detail": None}
    settings, recipient = fake_email_test.calls[0]
    assert (settings.smtp_host, settings.smtp_password, recipient) == (
        "smtp.example.com", "typed_password", "me@example.com",
    )
    # Testing must not persist anything.
    assert client.get("/api/v1/settings", headers=launch_headers).json()["isEmailConfigured"] is False


def test_send_test_email_falls_back_to_the_stored_password(
    client: TestClient, launch_headers: dict, fake_email_test: _FakeEmailTestService
):
    client.put("/api/v1/settings/email", json=_EMAIL, headers=launch_headers)

    client.post(
        "/api/v1/settings/email/test",
        json={**_TEST_EMAIL, "smtpPassword": None},
        headers=launch_headers,
    )

    assert fake_email_test.calls[0][0].smtp_password == "super_secret_password"


def test_send_test_email_returns_the_failure_reason(
    client: TestClient, launch_headers: dict, fake_email_test: _FakeEmailTestService
):
    fake_email_test.result = EmailTestResult(error_code="auth_failed", detail="535 bad credentials")

    response = client.post("/api/v1/settings/email/test", json=_TEST_EMAIL, headers=launch_headers)

    assert response.status_code == 200
    assert response.json() == {
        "success": False, "errorCode": "auth_failed", "detail": "535 bad credentials",
    }


@pytest.mark.parametrize(
    "override",
    [{"smtpHost": ""}, {"senderEmail": "not-an-email"}, {"recipient": "no at sign"}, {"smtpPort": 0}],
)
def test_send_test_email_validates_input(
    client: TestClient, launch_headers: dict, fake_email_test: _FakeEmailTestService, override: dict
):
    response = client.post(
        "/api/v1/settings/email/test", json={**_TEST_EMAIL, **override}, headers=launch_headers
    )

    assert response.status_code == 422
    assert fake_email_test.calls == []

# endregion Test email
