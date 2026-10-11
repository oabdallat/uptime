from pydantic import BaseModel, Field

from src.application.dto.camel_config import CAMEL_CONFIG


class TryHttpRequestRequest(BaseModel):
    model_config = CAMEL_CONFIG

    method: str = Field(default="GET", max_length=8)
    url: str = Field(..., min_length=1, max_length=2048)
    headers: dict[str, str] = Field(default_factory=dict)
    query_params: dict[str, str] = Field(default_factory=dict)
    body: str | None = Field(default=None, max_length=8192)
    verify_ssl: bool = True
