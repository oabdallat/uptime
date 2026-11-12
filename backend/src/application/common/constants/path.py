from pathlib import Path
import os
import sys

from platformdirs import user_data_dir, user_documents_dir

from src.shared.app_mode import is_server

APP_NAME = "Uptime"

IS_PACKAGED: bool = hasattr(sys, "_MEIPASS")

BACKEND_DIR: Path = (
    Path(sys._MEIPASS)
    if hasattr(sys, "_MEIPASS")
    else Path(__file__).resolve().parents[4]
)
CONFIG_FILE = "configurations.json"
ALEMBIC_DIR: Path = BACKEND_DIR / "alembic"

# Desktop keeps data in the user's Documents; a server keeps it beside the backend (or in UPTIME_DATA_DIR,
# which the Docker image points at a volume).
_DEFAULT_ROOT_DIR: Path = BACKEND_DIR / "storage" if is_server() else Path(user_documents_dir()) / APP_NAME
ROOT_DIR: Path = Path(os.getenv("UPTIME_DATA_DIR") or _DEFAULT_ROOT_DIR)

DATA_DIR: Path = ROOT_DIR / "Data"
LOGS_DIR: Path = ROOT_DIR / "Logs"
DATA_DIR.mkdir(parents=True, exist_ok=True)
LOGS_DIR.mkdir(parents=True, exist_ok=True)

LOCAL_STATE_DIR: Path = Path(os.getenv("UPTIME_DATA_DIR") or user_data_dir(APP_NAME))
LOCAL_STATE_DIR.mkdir(parents=True, exist_ok=True)

FRONTEND_DIST_DIR: Path = Path(os.getenv("UPTIME_FRONTEND_DIST") or (BACKEND_DIR / "frontend_dist"))
