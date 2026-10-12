from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.domain.entities.aggregates.cron_job.cron_job import CronJob
from src.domain.entities.aggregates.endpoint.endpoint import Endpoint
from src.domain.entities.aggregates.project.project import Project


class SQLDataTransferRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def list_projects(self, *, include_deleted: bool = False) -> list[Project]:
        stmt = select(Project).order_by(Project.name)
        if not include_deleted:
            stmt = stmt.where(Project.active_filter())
        return list((await self._db.execute(stmt)).scalars().all())

    async def list_endpoints(self) -> list[Endpoint]:
        stmt = select(Endpoint).where(Endpoint.active_filter(), Endpoint.monitored_filter()).order_by(Endpoint.name)
        return list((await self._db.execute(stmt)).scalars().all())

    async def list_cron_jobs(self) -> list[CronJob]:
        stmt = select(CronJob).where(CronJob.active_filter()).order_by(CronJob.name)
        return list((await self._db.execute(stmt)).scalars().all())

    def add(self, entity: Project | Endpoint | CronJob) -> None:
        self._db.add(entity)

    async def flush(self) -> None:
        await self._db.flush()

    async def commit(self) -> bool:
        try:
            await self._db.commit()
        except IntegrityError:
            await self._db.rollback()
            return False
        return True
