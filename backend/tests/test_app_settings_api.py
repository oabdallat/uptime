from typing import cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.api.dependencies import get_channel_sender, get_email_test_service
from src.application.common.app_configurations import ChannelSettings, TelegramSettings
from src.application.interfaces.i_channel_sender import ChannelSendResult, IChannelSender
from src.application.common.app_configurations.email_provider_settings import EmailProviderSettings
from src.application.interfaces.i_email_test_service import EmailTestResult, IEmailTestService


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
    [{"renotifyAfterHours": 0}, {"renotifyAfterHours": 721}, {"emailRecipients": ["not-an-address"]},
     {"emailRecipients": ["a@b.com\r\nBcc: x@y.com"]}],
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
    [{"smtpPort": 0}, {"smtpPort": 70000}, {"smtpSecurity": "plaintext"},
     {"senderEmail": "a@b.com\r\nBcc: x@y.com"}, {"senderEmail": "no-at-sign"}],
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


# region Chat and push channels

_TELEGRAM_TOKEN = "123456:" + "A" * 30


def _channel(settings: dict, kind: str) -> dict:
    return next(c for c in settings["channels"] if c["kind"] == kind)


def _save_channel(client: TestClient, headers: dict, kind: str, enabled: bool, fields: dict):
    return client.put(
        "/api/v1/settings/channels", json={"kind": kind, "enabled": enabled, "fields": fields}, headers=headers
    )


def test_every_channel_is_listed_and_off_by_default(client: TestClient, launch_headers: dict):
    body = client.get("/api/v1/settings", headers=launch_headers).json()

    assert [c["kind"] for c in body["channels"]] == ["telegram", "slack", "discord", "matrix", "ntfy"]
    assert not any(c["enabled"] or c["isConfigured"] for c in body["channels"])
    assert _channel(body, "ntfy")["fields"]["serverUrl"] == "https://ntfy.sh"


def test_channel_secrets_are_never_returned_and_can_be_kept_or_cleared(
    client: TestClient, launch_headers: dict
):
    fields = {"botToken": _TELEGRAM_TOKEN, "chatId": "-100123"}
    saved = _save_channel(client, launch_headers, "telegram", True, fields)

    assert saved.status_code == 200
    telegram = _channel(saved.json(), "telegram")
    assert telegram["enabled"] and telegram["isConfigured"]
    assert telegram["fields"] == {"chatId": "-100123"}
    assert telegram["secretsSet"] == ["botToken"]
    assert _TELEGRAM_TOKEN not in saved.text

    kept = _save_channel(client, launch_headers, "telegram", True, {"chatId": "42"}).json()
    assert _channel(kept, "telegram")["secretsSet"] == ["botToken"]
    assert _channel(kept, "telegram")["fields"] == {"chatId": "42"}

    cleared = _save_channel(client, launch_headers, "telegram", False, {"botToken": "", "chatId": "42"}).json()
    assert _channel(cleared, "telegram")["secretsSet"] == []
    assert not _channel(cleared, "telegram")["isConfigured"]


def test_a_channel_cannot_be_enabled_until_it_is_complete(client: TestClient, launch_headers: dict):
    response = _save_channel(client, launch_headers, "matrix", True, {"homeserverUrl": "https://matrix.test"})

    assert response.status_code == 400
    assert response.json()["message_code"] == "settings.channel_incomplete"


def test_saving_one_channel_leaves_the_others_alone(client: TestClient, launch_headers: dict):
    _save_channel(client, launch_headers, "slack", True, {"webhookUrl": "https://hooks.slack.test/T/B/x"})
    body = _save_channel(client, launch_headers, "ntfy", True, {"serverUrl": "https://ntfy.sh", "topic": "up"}).json()

    assert _channel(body, "slack")["enabled"] and _channel(body, "ntfy")["enabled"]
    assert not _channel(body, "discord")["enabled"]


