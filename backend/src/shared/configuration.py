import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from src.application.common.constants.path import BACKEND_DIR, CONFIG_FILE
from src.application.common.read_models.configurations.database import DatabaseConfig
from src.application.common.read_models.configurations.general import GeneralConfig
from src.application.common.read_models.configurations.logging import LoggingConfig
from src.application.common.read_models.configurations.netowrk import NetworkConfig
from src.application.common.read_models.configurations.scheduler import SchedulerConfig


# region ConfigurationService


class Configuration:
    def __init__(self) -> None:
        self._data: dict[str, Any] = _load_json(BACKEND_DIR / CONFIG_FILE)

        self.general: GeneralConfig = self._section("app", GeneralConfig)
        self.network: NetworkConfig = self._section("network", NetworkConfig)
        self.logging: LoggingConfig = self._section("logging", LoggingConfig)
        self.database: DatabaseConfig = self._section("database", DatabaseConfig)
        self.scheduler: SchedulerConfig = self._section("scheduler", SchedulerConfig)

    def get(self, key: str, default: Any = None) -> Any:
        value: Any = self._data
        for part in key.split("."):
            if isinstance(value, dict):
                value = value.get(part)
                if value is None:
                    return default
            else:
                return default
        return value

    def _section(self, name: str, model: type) -> Any:
        data = self._data.get(name)
        return model(**data) if isinstance(data, dict) else model()


# endregion ConfigurationService

# region Helpers


def _load_json(path: Path) -> dict[str, Any]:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


@lru_cache(maxsize=1)
def get_config() -> Configuration:
    return Configuration()


# endregion Helpers
