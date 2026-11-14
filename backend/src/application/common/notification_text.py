from __future__ import annotations

from src.application.dto.notification.responses import CredentialExpiryNotificationDTO, ProjectDownDTO

TEST_MESSAGE = ("Uptime test", "This is a test message from Uptime. Alerts will be delivered here.")

_MAX_LISTED_ENDPOINTS = 8
_MAX_ERROR_CHARS = 160
_MAX_BODY_CHARS = 1800


def channel_message(notification: ProjectDownDTO) -> tuple[str, str]:
    endpoints = notification.failed_endpoints
    lines: list[str] = []
    for endpoint in endpoints[:_MAX_LISTED_ENDPOINTS]:
        lines.append(f"• {endpoint.endpoint_name} ({endpoint.environment_name}) — {endpoint.status.value}")
        lines.append(f"  {endpoint.url}")
        if endpoint.error:
            lines.append(f"  {endpoint.error[:_MAX_ERROR_CHARS]}")
    if len(endpoints) > _MAX_LISTED_ENDPOINTS:
        lines.append(f"+{len(endpoints) - _MAX_LISTED_ENDPOINTS} more")
    return f"{notification.project_name} is down", "\n".join(lines)[:_MAX_BODY_CHARS]


def credential_expiry_message(notification: CredentialExpiryNotificationDTO) -> tuple[str, str]:
    items = notification.credentials
    lines: list[str] = []
    for item in items[:_MAX_LISTED_ENDPOINTS]:
        when = "has expired" if item.days_left == 0 else f"expires in {item.days_left} day(s)"
        lines.append(f"• {item.project_name} / {item.environment_name} — {item.name} ({item.kind.value}) {when}")
    if len(items) > _MAX_LISTED_ENDPOINTS:
        lines.append(f"+{len(items) - _MAX_LISTED_ENDPOINTS} more")
    noun = "credential needs" if len(items) == 1 else "credentials need"
    return f"{len(items)} {noun} attention", "\n".join(lines)[:_MAX_BODY_CHARS]
