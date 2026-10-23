from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import quote

import httpx

from src.application.common.app_configurations import (
    ChannelSettings,
    DiscordSettings,
    MatrixSettings,
    NtfySettings,
    SlackSettings,
    TelegramSettings,
)
from src.application.interfaces.i_channel_sender import ChannelErrorCode, ChannelSendResult, IChannelSender
from src.infrastructure.services.monitoring.http_client import create_http_client, is_certificate_error
from src.shared.logger import logger

_TIMEOUT_SECONDS = 10.0
_DETAIL_MAX_CHARS = 200
_DISCORD_MAX_CHARS = 2000
_NTFY_PRIORITY_HIGH = 4


@dataclass(frozen=True)
class _Request:
    method: str
    url: str
    json: dict[str, Any]
    headers: dict[str, str] = field(default_factory=dict)


class ChannelSender(IChannelSender):
    def __init__(self, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self._transport = transport

    async def send(self, settings: ChannelSettings, title: str, body: str) -> ChannelSendResult:
        channel = type(settings).__name__.removesuffix("Settings").lower()
        if not settings.is_configured:
            return ChannelSendResult(error_code="incomplete")
        request = _build(settings, title, body)
        try:
            async with create_http_client(timeout=_TIMEOUT_SECONDS, transport=self._transport) as client:
                response = await client.request(
                    request.method, request.url, json=request.json, headers=request.headers
                )
        except httpx.TimeoutException:
            return _failed(channel, "timeout")
        except httpx.RequestError as exc:
            return _failed(channel, "tls_failed" if is_certificate_error(exc) else "connection_failed")

        if response.is_success:
            logger.info("{channel} notification sent", channel=channel)
            return ChannelSendResult()
        return _failed(channel, _classify(response.status_code), f"HTTP {response.status_code}", response)


# region Requests


def _build(settings: ChannelSettings, title: str, body: str) -> _Request:
    text = f"{title}\n\n{body}"
    if isinstance(settings, TelegramSettings):
        return _Request(
            "POST",
            f"https://api.telegram.org/bot{settings.bot_token}/sendMessage",
            {"chat_id": settings.chat_id, "text": text, "disable_web_page_preview": True},
        )
    if isinstance(settings, SlackSettings):
        escaped = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        return _Request("POST", settings.webhook_url or "", {"text": escaped})
    if isinstance(settings, DiscordSettings):
        return _Request(
            "POST",
            settings.webhook_url or "",
            {"content": text[:_DISCORD_MAX_CHARS], "allowed_mentions": {"parse": []}},
        )
    if isinstance(settings, MatrixSettings):
        room = quote(settings.room_id or "", safe="")
        return _Request(
            "PUT",
            f"{(settings.homeserver_url or '').rstrip('/')}/_matrix/client/v3/rooms/{room}"
            f"/send/m.room.message/{uuid.uuid4().hex}",
            {"msgtype": "m.text", "body": text},
            {"Authorization": f"Bearer {settings.access_token}"},
        )
    if isinstance(settings, NtfySettings):
        headers = {"Authorization": f"Bearer {settings.access_token}"} if settings.access_token else {}
        return _Request(
            "POST",
            (settings.server_url or "").rstrip("/"),
            {
                "topic": settings.topic, "title": title, "message": body,
                "priority": _NTFY_PRIORITY_HIGH, "tags": ["rotating_light"],
            },
            headers,
        )
    raise TypeError(f"unsupported channel settings: {type(settings).__name__}")


# endregion Requests

# region Results


def _classify(status: int) -> ChannelErrorCode:
    if status in (401, 403):
        return "auth_failed"
    if status == 404:
        return "not_found"
    if status == 429:
        return "rate_limited"
    return "rejected"


def _failed(
    channel: str, code: ChannelErrorCode, status: str | None = None, response: httpx.Response | None = None
) -> ChannelSendResult:
    logger.warning("{channel} notification failed ({code} {status})", channel=channel, code=code, status=status or "")
    reason = _reason(response) if response is not None else None
    detail = " — ".join(part for part in (status, reason) if part)
    return ChannelSendResult(error_code=code, detail=detail or None)


def _reason(response: httpx.Response) -> str | None:
    try:
        data = response.json()
    except ValueError:
        data = None
    if isinstance(data, dict):
        for key in ("description", "error", "message", "errcode"):
            if isinstance(data.get(key), str):
                return data[key][:_DETAIL_MAX_CHARS]
        return None
    return response.text.strip()[:_DETAIL_MAX_CHARS] or None


# endregion Results
