"""Start at sign-in on Linux: an XDG autostart entry, or the Background portal inside Flatpak."""

import os
import secrets
import sys
from collections.abc import Callable
from pathlib import Path

from platformdirs import user_config_dir

from src.application.common.constants.path import FLATPAK_ID, IS_PACKAGED, LOCAL_STATE_DIR
from src.application.interfaces.i_autostart_service import IAutostartService
from src.infrastructure.services.system.autostart_service import TRAY_FLAG

_PORTAL_TIMEOUT_SECONDS = 60.0  # the desktop may ask the user first


def request_portal_autostart(enabled: bool) -> bool:
    """Asks the Background portal; True when the desktop did what was asked."""
    assert sys.platform != "win32"
    from jeepney import DBusAddress, MatchRule, new_method_call
    from jeepney.bus_messages import message_bus
    from jeepney.io.blocking import open_dbus_connection

    portal = DBusAddress(
        "/org/freedesktop/portal/desktop",
        bus_name="org.freedesktop.portal.Desktop",
        interface="org.freedesktop.portal.Background",
    )
    token = f"uptime{secrets.token_hex(8)}"
    try:
        with open_dbus_connection(bus="SESSION") as connection:
            sender = connection.unique_name.lstrip(":").replace(".", "_")
            path = f"/org/freedesktop/portal/desktop/request/{sender}/{token}"
            rule = MatchRule(type="signal", interface="org.freedesktop.portal.Request", member="Response", path=path)
            connection.send_and_get_reply(message_bus.AddMatch(rule))
            options = {
                "handle_token": ("s", token),
                "reason": ("s", "Keep monitoring your projects after you sign in"),
                "autostart": ("b", enabled),
                "commandline": ("as", ["uptime", TRAY_FLAG]),
            }
            with connection.filter(rule) as responses:
                connection.send_and_get_reply(new_method_call(portal, "RequestBackground", "sa{sv}", ("", options)))
                code, results = connection.recv_until_filtered(responses, timeout=_PORTAL_TIMEOUT_SECONDS).body
    except Exception as error:  # noqa: BLE001 — no bus, no portal, no answer: all "could not change it"
        raise OSError(f"The background portal did not answer: {error}") from error
    return code == 0 and bool(results.get("autostart", ("b", False))[1]) == enabled


class LinuxAutostartService(IAutostartService):
    def __init__(
        self,
        *,
        entry_path: Path | None = None,
        marker_path: Path | None = None,
        flatpak: bool = FLATPAK_ID is not None,
        available: bool = IS_PACKAGED,
        portal: Callable[[bool], bool] = request_portal_autostart,
    ) -> None:
        self._entry = entry_path or Path(user_config_dir()) / "autostart" / "uptime.desktop"
        # The portal cannot be asked what it did last time, so Flatpak remembers it here.
        self._marker = marker_path or LOCAL_STATE_DIR / "autostart-enabled"
        self._flatpak = flatpak
        self._available = available
        self._portal = portal

    def is_available(self) -> bool:
        return self._available

    def is_enabled(self) -> bool:
        return self._available and (self._marker if self._flatpak else self._entry).exists()

    def set_enabled(self, enabled: bool) -> None:
        if self._flatpak:
            if not self._portal(enabled):
                raise OSError("The desktop refused to change the autostart setting")
            self._write(self._marker, "" if enabled else None)
            return
        executable = os.environ.get("APPIMAGE") or sys.executable
        entry = f'[Desktop Entry]\nType=Application\nName=Uptime\nExec="{executable}" {TRAY_FLAG}\n'
        self._write(self._entry, entry if enabled else None)

    @staticmethod
    def _write(path: Path, content: str | None) -> None:
        if content is None:
            path.unlink(missing_ok=True)
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
