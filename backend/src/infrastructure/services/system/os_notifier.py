from collections.abc import Callable

from src.application.interfaces.i_os_notifier import IOsNotifier
from src.shared.logger import logger

OsNotificationSink = Callable[[str, str], None]  # (title, message)

_MAX_TITLE_CHARS = 63
_MAX_MESSAGE_CHARS = 255

_sink: OsNotificationSink | None = None


def register_os_notification_sink(sink: OsNotificationSink | None) -> None:
    global _sink
    _sink = sink


class OsNotifier(IOsNotifier):
    async def notify(self, title: str, message: str) -> bool:
        sink = _sink
        if sink is None:
            logger.info("OS notification not shown — no desktop shell is running")
            return False
        try:
            sink(title[:_MAX_TITLE_CHARS], message[:_MAX_MESSAGE_CHARS])
        except Exception as exc:
            logger.warning("Could not show the OS notification: {error}", error=exc)
            return False
        return True
