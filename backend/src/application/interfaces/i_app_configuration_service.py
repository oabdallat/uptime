from abc import ABC, abstractmethod

from src.application.common.typed_settings import SettingsDataclass


class IAppConfigurationService(ABC):

    @abstractmethod
    async def get_settings[T: SettingsDataclass](self, settings_type: type[T]) -> T:
        ...

    @abstractmethod
    async def save_settings(self, settings: SettingsDataclass) -> None:
        ...
