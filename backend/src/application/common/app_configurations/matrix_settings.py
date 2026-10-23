from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar

@dataclass
class MatrixSettings:
    enabled: bool = False
    homeserver_url: str | None = None
    access_token: str | None = None
    room_id: str | None = None

    ENCRYPTED_FIELDS: ClassVar[frozenset[str]] = frozenset({"access_token"})

    @property
    def is_configured(self) -> bool:
        return bool(self.homeserver_url and self.access_token and self.room_id)
