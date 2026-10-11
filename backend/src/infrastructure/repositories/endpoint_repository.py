from uuid import UUID

from sqlalchemy import exists, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.domain.entities.aggregates.endpoint.endpoint import Endpoint


class SQLEndpointRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def save(self, endpoint: Endpoint) -> Endpoint:
        self._db.add(endpoint)
        await self._db.commit()
        return endpoint

    async def get_by_id(self, endpoint_id: UUID) -> Endpoint | None:
        result = await self._db.execute(
            select(Endpoint).where(Endpoint.id == endpoint_id, Endpoint.active_filter(), Endpoint.monitored_filter())
        )
        return result.scalar_one_or_none()

    async def list_paginated(
        self, page_no: int, page_size: int, project_id: UUID | None = None
    ) -> tuple[list[Endpoint], int]:
        offset = (page_no - 1) * page_size
        base = select(Endpoint).where(Endpoint.active_filter(), Endpoint.monitored_filter())
        if project_id is not None:
            base = base.where(Endpoint.project_id == project_id)
        total = (
            await self._db.execute(select(func.count()).select_from(base.subquery()))
        ).scalar_one()
        result = await self._db.execute(
            base.order_by(Endpoint.created_at.desc()).offset(offset).limit(page_size)
        )
        items = list(result.scalars().all())
        return items, total

    async def list_by_project_id(self, project_id: UUID) -> list[Endpoint]:
        stmt = select(Endpoint).where(Endpoint.project_id == project_id, Endpoint.active_filter(), Endpoint.monitored_filter())
        result = await self._db.execute(stmt)
        return list(result.scalars().all())

    async def list_by_ids(self, endpoint_ids: list[UUID]) -> list[Endpoint]:
        if not endpoint_ids:
            return []
        stmt = select(Endpoint).where(Endpoint.id.in_(endpoint_ids), Endpoint.active_filter(), Endpoint.monitored_filter())
        result = await self._db.execute(stmt)
        return list(result.scalars().all())

    async def list_active(self) -> list[Endpoint]:
        stmt = select(Endpoint).where(Endpoint.active_filter(), Endpoint.monitored_filter(), Endpoint.is_active.is_(True))
        result = await self._db.execute(stmt)
        return list(result.scalars().all())

    async def count_by_project_id(self, project_id: UUID) -> int:
        stmt = select(func.count()).select_from(Endpoint).where(
            Endpoint.project_id == project_id, Endpoint.active_filter(), Endpoint.monitored_filter()
        )
        result = await self._db.execute(stmt)
        return result.scalar_one()

    async def count_by_project_ids(self, project_ids: list[UUID]) -> dict[UUID, int]:
        if not project_ids:
            return {}
        stmt = (
            select(Endpoint.project_id, func.count())
            .where(Endpoint.project_id.in_(project_ids), Endpoint.active_filter(), Endpoint.monitored_filter())
            .group_by(Endpoint.project_id)
        )
        result = await self._db.execute(stmt)
        return {project_id: count for project_id, count in result.all()}

    async def exists_by_environment_id(self, environment_id: UUID) -> bool:
        stmt = select(
            exists().where(
                Endpoint.environment_id == environment_id, Endpoint.active_filter(), Endpoint.monitored_filter()
            )
        )
        result = await self._db.execute(stmt)
        return bool(result.scalar())
