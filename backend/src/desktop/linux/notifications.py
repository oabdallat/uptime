"""Desktop notifications over D-Bus. Unlike the tray's balloon, this needs no tray and reports failure."""

import sys

assert sys.platform != "win32"  # Linux only; also tells the type checker on Windows

from jeepney import DBusAddress, MessageType, new_method_call
from jeepney.io.blocking import open_dbus_connection

_SERVER = DBusAddress(
    "/org/freedesktop/Notifications",
    bus_name="org.freedesktop.Notifications",
    interface="org.freedesktop.Notifications",
)
_TIMEOUT_SECONDS = 2.0


def send_notification(title: str, message: str, app_icon: str = "io.github.oabdallat.Uptime") -> None:
    """Raises OSError when nothing accepted the notification."""
    body = message.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")  # the body is markup
    call = new_method_call(
        _SERVER, "Notify", "susssasa{sv}i", ("Uptime", 0, app_icon, title, body, [], {}, -1)
    )
    try:
        with open_dbus_connection(bus="SESSION") as connection:
            reply = connection.send_and_get_reply(call, timeout=_TIMEOUT_SECONDS)
    except Exception as error:  # noqa: BLE001 — no bus, no server, no answer
        raise OSError(f"Could not show the notification: {error}") from error
    if reply.header.message_type is MessageType.error:
        raise OSError(f"The notification server refused: {reply.body}")
