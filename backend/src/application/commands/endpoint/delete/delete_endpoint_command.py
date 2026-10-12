from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from src.application.common.failure import Failure
from src.domain.interfaces.i_cron_job_repository import ICronJobRepository
from src.domain.interfaces.i_endpoint_repository import IEndpointRepository
from src.i18n.keys import Keys


@dataclass(frozen=True)
class DeleteEndpointCommand:
    endpoint_id: UUID


class DeleteEndpointCommandHandler:
    def __init__(
        self, endpoint_repository: IEndpointRepository, cron_job_repository: ICronJobRepository
    ) -> None:
        self._endpoints = endpoint_repository
        self._cron_jobs = cron_job_repository

    async def handle(self, command: DeleteEndpointCommand) -> None | Failure:
        endpoint = await self._endpoints.get_by_id(command.endpoint_id)
        if endpoint is None:
            return Failure.not_found(Keys.endpoint.not_found)

        for cron_job in await self._cron_jobs.list_by_endpoint_id(endpoint.id):
            cron_job.remove_endpoint(endpoint.id)
            await self._cron_jobs.save(cron_job)

        endpoint.soft_delete()
        await self._endpoints.save(endpoint)
        return None
