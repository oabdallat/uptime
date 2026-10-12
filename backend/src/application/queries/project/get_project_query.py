from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from src.application.common.failure import Failure
from src.application.common.project_mapping import to_project_details_dto
from src.application.dto.project.responses import ProjectDetailsDTO
from src.domain.interfaces.i_project_repository import IProjectRepository
from src.i18n.keys import Keys


@dataclass(frozen=True)
class GetProjectQuery:
    project_id: UUID


class GetProjectQueryHandler:
    def __init__(self, project_repository: IProjectRepository) -> None:
        self._projects = project_repository

    async def handle(self, query: GetProjectQuery) -> ProjectDetailsDTO | Failure:
        project = await self._projects.get_with_monitoring(query.project_id)
        if project is None:
            return Failure.not_found(Keys.project.not_found)
        return to_project_details_dto(project)
