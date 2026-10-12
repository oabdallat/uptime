from __future__ import annotations

from typing import Any

REFRESH_TOKEN_PLACEHOLDER = "{{refreshToken}}"


def resolve_json_path(payload: Any, path: str) -> Any | None:
    current = payload
    for segment in path.split("."):
        if not isinstance(current, dict) or segment not in current:
            return None
        current = current[segment]
    return current


def substitute_refresh_token(value: str, refresh_token: str) -> str:
    return value.replace(REFRESH_TOKEN_PLACEHOLDER, refresh_token)
