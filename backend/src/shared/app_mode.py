import os
from enum import StrEnum
from functools import lru_cache

MODE_ENV = "UPTIME_MODE"


class AppMode(StrEnum):
    DESKTOP = "desktop"  # one person's PyWebView window, no sign-in, Windows-specific conveniences
    SERVER = "server"  # hosted behind a reverse proxy, signs in with an admin password


@lru_cache(maxsize=1)
def get_app_mode() -> AppMode:
    """The mode the process runs in. Chosen by the deployment (UPTIME_MODE), never by the user."""
    raw = os.getenv(MODE_ENV, "").strip().lower()
    if not raw:
        return AppMode.DESKTOP
    try:
        return AppMode(raw)
    except ValueError:
        raise RuntimeError(f"{MODE_ENV} must be 'desktop' or 'server', got {raw!r}") from None


def is_server() -> bool:
    return get_app_mode() is AppMode.SERVER
