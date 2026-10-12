from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

from src.application.common.app_configurations.security_settings import AutoLockMode
from src.domain.entities.aggregates.app_vault.app_vault import UnlockMethod


class VaultStatusDTO(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    is_protected: bool  # true for any unlock method, password or Windows
    is_unlocked: bool
    key_error: bool = False
    unlock_method: UnlockMethod = "none"


class VaultAutoLockDTO(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    mode: AutoLockMode
    minutes: int


class WindowsLockDTO(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    is_available: bool
