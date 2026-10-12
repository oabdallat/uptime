from datetime import datetime
from typing import cast
from uuid import UUID

from sqlalchemy import CursorResult, delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.domain.entities.aggregates.check_run.check_run import CheckRun


class SQLCheckRunRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def save(self, check_run: CheckRun) -> CheckRun:
        self._db.add(check_run)
        await self._db.commit()
        return check_run

    async def get_by_id(self, check_run_id: UUID) -> CheckRun | None:
        result = await self._db.execute(select(CheckRun).where(CheckRun.id == check_run_id))
        return result.scalar_one_or_none()

    async def list_paginated(
        self, page_no: int, page_size: int, cron_job_id: UUID | None = None
    ) -> tuple[list[CheckRun], int]:
        offset = (page_no - 1) * page_size
        base = select(CheckRun)
        if cron_job_id is not None:
            base = base.where(CheckRun.cron_job_id == cron_job_id)
        total = (
            await self._db.execute(select(func.count()).select_from(base.subquery()))
        ).scalar_one()
        result = await self._db.execute(
            base.order_by(CheckRun.started_at.desc()).offset(offset).limit(page_size)
        )
        items = list(result.scalars().all())
        return items, total

    async def delete_older_than(self, cutoff: datetime) -> int:
        result = cast(
            CursorResult, await self._db.execute(delete(CheckRun).where(CheckRun.started_at < cutoff))
        )
        await self._db.commit()
        return result.rowcount or 0
