from typing import Protocol

from src.domain.entities.aggregates.app_user.app_user import AppUser


class IAppUserRepository(Protocol):
    async def get_by_username(self, username: str) -> AppUser | None: ...

    async def count(self) -> int: ...

    async def save(self, user: AppUser) -> AppUser: ...
