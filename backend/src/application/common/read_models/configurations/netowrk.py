
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

class NetworkConfig(BaseSettings):
    host: str = Field(default="127.0.0.1")
    port: int = Field(default=6001)
    reload: bool = Field(default=False)
    enable_swagger: bool = Field(default=False)

    # desktop: the app talks to its own backend; CORS is only for `ng serve` during development
    allowed_origins: list[str] = Field(default_factory=list)
    allowed_headers: list[str] = Field(default_factory=lambda: ["*"])
    allowed_credentials: bool = Field(default=True)
    enable_cors: bool = Field(default=True)
    enable_rate_limiting: bool = Field(default=True)

    # server: reachable over the network, so Host is checked and sign-ins use a cookie
    allowed_hosts: list[str] = Field(default_factory=lambda: ["localhost", "127.0.0.1"])
    cookie_secure: bool = Field(default=True)
    session_hours: int = Field(default=12, ge=1)
    trust_proxy: bool = Field(default=False)

    model_config = SettingsConfigDict(extra="allow")
