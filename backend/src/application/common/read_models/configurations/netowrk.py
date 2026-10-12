
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

class NetworkConfig(BaseSettings):
    host: str = Field(default="127.0.0.1")
    port: int = Field(default=6001)
    allowed_origins: list[str] = Field(default_factory=list)
    allowed_headers: list[str] = Field(default_factory=lambda: ["*"])
    allowed_credentials: bool = Field(default=True)
    enable_cors: bool = Field(default=True)
    enable_rate_limiting: bool = Field(default=True)
    enable_swagger: bool = Field(default=False)
    reload: bool = Field(default=False)

    model_config = SettingsConfigDict(extra="allow")