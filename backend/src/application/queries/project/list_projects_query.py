from __future__ import annotations

from dataclasses import dataclass

from src.application.common.project_mapping import to_project_list_item_dto
from src.application.dto.paged_response_dto import PagedResponseDTO
from src.application.dto.project.responses import ProjectListItemDTO
from src.domain.interfaces.i_endpoint_repository import IEndpointRepository
from src.domain.interfaces.i_project_repository import IProjectRepository, ProjectCapability


@dataclass(frozen=True)
class ListProjectsQuery:
    page_no: int = 1
    page_size: int = 20
    capability: ProjectCapability | None = None


class ListProjectsQueryHandler:
    def __init__(
        self,
        project_repository: IProjectRepository,
        endpoint_repository: IEndpointRepository,
    ) -> None:
        self._projects = project_repository
        self._endpoints = endpoint_repository

    async def handle(self, query: ListProjectsQuery) -> PagedResponseDTO[ProjectListItemDTO]:
        projects, total = await self._projects.list_paginated(
            query.page_no, query.page_size, capability=query.capability
        )
        endpoint_counts = await self._endpoints.count_by_project_ids(
            [project.id for project in projects]
        )
        return PagedResponseDTO(
            data=[
                to_project_list_item_dto(
                    project, endpoint_count=endpoint_counts.get(project.id, 0)
                )
                for project in projects
            ],
            total_count=total,
            page_no=query.page_no,
            page_size=query.page_size,
        )
