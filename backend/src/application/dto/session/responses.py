from pydantic import BaseModel

from src.application.dto.camel_config import CAMEL_CONFIG


class SessionStatusDTO(BaseModel):
    model_config = CAMEL_CONFIG

    is_authenticated: bool
