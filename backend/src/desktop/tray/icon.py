import threading
from collections.abc import Callable

import pystray
from PIL import Image

from src.desktop.win32.constants import WM_RBUTTONUP
from src.desktop.win32.menu import apply_menu_theme, track_popup_menu

TRAY_TITLE = "Uptime"
TRAY_TITLE_LOCKED = "Uptime — locked"


class _TrayIcon(pystray.Icon):
    def _on_notify(self, wparam: int, lparam: int) -> None:
        if lparam == WM_RBUTTONUP:
            self._update_menu()  # lock/unlock entries depend on the vault's state right now
        if not (lparam == WM_RBUTTONUP and self._menu_handle):
            super()._on_notify(wparam, lparam)
            return

        from src.shared.logger import logger

        hmenu, descriptors = self._menu_handle
        apply_menu_theme()
        index = track_popup_menu(self._menu_hwnd, hmenu)
        logger.debug("Tray menu closed with selection {index}", index=index)
        if index > 0:
            try:
                descriptors[index - 1](self)
            except Exception:
                logger.exception("Tray menu action {index} failed", index=index)


def announce_locked(icon: pystray.Icon) -> None:
    icon.notify(
        "Open Uptime and unlock it to resume checks that use stored credentials and email notifications. Choose Unlock from the tray menu.",
        "Uptime is locked",
    )


def build_tray_icon(
    image: Image.Image,
    on_open: Callable[[], None],
    on_quit: Callable[[], None],
    is_locked: Callable[[], bool],
    can_lock: Callable[[], bool],
    unlock: Callable[[], None],
    lock: Callable[[], None],
) -> pystray.Icon:

    def _open(_icon: pystray.Icon, _item: pystray.MenuItem) -> None:
        on_open()

    def _quit(icon: pystray.Icon, _item: pystray.MenuItem) -> None:
        icon.stop()
        on_quit()

    def _unlock(_icon: pystray.Icon, _item: pystray.MenuItem) -> None:
        threading.Thread(target=unlock, daemon=True, name="tray-unlock").start()

    def _lock(_icon: pystray.Icon, _item: pystray.MenuItem) -> None:
        threading.Thread(target=lock, daemon=True, name="tray-lock").start()

    menu = pystray.Menu(
        pystray.MenuItem("Open Uptime", _open, default=True),
        pystray.MenuItem("Unlock", _unlock, visible=lambda _item: is_locked()),
        pystray.MenuItem("Lock", _lock, visible=lambda _item: not is_locked() and can_lock()),
        pystray.MenuItem("Quit", _quit),
    )
    return _TrayIcon("uptime", image, TRAY_TITLE, menu)
