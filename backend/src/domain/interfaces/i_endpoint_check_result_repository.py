from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID

from src.domain.entities.endpoint_check_result import EndpointCheckResult


@dataclass(frozen=True)
class EndpointUptimeCounts:
    checks_24h: int
    healthy_24h: int
    checks_7d: int
    healthy_7d: int
    checks_30d: int
    healthy_30d: int


class IEndpointCheckResultRepository(Protocol):
    async def list_recent_by_endpoint_id(
        self, endpoint_id: UUID, limit: int = 20
    ) -> list[EndpointCheckResult]: ...

    async def uptime_counts(self, now: datetime) -> dict[UUID, EndpointUptimeCounts]: ...

    async def recent_durations(self, limit: int) -> dict[UUID, list[int]]:
        """Each endpoint's last `limit` call durations (ms), oldest first."""
        ...
