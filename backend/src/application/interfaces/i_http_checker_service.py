from abc import ABC, abstractmethod
from dataclasses import dataclass

from src.domain.entities.aggregates.endpoint.endpoint import Endpoint
from src.domain.enums.endpoint_status_enum import EndpointStatusEnum
from src.domain.entities.project_environment import ProjectEnvironment


@dataclass(frozen=True)
class EndpointCheckOutcome:
    status: EndpointStatusEnum
    http_status: int | None
    duration_ms: int
    error: str | None
    response_snapshot: str | None


class IHttpCheckerService(ABC):
    @abstractmethod
    async def check_endpoint(
        self,
        environment: ProjectEnvironment,
        endpoint: Endpoint,
    ) -> EndpointCheckOutcome: ...
