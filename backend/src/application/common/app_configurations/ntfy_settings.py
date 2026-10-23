from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar

DEFAULT_NTFY_SERVER = "https://ntfy.sh"


@dataclass
class NtfySettings:
    enabled: bool = False
    server_url: str | None = DEFAULT_NTFY_SERVER
    topic: str | None = None
    access_token: str | None = None  # only for protected topics

    ENCRYPTED_FIELDS: ClassVar[frozenset[str]] = frozenset({"access_token"})

    @property
    def is_configured(self) -> bool:
        return bool(self.server_url and self.topic)
