from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class SchedulerConfig(BaseSettings):
    misfire_grace_time_seconds: int | None = Field(default=None)
    coalesce: bool = Field(default=True)
    default_timezone: str = Field(default="UTC")

    model_config = SettingsConfigDict(extra="allow")
