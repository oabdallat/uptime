from __future__ import annotations

from src.application.common.typed_settings import SettingsDataclass, dehydrate, group_name_for, hydrate
from src.application.interfaces.i_app_configuration_service import IAppConfigurationService
from src.application.interfaces.i_cryptography_service import ICryptographyService
from src.domain.entities.aggregates.app_configuration.app_configuration import AppConfiguration
from src.domain.entities.configuration_setting import ConfigurationSetting
from src.domain.interfaces.i_app_configuration_repository import IAppConfigurationRepository


class AppConfigurationService(IAppConfigurationService):
    def __init__(
        self,
        repository: IAppConfigurationRepository,
        cryptography: ICryptographyService,
    ) -> None:
        self._repository = repository
        self._cryptography = cryptography

    async def get_settings[T: SettingsDataclass](self, settings_type: type[T]) -> T:
        aggregate = await self._repository.get_by_group_name(group_name_for(settings_type))
        if aggregate is None:
            return settings_type()

        encrypted_fields = _encrypted_fields(settings_type)
        raw = {
            v.name: self._cryptography.decrypt_string(v.value) if v.name in encrypted_fields else v.value
            for v in aggregate.values
        }
        return hydrate(settings_type, raw)

    async def save_settings(self, settings: SettingsDataclass) -> None:
        settings_type = type(settings)
        encrypted_fields = _encrypted_fields(settings_type)
        configuration_settings = [
            ConfigurationSetting(
                name=name,
                value=self._cryptography.encrypt_string(value) if name in encrypted_fields else value,
                is_encrypted=name in encrypted_fields,
            )
            for name, value in dehydrate(settings).items()
        ]

        group_name = group_name_for(settings_type)
        aggregate = await self._repository.get_by_group_name(group_name)
        if aggregate is None:
            aggregate = AppConfiguration.create(group_name=group_name, settings=configuration_settings)
        else:
            aggregate.replace_values(configuration_settings)
        await self._repository.save(aggregate)


def _encrypted_fields(settings_type: type[SettingsDataclass]) -> frozenset[str]:
    return getattr(settings_type, "ENCRYPTED_FIELDS", frozenset())
