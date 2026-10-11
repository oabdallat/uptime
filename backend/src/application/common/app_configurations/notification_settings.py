from __future__ import annotations

from dataclasses import dataclass, field

DEFAULT_RENOTIFY_AFTER_HOURS = 24


@dataclass
class NotificationSettings:
    os_enabled: bool = True
    email_enabled: bool = False
    email_recipients: list[str] = field(default_factory=list)
    renotify_after_hours: int = DEFAULT_RENOTIFY_AFTER_HOURS
