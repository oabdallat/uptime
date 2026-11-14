from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.domain.entities.aggregates.app_user.app_user import AppUser, normalize_username


class SQLAppUserRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_by_username(self, username: str) -> AppUser | None:
        result = await self._db.execute(select(AppUser).where(AppUser.username == normalize_username(username)))
        return result.scalar_one_or_none()

    async def get_primary(self) -> AppUser | None:
        """The owner of a single-user server: the account created first."""
        result = await self._db.execute(
            select(AppUser).order_by(AppUser.created_at, AppUser.username).limit(1)
        )
        return result.scalar_one_or_none()

    async def count(self) -> int:
        return (await self._db.execute(select(func.count()).select_from(AppUser))).scalar_one()

    async def save(self, user: AppUser) -> AppUser:
        self._db.add(user)
        await self._db.commit()
        return user
