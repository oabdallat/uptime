from typing import Literal, Protocol
from uuid import UUID

from src.domain.entities.aggregates.project.project import Project

ProjectCapability = Literal["monitoring"]

class IProjectRepository(Protocol):
    async def save(self, project: Project) -> Project: ...

    async def get_by_id(self, project_id: UUID) -> Project | None: ...

    async def get_with_monitoring(self, project_id: UUID) -> Project | None: ...

    async def exists_by_name(self, name: str, exclude_id: UUID | None = None) -> bool: ...

    async def list_paginated(
        self, page_no: int, page_size: int, *, capability: ProjectCapability | None = None
    ) -> tuple[list[Project], int]: ...

    async def list_active_monitoring(self) -> list[Project]: ...
