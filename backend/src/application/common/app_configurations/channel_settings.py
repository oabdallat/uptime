from __future__ import annotations

import re
from dataclasses import dataclass, fields
from typing import Protocol
from urllib.parse import urlsplit

from src.application.common.app_configurations.discord_settings import DiscordSettings
from src.application.common.app_configurations.matrix_settings import MatrixSettings
from src.application.common.app_configurations.ntfy_settings import NtfySettings
from src.application.common.app_configurations.slack_settings import SlackSettings
from src.application.common.app_configurations.telegram_settings import TelegramSettings
from src.application.common.typed_settings import SettingsDataclass
from src.domain.enums.notification_channel_enum import NotificationChannelEnum

class ChannelSettings(SettingsDataclass, Protocol):
    enabled: bool

    @property
    def is_configured(self) -> bool: ...


# region Registry


@dataclass(frozen=True)
class ChannelSpec:
    settings_type: type[ChannelSettings]
    fields: tuple[str, ...]
    secrets: frozenset[str]
    urls: dict[str, tuple[str, ...]]
    patterns: dict[str, re.Pattern[str]]


CHANNELS: dict[NotificationChannelEnum, ChannelSpec] = {
    NotificationChannelEnum.TELEGRAM: ChannelSpec(
        TelegramSettings, ("bot_token", "chat_id"), TelegramSettings.ENCRYPTED_FIELDS, {},
        {
            "bot_token": re.compile(r"^\d{3,20}:[A-Za-z0-9_-]{20,128}$"),
            "chat_id": re.compile(r"^(-?\d{1,20}|@[A-Za-z0-9_]{5,32})$"),
        },
    ),
    NotificationChannelEnum.SLACK: ChannelSpec(
        SlackSettings, ("webhook_url",), SlackSettings.ENCRYPTED_FIELDS,
        {"webhook_url": ("https",)}, {},
    ),
    NotificationChannelEnum.DISCORD: ChannelSpec(
        DiscordSettings, ("webhook_url",), DiscordSettings.ENCRYPTED_FIELDS,
        {"webhook_url": ("https",)}, {},
    ),
    NotificationChannelEnum.MATRIX: ChannelSpec(
        MatrixSettings, ("homeserver_url", "access_token", "room_id"), MatrixSettings.ENCRYPTED_FIELDS,
        {"homeserver_url": ("http", "https")},
        {"room_id": re.compile(r"^![^\s:]+(:[^\s]+)?$")},  # the room ID (newer rooms have no :server part), not an alias
    ),
    NotificationChannelEnum.NTFY: ChannelSpec(
        NtfySettings, ("server_url", "topic", "access_token"), NtfySettings.ENCRYPTED_FIELDS,
        {"server_url": ("http", "https")},
        {"topic": re.compile(r"^[A-Za-z0-9_-]{1,64}$")},
    ),
}

_MAX_FIELD_LENGTH = 2048


def check_channel_fields(kind: NotificationChannelEnum, values: dict[str, str | None]) -> dict[str, str | None]:
    spec = CHANNELS[kind]
    for name, value in values.items():
        if name not in spec.fields:
            raise ValueError(f"unknown field '{name}'")
        if value is None:
            if name not in spec.secrets:
                raise ValueError(f"'{name}' is required")
            continue
        if value == "":
            continue
        if len(value) > _MAX_FIELD_LENGTH or any(c.isspace() or ord(c) < 32 for c in value):
            raise ValueError(f"'{name}' is not valid")
        if name in spec.urls and not _is_url(value, spec.urls[name]):
            raise ValueError(f"'{name}' must be a {' or '.join(spec.urls[name])} URL")
        if name in spec.patterns and spec.patterns[name].match(value) is None:
            raise ValueError(f"'{name}' is not valid")
    return values


def _is_url(value: str, schemes: tuple[str, ...]) -> bool:
    try:
        parts = urlsplit(value)
        return parts.scheme in schemes and bool(parts.hostname) and not parts.username
    except ValueError:
        return False


# endregion Registry

# region Mapping


def public_values(kind: NotificationChannelEnum, settings: ChannelSettings) -> dict[str, str]:
    spec = CHANNELS[kind]
    return {
        name: getattr(settings, name) or ""
        for name in spec.fields
        if name not in spec.secrets
    }


def secrets_set(kind: NotificationChannelEnum, settings: ChannelSettings) -> list[str]:
    spec = CHANNELS[kind]
    return [name for name in spec.fields if name in spec.secrets and getattr(settings, name)]


def merge_channel_settings(
    kind: NotificationChannelEnum, stored: ChannelSettings, enabled: bool, values: dict[str, str | None]
) -> ChannelSettings:
    spec = CHANNELS[kind]
    merged: dict[str, object] = {"enabled": enabled}
    for field in fields(spec.settings_type):
        if field.name == "enabled":
            continue
        value = values.get(field.name)
        if field.name in spec.secrets and value is None:
            merged[field.name] = getattr(stored, field.name)
        else:
            merged[field.name] = value or None
    return spec.settings_type(**merged)


# endregion Mapping