@pytest.mark.parametrize(
    ("kind", "fields"),
    [
        ("slack", {"webhookUrl": "http://hooks.slack.test/x"}),  # webhooks must be https
        ("discord", {"webhookUrl": "not a url"}),
        ("telegram", {"botToken": "nope", "chatId": "1"}),
        ("telegram", {"botToken": _TELEGRAM_TOKEN, "chatId": "two words"}),
        ("matrix", {"homeserverUrl": "ftp://matrix.test", "roomId": "!a:b"}),
        ("matrix", {"homeserverUrl": "https://matrix.test", "roomId": "#alias:matrix.test"}),
        ("ntfy", {"serverUrl": "https://ntfy.sh", "topic": "bad topic!"}),
        ("ntfy", {"serverUrl": "https://user:pw@ntfy.sh", "topic": "ok"}),
        ("slack", {"unknown": "x"}),
        ("slack", {"webhookUrl": "https://h.test/" + "x" * 3000}),
    ],
)
def test_invalid_channel_fields_return_422(client: TestClient, launch_headers: dict, kind: str, fields: dict):
    assert _save_channel(client, launch_headers, kind, False, fields).status_code == 422


def test_matrix_accepts_room_ids_with_and_without_a_server_part(client: TestClient, launch_headers: dict):
    for room_id in ("!Qgx8auikGm5zstXa9_tdepkUJ9iBKLtvL1uNuCMXPzI", "!abc:matrix.org"):
        fields = {"homeserverUrl": "https://matrix.org", "accessToken": "syt_x", "roomId": room_id}
        assert _save_channel(client, launch_headers, "matrix", True, fields).status_code == 200


def test_unknown_channel_kind_returns_422(client: TestClient, launch_headers: dict):
    assert _save_channel(client, launch_headers, "sms", False, {}).status_code == 422


class _FakeChannelSender(IChannelSender):
    def __init__(self) -> None:
        self.result = ChannelSendResult()
        self.calls: list[ChannelSettings] = []

    async def send(self, settings: ChannelSettings, title: str, body: str) -> ChannelSendResult:
        self.calls.append(settings)
        return self.result


@pytest.fixture
def fake_sender(client: TestClient):
    app = cast(FastAPI, client.app)
    fake = _FakeChannelSender()
    app.dependency_overrides[get_channel_sender] = lambda: fake
    yield fake
    app.dependency_overrides.pop(get_channel_sender, None)


def test_channel_test_uses_the_unsaved_values_and_falls_back_to_the_stored_secret(
    client: TestClient, launch_headers: dict, fake_sender: _FakeChannelSender
):
    _save_channel(client, launch_headers, "telegram", True, {"botToken": _TELEGRAM_TOKEN, "chatId": "1"})

    response = client.post(
        "/api/v1/settings/channels/test",
        json={"kind": "telegram", "fields": {"chatId": "99"}},
        headers=launch_headers,
    )

    assert response.status_code == 200
    assert response.json() == {"success": True, "errorCode": None, "detail": None}
    tested = cast(TelegramSettings, fake_sender.calls[0])
    assert (tested.bot_token, tested.chat_id) == (_TELEGRAM_TOKEN, "99")
    stored = client.get("/api/v1/settings", headers=launch_headers).json()
    assert _channel(stored, "telegram")["fields"] == {"chatId": "1"}  # the test saved nothing


def test_channel_test_reports_the_failure(
    client: TestClient, launch_headers: dict, fake_sender: _FakeChannelSender
):
    fake_sender.result = ChannelSendResult(error_code="auth_failed", detail="HTTP 401")

    response = client.post(
        "/api/v1/settings/channels/test",
        json={"kind": "slack", "fields": {"webhookUrl": "https://hooks.slack.test/T/B/x"}},
        headers=launch_headers,
    )

    assert response.json() == {"success": False, "errorCode": "auth_failed", "detail": "HTTP 401"}


# endregion Chat and push channels
