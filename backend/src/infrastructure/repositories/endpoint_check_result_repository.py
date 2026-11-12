from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy import Integer, case, cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.domain.entities.endpoint_check_result import EndpointCheckResult
from src.domain.enums.check_result_status_enum import CheckResultStatusEnum
from src.domain.interfaces.i_endpoint_check_result_repository import EndpointUptimeCounts


class SQLEndpointCheckResultRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def list_recent_by_endpoint_id(
        self, endpoint_id: UUID, limit: int = 20
    ) -> list[EndpointCheckResult]:
        stmt = (
            select(EndpointCheckResult)
            .where(EndpointCheckResult.endpoint_id == endpoint_id)
            .order_by(EndpointCheckResult.created_at.desc())
            .limit(limit)
        )
        result = await self._db.execute(stmt)
        return list(result.scalars().all())

    async def uptime_counts(self, now: datetime) -> dict[UUID, EndpointUptimeCounts]:
        ran = EndpointCheckResult.status != CheckResultStatusEnum.SKIPPED_LOCKED
        healthy = EndpointCheckResult.status == CheckResultStatusEnum.HEALTHY

        def count(window: timedelta, only_healthy: bool = False):
            condition = (EndpointCheckResult.created_at >= now - window) & ran
            if only_healthy:
                condition = condition & healthy
            return func.coalesce(func.sum(case((condition, 1), else_=0)), 0)

        stmt = (
            select(
                EndpointCheckResult.endpoint_id,
                count(timedelta(hours=24)),
                count(timedelta(hours=24), True),
                count(timedelta(days=7)),
                count(timedelta(days=7), True),
                count(timedelta(days=30)),
                count(timedelta(days=30), True),
            )
            .where(EndpointCheckResult.created_at >= now - timedelta(days=30))
            .group_by(EndpointCheckResult.endpoint_id)
        )
        rows = (await self._db.execute(stmt)).all()
        return {row[0]: EndpointUptimeCounts(*row[1:]) for row in rows}

    async def hourly_duration_totals(
        self, now: datetime, hours: int
    ) -> list[tuple[UUID, int, int, int]]:
        if self._db.get_bind().dialect.name == "sqlite":
            created_epoch = cast(func.strftime("%s", EndpointCheckResult.created_at), Integer)
        else:
            created_epoch = cast(func.extract("epoch", EndpointCheckResult.created_at), Integer)
        hours_ago = ((int(now.timestamp()) - created_epoch) // 3600).label("hours_ago")
        stmt = (
            select(
                EndpointCheckResult.endpoint_id,
                hours_ago,
                func.sum(EndpointCheckResult.duration_ms),
                func.count(),
            )
            .where(
                EndpointCheckResult.created_at >= now - timedelta(hours=hours),
                EndpointCheckResult.duration_ms.is_not(None),
            )
            .group_by(EndpointCheckResult.endpoint_id, hours_ago)
        )
        return [(row[0], row[1], row[2], row[3]) for row in (await self._db.execute(stmt)).all()]
