import asyncio
import json

import httpx

from src.application.common.app_configurations import (
    DiscordSettings,
    MatrixSettings,
    NtfySettings,
    SlackSettings,
    TelegramSettings,
)
from src.application.common.app_configurations.channel_settings import ChannelSettings
from src.infrastructure.services.monitoring.channel_sender import ChannelSender

_TOKEN = "123456:" + "A" * 30


def _send(
    settings: ChannelSettings, handler, title: str = "Shop is down", body: str = "• Health (Prod)"
):
    seen: list[httpx.Request] = []

    def record(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return handler(request)

    sender = ChannelSender(transport=httpx.MockTransport(record))
    return asyncio.run(sender.send(settings, title, body)), seen


def _ok(_: httpx.Request) -> httpx.Response:
    return httpx.Response(200, json={"ok": True})


def test_telegram_posts_to_the_bot_api():
    settings = TelegramSettings(enabled=True, bot_token=_TOKEN, chat_id="-100123")

    result, (request,) = _send(settings, _ok)

    assert result.success
    assert str(request.url) == f"https://api.telegram.org/bot{_TOKEN}/sendMessage"
    payload = json.loads(request.content)
    assert payload["chat_id"] == "-100123"
    assert payload["text"] == "Shop is down\n\n• Health (Prod)"
    assert request.headers["user-agent"].startswith("Uptime/")


def test_slack_escapes_markup_so_it_cannot_ping_everyone():
    settings = SlackSettings(enabled=True, webhook_url="https://hooks.slack.test/T/B/x")

    result, (request,) = _send(settings, lambda _: httpx.Response(200, text="ok"), body="<!channel> a&b")

    assert result.success
    assert json.loads(request.content)["text"] == "Shop is down\n\n&lt;!channel&gt; a&amp;b"


def test_discord_disables_mentions_and_stays_under_its_limit():
    settings = DiscordSettings(enabled=True, webhook_url="https://discord.test/api/webhooks/1/x")

    result, (request,) = _send(settings, lambda _: httpx.Response(204), body="x" * 5000)

    assert result.success
    payload = json.loads(request.content)
    assert payload["allowed_mentions"] == {"parse": []}
    assert len(payload["content"]) == 2000


def test_matrix_puts_an_m_text_event_with_the_bearer_token():
    settings = MatrixSettings(
        enabled=True, homeserver_url="https://matrix.test/", access_token="syt_secret", room_id="!abc:matrix.test"
    )

    result, (request,) = _send(settings, lambda _: httpx.Response(200, json={"event_id": "$1"}))

    assert result.success
    assert request.method == "PUT"
    assert request.url.path.startswith("/_matrix/client/v3/rooms/!abc:matrix.test/send/m.room.message/")
    assert request.headers["authorization"] == "Bearer syt_secret"
    assert json.loads(request.content)["msgtype"] == "m.text"


def test_ntfy_publishes_json_and_only_sends_a_token_when_set():
    open_topic = NtfySettings(enabled=True, server_url="https://ntfy.test/", topic="alerts")

    result, (request,) = _send(open_topic, _ok)

    assert result.success
    assert str(request.url) == "https://ntfy.test"
    assert json.loads(request.content)["topic"] == "alerts"
    assert "authorization" not in request.headers

    _, (protected,) = _send(NtfySettings(enabled=True, topic="alerts", access_token="tk_1"), _ok)
    assert protected.headers["authorization"] == "Bearer tk_1"
    assert str(protected.url) == "https://ntfy.sh"


def test_an_incomplete_channel_is_not_contacted():
    result, seen = _send(SlackSettings(enabled=True), _ok)

    assert result.error_code == "incomplete" and seen == []


def test_error_replies_are_classified_and_never_leak_the_secret():
    settings = TelegramSettings(enabled=True, bot_token=_TOKEN, chat_id="1")
    cases = {
        401: "auth_failed", 403: "auth_failed", 404: "not_found", 429: "rate_limited", 500: "rejected",
    }
    for status, code in cases.items():
        result, _ = _send(
            settings, lambda _: httpx.Response(status, json={"ok": False, "description": "chat not found"})
        )
        assert result.error_code == code
        assert result.detail == f"HTTP {status} — chat not found"
        assert _TOKEN not in (result.detail or "")


def test_network_errors_are_classified():
    settings = SlackSettings(enabled=True, webhook_url="https://hooks.slack.test/T/B/x")

    def timeout(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow", request=request)

    def refused(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=request)

    assert _send(settings, timeout)[0].error_code == "timeout"
    assert _send(settings, refused)[0].error_code == "connection_failed"
