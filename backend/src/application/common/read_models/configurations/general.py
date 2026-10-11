from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class GeneralConfig(BaseSettings):
    name: str = Field(default="Uptime")
    short_name: str = Field(default="Uptime")
    version: str = Field(default="1.0.0")
    description: str = Field(default="")
    default_language_code: str = Field(default="en")
    environment: Literal["development", "production"] = Field(default="production")

    model_config = SettingsConfigDict(extra="allow")

    @property
    def is_development(self) -> bool:
        return self.environment == "development"
