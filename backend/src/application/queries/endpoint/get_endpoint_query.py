from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from src.application.common.endpoint_mapping import to_endpoint_details_dto
from src.application.common.failure import Failure
from src.application.dto.endpoint.responses import EndpointDetailsDTO
from src.domain.interfaces.i_endpoint_repository import IEndpointRepository
from src.i18n.keys import Keys


@dataclass(frozen=True)
class GetEndpointQuery:
    endpoint_id: UUID


class GetEndpointQueryHandler:
    def __init__(self, endpoint_repository: IEndpointRepository) -> None:
        self._endpoints = endpoint_repository

    async def handle(self, query: GetEndpointQuery) -> EndpointDetailsDTO | Failure:
        endpoint = await self._endpoints.get_by_id(query.endpoint_id)
        if endpoint is None:
            return Failure.not_found(Keys.endpoint.not_found)
        return to_endpoint_details_dto(endpoint)
