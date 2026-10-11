
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

class DatabaseConfig(BaseSettings):
    echo: bool = Field(default=True)
    pool_size: int = Field(default=1)
    max_overflow: int = Field(default=5)
    pool_pre_ping: bool = Field(default=True)

    model_config = SettingsConfigDict(extra="allow")
