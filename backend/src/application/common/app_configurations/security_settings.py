from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

AutoLockMode = Literal["never", "after_idle", "on_window_close"]

DEFAULT_AUTO_LOCK_MODE: AutoLockMode = "never"
DEFAULT_AUTO_LOCK_MINUTES = 15


@dataclass
class SecuritySettings:
    vault_auto_lock_mode: AutoLockMode = DEFAULT_AUTO_LOCK_MODE
    vault_auto_lock_minutes: int = DEFAULT_AUTO_LOCK_MINUTES
