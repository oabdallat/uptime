from pathlib import Path
import os
import sys

from platformdirs import user_data_dir, user_documents_dir

from src.shared.app_mode import is_server

APP_NAME = "Uptime"

# Only our own Flatpak: running from source inside another app's (an IDE terminal) is not "packaged".
FLATPAK_ID: str | None = "io.github.oabdallat.Uptime" if os.getenv("FLATPAK_ID") == "io.github.oabdallat.Uptime" else None
IS_PACKAGED: bool = hasattr(sys, "_MEIPASS") or FLATPAK_ID is not None

BACKEND_DIR: Path = (
    Path(sys._MEIPASS)
    if hasattr(sys, "_MEIPASS")
    else Path(__file__).resolve().parents[4]
)
CONFIG_FILE = "configurations.json"
ALEMBIC_DIR: Path = BACKEND_DIR / "alembic"

# Desktop keeps data in the user's Documents (Linux: the XDG data folder, which Flatpak can write to); a server keeps it beside the backend (or in UPTIME_DATA_DIR,
# which the Docker image points at a volume).
_DESKTOP_ROOT_DIR: Path = (
    Path(user_documents_dir()) / APP_NAME if sys.platform == "win32" else Path(user_data_dir(APP_NAME))
)
_DEFAULT_ROOT_DIR: Path = BACKEND_DIR / "storage" if is_server() else _DESKTOP_ROOT_DIR
ROOT_DIR: Path = Path(os.getenv("UPTIME_DATA_DIR") or _DEFAULT_ROOT_DIR)

DATA_DIR: Path = ROOT_DIR / "Data"
LOGS_DIR: Path = ROOT_DIR / "Logs"
DATA_DIR.mkdir(parents=True, exist_ok=True)
LOGS_DIR.mkdir(parents=True, exist_ok=True)

LOCAL_STATE_DIR: Path = Path(os.getenv("UPTIME_DATA_DIR") or user_data_dir(APP_NAME))
LOCAL_STATE_DIR.mkdir(parents=True, exist_ok=True)

FRONTEND_DIST_DIR: Path = Path(os.getenv("UPTIME_FRONTEND_DIST") or (BACKEND_DIR / "frontend_dist"))
