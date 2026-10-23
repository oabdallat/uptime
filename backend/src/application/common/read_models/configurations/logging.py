import os

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from src.application.common.constants.path import LOGS_DIR


class LoggingConfig(BaseSettings):
    level: str = Field(default="WARNING")
    max_size: str = Field(default="5 MB")
    backup_count: int = Field(default=5, ge=1)
    log_to_console: bool = Field(default=False)
    diagnose: bool = Field(default=False)
    log_dir: str = Field(default_factory=lambda: str(LOGS_DIR))
    console_format: str = Field(
        default="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>")
    file_format: str = Field(
        default="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} - {message}"
        )

    @property
    def log_file_path(self) -> str:
        return os.path.join(self.log_dir, "logs.log")

    model_config = SettingsConfigDict(extra="allow")