from uuid import UUID

from pydantic import BaseModel, Field

from src.application.common.validators import HttpMethod
from src.application.dto.camel_config import CAMEL_CONFIG


class TryHttpRequestRequest(BaseModel):
    model_config = CAMEL_CONFIG

    method: HttpMethod = "GET"
    url: str = Field(..., min_length=1, max_length=2048)
    headers: dict[str, str] = Field(default_factory=dict)
    query_params: dict[str, str] = Field(default_factory=dict)
    body: str | None = Field(default=None, max_length=8192)
    verify_ssl: bool = True
    requires_auth: bool = False
    project_id: UUID | None = None
    environment_id: UUID | None = None
