from __future__ import annotations

from typing import TYPE_CHECKING, Any, Self
from uuid import UUID, uuid4

from sqlalchemy import ForeignKey, Uuid
from sqlalchemy.orm import Mapped, declared_attr, mapped_column, relationship

from src.domain.entities.project_environment import ProjectEnvironment
from src.domain.entities.aggregates.project.project_errors import (
    DuplicateEnvironmentNameError,
    EnvironmentNotFoundError,
)
from src.domain.common.base import Base
from src.domain.common.base_aggregate import TimestampMixin

if TYPE_CHECKING:
    from src.domain.entities.aggregates.project.project import Project


class ProjectMonitoringProfile(Base, TimestampMixin):
    @declared_attr.directive
    def __tablename__(cls) -> str:
        return "project_monitoring_profiles"

    # region Columns

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False, unique=True, index=True,
    )

    project: Mapped["Project"] = relationship("Project", back_populates="monitoring")
    environments: Mapped[list[ProjectEnvironment]] = relationship(
        "ProjectEnvironment", back_populates="monitoring_profile",
        cascade="all, delete-orphan", order_by="ProjectEnvironment.sort_order",
        lazy="selectin", foreign_keys="ProjectEnvironment.monitoring_profile_id",
    )

    # endregion Columns

    # region Factory

    @classmethod
    def create(cls) -> Self:
        return cls(id=uuid4())

    # endregion Factory

    # region Behaviour — environments

    def add_environment(self, environment: ProjectEnvironment) -> None:
        if any(e.name == environment.name for e in self.environments):
            raise DuplicateEnvironmentNameError(environment.name)
        if environment.is_default:
            self._clear_default()
        self.environments.append(environment)

    def update_environment(self, environment_id: UUID, **changes: Any) -> ProjectEnvironment:
        environment = self._find_environment(environment_id)
        new_name = changes.get("name", environment.name)
        if new_name != environment.name and any(e.name == new_name for e in self.environments):
            raise DuplicateEnvironmentNameError(new_name)
        if changes.get("is_default"):
            self._clear_default()
        environment.update_details(**changes)
        return environment

    def remove_environment(self, environment_id: UUID) -> None:
        environment = self._find_environment(environment_id)
        self.environments.remove(environment)

    def _find_environment(self, environment_id: UUID) -> ProjectEnvironment:
        environment = next((e for e in self.environments if e.id == environment_id), None)
        if environment is None:
            raise EnvironmentNotFoundError(str(environment_id))
        return environment

    def _clear_default(self) -> None:
        for existing in self.environments:
            existing.is_default = False

    # endregion Behaviour — environments

    def __repr__(self) -> str:
        return f"<ProjectMonitoringProfile(project_id={self.project_id})>"
