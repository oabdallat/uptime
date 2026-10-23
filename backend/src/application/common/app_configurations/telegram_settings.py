from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar

@dataclass
class TelegramSettings:
    enabled: bool = False
    bot_token: str | None = None
    chat_id: str | None = None

    ENCRYPTED_FIELDS: ClassVar[frozenset[str]] = frozenset({"bot_token"})

    @property
    def is_configured(self) -> bool:
        return bool(self.bot_token and self.chat_id)
