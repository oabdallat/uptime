from typing import Protocol

from src.domain.entities.aggregates.app_configuration.app_configuration import AppConfiguration

class IAppConfigurationRepository(Protocol):
    async def get_by_group_name(self, group_name: str) -> AppConfiguration | None: ...

    async def save(self, aggregate: AppConfiguration) -> AppConfiguration: ...
