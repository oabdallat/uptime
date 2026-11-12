import logging
import sys
from pathlib import Path

from loguru import logger

from src.application.common.constants.path import IS_PACKAGED
from src.shared.configuration import get_config

# Remove default handler to avoid duplicate logs
logger.remove()

# Load configuration
configs = get_config()

# Create log directory if it doesn't exist
log_path = Path(configs.logging.log_file_path)
log_path.parent.mkdir(parents=True, exist_ok=True)

_LEVEL_SEVERITY = ["TRACE", "DEBUG", "INFO", "SUCCESS", "WARNING", "ERROR", "CRITICAL"]


def _effective_level(configured: str, minimum: str) -> str:
    try:
        if _LEVEL_SEVERITY.index(configured.upper()) < _LEVEL_SEVERITY.index(minimum.upper()):
            return minimum
    except ValueError:
        pass
    return configured


_production = IS_PACKAGED or not configs.general.is_development
_level = _effective_level(configs.logging.level, "INFO") if _production else configs.logging.level
_diagnose = False if _production else configs.logging.diagnose

# Console
if configs.logging.log_to_console:
    logger.add(
        sys.stderr,
        format=configs.logging.console_format,
        level=_level,
        colorize=True,
    )

logger.add(
    configs.logging.log_file_path,
    format=configs.logging.file_format,
    level=_level,
    rotation=configs.logging.max_size,
    retention=configs.logging.backup_count,
    encoding="utf-8",
    enqueue=True,  # Use background thread for async I/O - PERFORMANCE BOOST!
    backtrace=True,  # Better error traces
    diagnose=_diagnose,  # Detailed variable values in errors (disable in production)
)


# Intercept standard library logging and route to loguru
class InterceptHandler(logging.Handler):
    def emit(self, record: logging.LogRecord) -> None:
        try:
            level = logger.level(record.levelname).name
        except ValueError:
            level = record.levelno

        frame, depth = sys._getframe(6), 6
        while frame and frame.f_code.co_filename == logging.__file__:
            frame = frame.f_back
            depth += 1

        logger.opt(depth=depth, exception=record.exc_info).log(
            level, record.getMessage()
        )


def install_intercept_handler() -> None:
    logging.basicConfig(handlers=[InterceptHandler()], level=0, force=True)
    for name, level in _third_party_levels.items():
        logging.getLogger(name).setLevel(level)


_third_party_levels: dict[str, str] = {
    "uvicorn.access": "WARNING",
    "uvicorn.error": "INFO",
    "apscheduler": configs.get("logging.third_party.apscheduler", "WARNING"),
    "sqlalchemy.engine": configs.get("logging.third_party.sqlalchemy_engine", "WARNING"),
    "sqlalchemy.pool": "WARNING",
    "aiosqlite": "WARNING",
    "asyncio": "WARNING",
    "httpx": "WARNING",
    "httpcore": "WARNING",
}
install_intercept_handler()

