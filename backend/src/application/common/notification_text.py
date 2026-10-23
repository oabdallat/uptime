from __future__ import annotations

from src.application.dto.notification.responses import ProjectDownDTO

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
