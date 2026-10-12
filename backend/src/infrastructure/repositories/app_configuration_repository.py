from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.domain.entities.aggregates.app_configuration.app_configuration import AppConfiguration


class SQLAppConfigurationRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_by_group_name(self, group_name: str) -> AppConfiguration | None:
        result = await self._db.execute(
            select(AppConfiguration).where(AppConfiguration.group_name == group_name)
        )
        return result.scalar_one_or_none()

    async def save(self, aggregate: AppConfiguration) -> AppConfiguration:
        self._db.add(aggregate)
        await self._db.commit()
        return aggregate
