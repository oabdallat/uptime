from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar

@dataclass
class DiscordSettings:
    enabled: bool = False
    webhook_url: str | None = None

    ENCRYPTED_FIELDS: ClassVar[frozenset[str]] = frozenset({"webhook_url"})

    @property
    def is_configured(self) -> bool:
        return bool(self.webhook_url)
