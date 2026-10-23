from __future__ import annotations

from typing import Any

from src.domain.enums.auth_type_enum import AuthTypeEnum

OAUTH2_PASSWORD_GRANT = "password"

SECRET_FIELDS: dict[AuthTypeEnum, frozenset[str]] = {
    AuthTypeEnum.BASIC: frozenset({"password"}),
    AuthTypeEnum.BEARER: frozenset({"token"}),
    AuthTypeEnum.API_KEY: frozenset({"value"}),
    AuthTypeEnum.OAUTH2: frozenset({"client_secret", "password"}),
}


class MissingAuthSecretError(Exception):
    def __init__(self, field: str) -> None:
        super().__init__(f"Auth secret '{field}' is required.")
        self.field = field


class InvalidEndpointAuthError(Exception):
    def __init__(self, reason: str) -> None:
        super().__init__(f"Invalid endpoint auth: {reason}")


def required_secrets(auth_type: AuthTypeEnum, config: dict[str, Any]) -> frozenset[str]:
    if auth_type is AuthTypeEnum.BASIC:
        return frozenset({"password"})
    if auth_type is AuthTypeEnum.BEARER:
        return frozenset({"token"})
    if auth_type is AuthTypeEnum.API_KEY:
        return frozenset({"value"})
    if auth_type is AuthTypeEnum.OAUTH2 and config.get("grant_type") == OAUTH2_PASSWORD_GRANT:
        return frozenset({"password"})
    return frozenset()


def merge_auth_config(
    old_type: AuthTypeEnum,
    old_config: dict[str, Any],
    new_type: AuthTypeEnum,
    new_config: dict[str, Any],
) -> dict[str, Any]:
    secrets = SECRET_FIELDS.get(new_type, frozenset())
    merged = {k: v for k, v in new_config.items() if k not in secrets}
    for key in secrets:
        value = new_config.get(key)
        if value is None and old_type is new_type:
            value = old_config.get(key)
        if value:
            merged[key] = value

    for key in required_secrets(new_type, merged):
        if not merged.get(key):
            raise MissingAuthSecretError(key)
    return merged


def public_view(auth_type: AuthTypeEnum, config: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    secrets = SECRET_FIELDS.get(auth_type, frozenset())
    visible = {k: v for k, v in config.items() if k not in secrets}
    return visible, sorted(k for k in secrets if config.get(k))
