from __future__ import annotations

from typing import Self
from uuid import UUID, uuid4

from sqlalchemy import String, Uuid
from sqlalchemy.orm import Mapped, declared_attr, mapped_column

from src.domain.common.base import Base
from src.domain.common.base_aggregate import TimestampMixin


class AppUser(Base, TimestampMixin):
    """Someone who can sign in to a hosted server. Today there is one (the admin); the table allows more."""

    @declared_attr.directive
    def __tablename__(cls) -> str:
        return "app_users"

    # region Columns

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    username: Mapped[str] = mapped_column(String(254), nullable=False, unique=True, index=True)  # lowercase; may be an email
    password_hash: Mapped[str] = mapped_column(String, nullable=False)

    # endregion Columns

    # region Factory

    @classmethod
    def create(cls, *, username: str, password_hash: str) -> Self:
        return cls(username=normalize_username(username), password_hash=password_hash)

    # endregion Factory


def normalize_username(username: str) -> str:
    return username.strip().lower()
