from __future__ import annotations

from typing import Any

from sqlalchemy import JSON, Enum as SAEnum, String
from sqlalchemy.orm import Mapped, declarative_mixin, mapped_column

from src.domain.common.auth_config import merge_auth_config
from src.domain.common.encrypted_types import seal, unseal
from src.domain.enums.auth_type_enum import AuthTypeEnum


@declarative_mixin
class AuthHolderMixin:
    auth_type: Mapped[AuthTypeEnum] = mapped_column(
        SAEnum(AuthTypeEnum, native_enum=False),
        nullable=False,
        default=AuthTypeEnum.NONE,
        server_default=AuthTypeEnum.NONE.name,
    )
    _auth_config: Mapped[Any | None] = mapped_column("auth_config", JSON, nullable=True)
    cached_access_token_encrypted: Mapped[str | None] = mapped_column(String, nullable=True)
    cached_refresh_token_encrypted: Mapped[str | None] = mapped_column(String, nullable=True)

    @property
    def auth_config(self) -> dict[str, Any]:
        return unseal(self._auth_config) or {}

    def set_auth(self, auth_type: AuthTypeEnum, config: dict[str, Any]) -> None:
        merged = merge_auth_config(self.auth_type or AuthTypeEnum.NONE, self.auth_config, auth_type, config)
        if auth_type is self.auth_type and merged == self.auth_config:
            return
        self.auth_type = auth_type
        self._auth_config = seal(merged, encrypt=True) if merged else None
        self.clear_cached_credentials()

    def cache_credentials(
        self, *, access_token_encrypted: str, refresh_token_encrypted: str | None
    ) -> None:
        self.cached_access_token_encrypted = access_token_encrypted
        self.cached_refresh_token_encrypted = refresh_token_encrypted

    def clear_cached_credentials(self) -> None:
        self.cached_access_token_encrypted = None
        self.cached_refresh_token_encrypted = None
