from typing import Protocol

from src.domain.entities.aggregates.cron_job.cron_job import CronJob
from src.domain.entities.aggregates.endpoint.endpoint import Endpoint
from src.domain.entities.aggregates.project.project import Project


class IDataTransferRepository(Protocol):
    async def list_projects(self, *, include_deleted: bool = False) -> list[Project]: ...

    async def list_endpoints(self) -> list[Endpoint]: ...

    async def list_cron_jobs(self) -> list[CronJob]: ...

    def add(self, entity: Project | Endpoint | CronJob) -> None: ...

    async def flush(self) -> None:
        """Assigns primary keys to staged entities without committing."""
        ...

    async def commit(self) -> bool:
        """`False` (after rolling back) when a uniqueness constraint was violated."""
        ...
