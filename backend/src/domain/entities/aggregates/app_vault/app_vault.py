from __future__ import annotations

from typing import Literal, Self

from sqlalchemy import Boolean, Integer, LargeBinary, String, false
from sqlalchemy.orm import Mapped, declared_attr, mapped_column

from src.domain.entities.aggregates.app_vault.app_vault_errors import (
    VaultAlreadyProtectedError,
    VaultNotProtectedError,
)
from src.domain.common.base import Base
from src.domain.common.base_aggregate import TimestampMixin

SINGLETON_ID = 1

UnlockMethod = Literal["none", "password", "windows"]


class AppVault(Base, TimestampMixin):
    @declared_attr.directive
    def __tablename__(cls) -> str:
        return "app_vault"

    # region Columns

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=SINGLETON_ID)

    is_protected: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    wrapped_dek: Mapped[str] = mapped_column(String, nullable=False)
    key_check: Mapped[str] = mapped_column(String, nullable=False)
    windows_lock: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )

    kdf_salt: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    kdf_time_cost: Mapped[int | None] = mapped_column(Integer, nullable=True)
    kdf_memory_cost_kib: Mapped[int | None] = mapped_column(Integer, nullable=True)
    kdf_parallelism: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # endregion Columns

    # region Factory

    @classmethod
    def create_unprotected(cls, *, wrapped_dek: str, key_check: str) -> Self:
        return cls(
            id=SINGLETON_ID,
            is_protected=False,
            wrapped_dek=wrapped_dek,
            key_check=key_check,
        )

    # endregion Factory

    # region Behaviour

    @property
    def unlock_method(self) -> UnlockMethod:
        if self.is_protected:
            return "password"
        return "windows" if self.windows_lock else "none"

    @property
    def requires_unlock(self) -> bool:
        return self.unlock_method != "none"

    def enable_windows_lock(self) -> None:
        if self.is_protected:
            raise VaultAlreadyProtectedError()
        self.windows_lock = True

    def disable_windows_lock(self) -> None:
        if not self.windows_lock:
            raise VaultNotProtectedError()
        self.windows_lock = False

    def setup_password(
        self,
        *,
        wrapped_dek: str,
        key_check: str,
        kdf_salt: bytes,
        time_cost: int,
        memory_cost_kib: int,
        parallelism: int,
    ) -> None:
        if self.requires_unlock:
            raise VaultAlreadyProtectedError()
        self._apply_protection(
            wrapped_dek=wrapped_dek,
            key_check=key_check,
            kdf_salt=kdf_salt,
            time_cost=time_cost,
            memory_cost_kib=memory_cost_kib,
            parallelism=parallelism,
        )

    def change_password(
        self,
        *,
        wrapped_dek: str,
        key_check: str,
        kdf_salt: bytes,
        time_cost: int,
        memory_cost_kib: int,
        parallelism: int,
    ) -> None:
        if not self.is_protected:
            raise VaultNotProtectedError()
        self._apply_protection(
            wrapped_dek=wrapped_dek,
            key_check=key_check,
            kdf_salt=kdf_salt,
            time_cost=time_cost,
            memory_cost_kib=memory_cost_kib,
            parallelism=parallelism,
        )

    def remove_password(self, *, wrapped_dek: str, key_check: str) -> None:
        if not self.is_protected:
            raise VaultNotProtectedError()
        self.is_protected = False
        self.wrapped_dek = wrapped_dek
        self.key_check = key_check
        self.kdf_salt = None
        self.kdf_time_cost = None
        self.kdf_memory_cost_kib = None
        self.kdf_parallelism = None

    def rekey_unprotected(self, *, wrapped_dek: str, key_check: str) -> None:
        if self.is_protected:
            raise VaultAlreadyProtectedError()
        self.wrapped_dek = wrapped_dek
        self.key_check = key_check

    def _apply_protection(
        self,
        *,
        wrapped_dek: str,
        key_check: str,
        kdf_salt: bytes,
        time_cost: int,
        memory_cost_kib: int,
        parallelism: int,
    ) -> None:
        self.is_protected = True
        self.wrapped_dek = wrapped_dek
        self.key_check = key_check
        self.kdf_salt = kdf_salt
        self.kdf_time_cost = time_cost
        self.kdf_memory_cost_kib = memory_cost_kib
        self.kdf_parallelism = parallelism

    # endregion Behaviour

    def __repr__(self) -> str:
        return f"<AppVault(unlock_method={self.unlock_method})>"
