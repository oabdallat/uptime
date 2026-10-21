from __future__ import annotations

from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Self

from sqlalchemy import Boolean, String
from sqlalchemy.orm import Mapped, declared_attr, mapped_column, relationship

from src.domain.common.base_aggregate import BaseAggregate
from src.domain.common.base_pk import UUIDPK
from src.domain.common.utc_datetime import UTCDateTime

from src.domain.entities.aggregates.project.project_errors import MonitoringAlreadyEnabledError

if TYPE_CHECKING:
    from src.domain.entities.project_monitoring_profile import ProjectMonitoringProfile


class Project(UUIDPK, BaseAggregate):
    @declared_attr.directive
    def __tablename__(cls) -> str:
        return "projects"

    # region Columns

    name: Mapped[str] = mapped_column(String(128), nullable=False, unique=True, index=True)
    description: Mapped[str | None] = mapped_column(String(512), nullable=True)
    icon: Mapped[str | None] = mapped_column(String(64), nullable=True)

    color: Mapped[str | None] = mapped_column(String(16), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    last_notified_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)

    monitoring: Mapped["ProjectMonitoringProfile | None"] = relationship(
        "ProjectMonitoringProfile", back_populates="project", uselist=False,
        cascade="all, delete-orphan", lazy="selectin",
    )

    # endregion Columns

    # region Factory

    @classmethod
    def create(
        cls,
        *,
        name: str,
        description: str | None = None,
        icon: str | None = None,
        color: str | None = None,
    ) -> Self:
        return cls(
            name=name, description=description, icon=icon, color=color, is_active=True,
            monitoring=None,
        )

    # endregion Factory

    # region Behaviour — identity

    def update_details(
        self, *, name: str, description: str | None, icon: str | None, color: str | None
    ) -> None:
        self.name = name
        self.description = description
        self.icon = icon
        self.color = color

    def activate(self) -> None:
        self.is_active = True

    def deactivate(self) -> None:
        self.is_active = False

    # endregion Behaviour — identity

    # region Behaviour — capabilities

    @property
    def has_monitoring(self) -> bool:
        return self.monitoring is not None

    def enable_monitoring(self, profile: "ProjectMonitoringProfile") -> None:
        if self.monitoring is not None:
            raise MonitoringAlreadyEnabledError(str(self.id))
        self.monitoring = profile

    def disable_monitoring(self) -> None:
        self.monitoring = None

    # endregion Behaviour — capabilities

    # region Behaviour — notifications

    def is_notification_due(self, now: datetime, cooldown: timedelta) -> bool:
        return self.last_notified_at is None or now - self.last_notified_at >= cooldown

    def mark_notified(self, at: datetime) -> None:
        self.last_notified_at = at

    def clear_notified(self) -> None:
        self.last_notified_at = None

    # endregion Behaviour — notifications

    def __repr__(self) -> str:
        return f"<Project(id={self.id}, name='{self.name}')>"
