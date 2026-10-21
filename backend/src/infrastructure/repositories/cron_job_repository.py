from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.domain.entities.aggregates.cron_job.cron_job import CronJob, cron_job_endpoint


class SQLCronJobRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def save(self, cron_job: CronJob) -> CronJob:
        self._db.add(cron_job)
        await self._db.commit()
        return cron_job

    async def get_by_id(self, cron_job_id: UUID) -> CronJob | None:
        result = await self._db.execute(
            select(CronJob).where(CronJob.id == cron_job_id, CronJob.active_filter())
        )
        return result.scalar_one_or_none()

    async def list_paginated(self, page_no: int, page_size: int) -> tuple[list[CronJob], int]:
        offset = (page_no - 1) * page_size
        base = select(CronJob).where(CronJob.active_filter())
        total = (
            await self._db.execute(select(func.count()).select_from(base.subquery()))
        ).scalar_one()
        result = await self._db.execute(
            base.order_by(CronJob.created_at.desc()).offset(offset).limit(page_size)
        )
        items = list(result.scalars().all())
        return items, total

    async def list_enabled(self) -> list[CronJob]:
        stmt = select(CronJob).where(CronJob.active_filter(), CronJob.is_enabled.is_(True))
        result = await self._db.execute(stmt)
        return list(result.scalars().all())

    async def count_enabled(self) -> int:
        stmt = (
            select(func.count())
            .select_from(CronJob)
            .where(CronJob.active_filter(), CronJob.is_enabled.is_(True))
        )
        return (await self._db.execute(stmt)).scalar_one()

    async def list_by_endpoint_id(self, endpoint_id: UUID) -> list[CronJob]:
        stmt = (
            select(CronJob)
            .join(cron_job_endpoint, cron_job_endpoint.c.cron_job_id == CronJob.id)
            .where(cron_job_endpoint.c.endpoint_id == endpoint_id, CronJob.active_filter())
        )
        result = await self._db.execute(stmt)
        return list(result.scalars().all())
