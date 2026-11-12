from typing import Literal

from pydantic import BaseModel

from src.application.dto.camel_config import CAMEL_CONFIG


class CapabilitiesDTO(BaseModel):
    """What this deployment can do, so one frontend can adapt to the desktop app or a hosted server."""

    model_config = CAMEL_CONFIG

    mode: Literal["desktop", "server"]
    setup_required: bool  # a new server must be given a database and an admin account first
    database: Literal["sqlite", "postgresql"]
    backups: bool  # export and restore the whole database (SQLite only)
    login_required: bool  # a hosted server asks for the admin password before anything else
    windows_lock: bool  # unlock the vault with Windows Hello
    os_notifications: bool  # a notification from the tray icon
    autostart: bool  # start with Windows
    native_file_access: bool  # pick folders and files on this computer, instead of browser downloads and uploads
