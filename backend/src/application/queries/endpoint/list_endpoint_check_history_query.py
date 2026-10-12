from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from src.application.common.failure import Failure
from src.application.dto.check_run.responses import EndpointCheckResultDTO
from src.domain.interfaces.i_endpoint_check_result_repository import IEndpointCheckResultRepository
from src.domain.interfaces.i_endpoint_repository import IEndpointRepository
from src.i18n.keys import Keys


@dataclass(frozen=True)
class ListEndpointCheckHistoryQuery:
    endpoint_id: UUID
    limit: int = 20


class ListEndpointCheckHistoryQueryHandler:
    def __init__(
        self,
        endpoint_repository: IEndpointRepository,
        check_result_repository: IEndpointCheckResultRepository,
    ) -> None:
        self._endpoints = endpoint_repository
        self._check_results = check_result_repository

    async def handle(
        self, query: ListEndpointCheckHistoryQuery
    ) -> list[EndpointCheckResultDTO] | Failure:
        if await self._endpoints.get_by_id(query.endpoint_id) is None:
            return Failure.not_found(Keys.endpoint.not_found)

        results = await self._check_results.list_recent_by_endpoint_id(query.endpoint_id, query.limit)
        return [
            EndpointCheckResultDTO(
                id=r.id,
                check_run_id=r.check_run_id,
                endpoint_id=r.endpoint_id,
                status=r.status,
                http_status=r.http_status,
                duration_ms=r.duration_ms,
                error=r.error,
                created_at=r.created_at,
            )
            for r in results
        ]
