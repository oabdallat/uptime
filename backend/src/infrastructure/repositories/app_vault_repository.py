from sqlalchemy.ext.asyncio import AsyncSession

from src.domain.entities.aggregates.app_vault.app_vault import SINGLETON_ID, AppVault


class SQLAppVaultRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get(self) -> AppVault | None:
        return await self._db.get(AppVault, SINGLETON_ID)

    async def save(self, vault: AppVault) -> AppVault:
        self._db.add(vault)
        await self._db.commit()
        return vault
