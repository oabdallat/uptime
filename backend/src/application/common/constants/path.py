from pathlib import Path
import os
import sys

from platformdirs import user_data_dir, user_documents_dir

APP_NAME = "Uptime"

IS_PACKAGED: bool = hasattr(sys, "_MEIPASS")

BACKEND_DIR: Path = (
    Path(sys._MEIPASS)
    if hasattr(sys, "_MEIPASS")
    else Path(__file__).resolve().parents[4]
)
CONFIG_FILE = "configurations.json"
ALEMBIC_DIR: Path = BACKEND_DIR / "alembic"

ROOT_DIR: Path = Path(
    os.getenv("UPTIME_DATA_DIR") or (Path(user_documents_dir()) / APP_NAME)
)

DATA_DIR: Path = ROOT_DIR / "Data"
LOGS_DIR: Path = ROOT_DIR / "Logs"
DATA_DIR.mkdir(parents=True, exist_ok=True)
LOGS_DIR.mkdir(parents=True, exist_ok=True)

LOCAL_STATE_DIR: Path = Path(os.getenv("UPTIME_DATA_DIR") or user_data_dir(APP_NAME))
LOCAL_STATE_DIR.mkdir(parents=True, exist_ok=True)

FRONTEND_DIST_DIR: Path = BACKEND_DIR / "frontend_dist"
