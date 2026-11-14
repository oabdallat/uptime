from uuid import UUID

from sqlalchemy import Select, exists, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.domain.entities.aggregates.project.project import Project
from src.domain.entities.aggregates.project.project_errors import DuplicateEnvironmentNameError
from src.domain.entities.project_credential_errors import DuplicateCredentialNameError
from src.domain.entities.project_environment import ProjectEnvironment
from src.domain.entities.project_monitoring_profile import ProjectMonitoringProfile
from src.domain.interfaces.i_project_repository import ProjectCapability


class SQLProjectRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    # region Reads

    async def get_by_id(self, project_id: UUID) -> Project | None:
        result = await self._db.execute(
            select(Project).where(Project.id == project_id, Project.active_filter())
        )
        return result.scalar_one_or_none()

    async def get_with_monitoring(self, project_id: UUID) -> Project | None:
        result = await self._db.execute(
            select(Project)
            .options(
                selectinload(Project.monitoring).selectinload(
                    ProjectMonitoringProfile.environments
                )
            )
            .where(Project.id == project_id, Project.active_filter())
        )
        return result.scalar_one_or_none()

    async def exists_by_name(self, name: str, exclude_id: UUID | None = None) -> bool:
        stmt = select(exists().where(Project.name == name, Project.active_filter()))
        if exclude_id is not None:
            stmt = select(
                exists().where(Project.name == name, Project.id != exclude_id, Project.active_filter())
            )
        result = await self._db.execute(stmt)
        return bool(result.scalar())

    async def list_paginated(
        self, page_no: int, page_size: int, *, capability: ProjectCapability | None = None
    ) -> tuple[list[Project], int]:
        offset = (page_no - 1) * page_size
        base = _with_capability(select(Project).where(Project.active_filter()), capability)
        total = (
            await self._db.execute(select(func.count()).select_from(base.subquery()))
        ).scalar_one()
        result = await self._db.execute(
            base.options(selectinload(Project.monitoring))
            .order_by(Project.created_at.desc())
            .offset(offset)
            .limit(page_size)
        )
        items = list(result.scalars().all())
        return items, total

    async def list_with_monitoring(self) -> list[Project]:
        stmt = (
            select(Project)
            .options(
                selectinload(Project.monitoring).selectinload(
                    ProjectMonitoringProfile.environments
                )
            )
            .where(
                Project.active_filter(),
                Project.monitoring.has(),
            )
        )
        result = await self._db.execute(stmt)
        return list(result.scalars().all())

    async def environment_names(self, environment_ids: list[UUID]) -> dict[UUID, str]:
        if not environment_ids:
            return {}
        stmt = select(ProjectEnvironment.id, ProjectEnvironment.name).where(
            ProjectEnvironment.id.in_(environment_ids)
        )
        return {row[0]: row[1] for row in (await self._db.execute(stmt)).all()}

    async def count_active_monitoring(self) -> int:
        stmt = (
            select(func.count())
            .select_from(Project)
            .where(Project.active_filter(), Project.is_active.is_(True), Project.monitoring.has())
        )
        return (await self._db.execute(stmt)).scalar_one()

    # endregion Reads

    # region Writes

    async def save(self, project: Project) -> Project:
        self._db.add(project)
        try:
            await self._db.commit()
        except IntegrityError as exc:
            await self._db.rollback()
            message = str(exc.orig)
            if "UNIQUE constraint failed" not in message:
                raise
            if "project_environment_credentials" in message:
                raise DuplicateCredentialNameError("") from exc
            if "project_environments" in message:
                raise DuplicateEnvironmentNameError("") from exc
            raise
        return project

    # endregion Writes


def _with_capability(
    stmt: Select[tuple[Project]], capability: ProjectCapability | None
) -> Select[tuple[Project]]:
    if capability == "monitoring":
        return stmt.where(Project.monitoring.has())
    return stmt
