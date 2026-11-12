from pydantic import BaseModel

from src.application.dto.camel_config import CAMEL_CONFIG


class ServerSetupStatusDTO(BaseModel):
    model_config = CAMEL_CONFIG

    required: bool


class DatabaseTestResultDTO(BaseModel):
    model_config = CAMEL_CONFIG

    ok: bool
    message: str | None = None
