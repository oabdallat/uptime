from __future__ import annotations

from uuid import UUID

from sqlalchemy import Boolean, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, declared_attr, mapped_column

from src.domain.common.base import Base


class AppConfigurationValue(Base):
    @declared_attr.directive
    def __tablename__(cls) -> str:
        return "app_configuration_values"

    app_configuration_id: Mapped[UUID] = mapped_column(
        ForeignKey("app_configurations.id", ondelete="CASCADE"), primary_key=True
    )
    name: Mapped[str] = mapped_column(String(200), primary_key=True)
    value: Mapped[str] = mapped_column(Text, nullable=False)
    is_encrypted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
