from pydantic import BaseModel

from src.application.dto.camel_config import CAMEL_CONFIG


class SetAutostartRequest(BaseModel):
    model_config = CAMEL_CONFIG

    enabled: bool
