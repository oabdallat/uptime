from pydantic import BaseModel, Field

from src.application.dto.camel_config import CAMEL_CONFIG


class LoginRequest(BaseModel):
    model_config = CAMEL_CONFIG

    username: str = Field(..., min_length=1, max_length=254)
    password: str = Field(..., min_length=1, max_length=256)
