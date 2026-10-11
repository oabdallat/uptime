from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ConfigurationSetting:
    name: str
    value: str
    is_encrypted: bool = False
