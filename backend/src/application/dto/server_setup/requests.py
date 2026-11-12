from typing import Literal

from pydantic import BaseModel, Field

from src.application.dto.camel_config import CAMEL_CONFIG


class DatabaseChoiceRequest(BaseModel):
    """Where the server keeps its data. SQLite needs nothing else; PostgreSQL needs a reachable database."""

    model_config = CAMEL_CONFIG

    kind: Literal["sqlite", "postgresql"] = "sqlite"
    host: str = Field(default="", max_length=253)
    port: int = Field(default=5432, ge=1, le=65535)
    database: str = Field(default="", max_length=63)
    username: str = Field(default="", max_length=63)
    password: str = Field(default="", max_length=256)
    ssl: bool = False


class TestDatabaseRequest(BaseModel):
    model_config = CAMEL_CONFIG

    setup_code: str = Field(..., min_length=1, max_length=128)
    database: DatabaseChoiceRequest


class CompleteSetupRequest(TestDatabaseRequest):
    username: str = Field(..., min_length=3, max_length=254, pattern=r"^\S+$")
    password: str = Field(..., min_length=8, max_length=256)
