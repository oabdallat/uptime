from __future__ import annotations

from typing import Self
from uuid import UUID, uuid4

from sqlalchemy import String, Uuid
from sqlalchemy.orm import Mapped, declared_attr, mapped_column, relationship

from src.domain.entities.app_configuration_value import AppConfigurationValue
from src.domain.entities.configuration_setting import ConfigurationSetting
from src.domain.common.base import Base
from src.domain.common.base_aggregate import TimestampMixin


class AppConfiguration(Base, TimestampMixin):
    @declared_attr.directive
    def __tablename__(cls) -> str:
        return "app_configurations"

    # region Columns

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    group_name: Mapped[str] = mapped_column(String(100), nullable=False, unique=True, index=True)

    values: Mapped[list[AppConfigurationValue]] = relationship(
        "AppConfigurationValue", lazy="selectin", cascade="all, delete-orphan"
    )

    # endregion Columns

    # region Factory

    @classmethod
    def create(cls, *, group_name: str, settings: list[ConfigurationSetting]) -> Self:
        aggregate = cls(group_name=group_name, values=[])
        aggregate.replace_values(settings)
        return aggregate

    # endregion Factory

    # region Behaviour

    def replace_values(self, settings: list[ConfigurationSetting]) -> None:
        new_by_name = {s.name: s for s in settings}
        existing_by_name = {v.name: v for v in self.values}

        for name, existing in existing_by_name.items():
            if name not in new_by_name:
                self.values.remove(existing)

        for name, setting in new_by_name.items():
            existing = existing_by_name.get(name)
            if existing is None:
                self.values.append(
                    AppConfigurationValue(
                        name=setting.name, value=setting.value, is_encrypted=setting.is_encrypted
                    )
                )
            elif existing.value != setting.value or existing.is_encrypted != setting.is_encrypted:
                existing.value = setting.value
                existing.is_encrypted = setting.is_encrypted

    # endregion Behaviour

    def __repr__(self) -> str:
        return f"<AppConfiguration(id={self.id}, group_name='{self.group_name}')>"
