import json
import os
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
        self._data: dict[str, Any] = _apply_env_overrides(_load_json(BACKEND_DIR / CONFIG_FILE))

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

# Deployment settings that can come from the environment, so a container needs no edited config file.
_ENV_OVERRIDES: dict[str, tuple[str, str, str]] = {
    # env var: (section, key, kind)
    "UPTIME_ENVIRONMENT": ("app", "environment", "str"),
    "UPTIME_HOST": ("network", "host", "str"),
    "UPTIME_PORT": ("network", "port", "int"),
    "UPTIME_RELOAD": ("network", "reload", "bool"),
    "UPTIME_ALLOWED_HOSTS": ("network", "allowed_hosts", "list"),
    "UPTIME_COOKIE_SECURE": ("network", "cookie_secure", "bool"),
    "UPTIME_SESSION_HOURS": ("network", "session_hours", "int"),
    "UPTIME_TRUST_PROXY": ("network", "trust_proxy", "bool"),
    "UPTIME_LOG_LEVEL": ("logging", "level", "str"),
    "UPTIME_LOG_TO_CONSOLE": ("logging", "log_to_console", "bool"),
}


def _apply_env_overrides(data: dict[str, Any]) -> dict[str, Any]:
    for env_name, (section, key, kind) in _ENV_OVERRIDES.items():
        raw = os.getenv(env_name)
        if raw is None or raw == "":
            continue
        value: Any = raw
        if kind == "int":
            value = int(raw)
        elif kind == "bool":
            value = raw.strip().lower() in ("1", "true", "yes", "on")
        elif kind == "list":
            value = [item.strip() for item in raw.split(",") if item.strip()]
        data.setdefault(section, {})[key] = value
    return data


def _load_json(path: Path) -> dict[str, Any]:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


@lru_cache(maxsize=1)
def get_config() -> Configuration:
    return Configuration()


# endregion Helpers
