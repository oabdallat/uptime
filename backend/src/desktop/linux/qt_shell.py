"""The Qt side of the Linux shell: window actions and the tray icon. Everything here runs on the GUI thread.

Other threads (js_api calls, the backend, the single-instance listener) go through `post`.
"""

import io
from collections.abc import Callable
from typing import Any
import sys

assert sys.platform != "win32"  # Linux only; also tells the type checker on Windows

from PIL import Image
from PySide6.QtCore import QObject, Qt, Signal, Slot
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from src.desktop.tray.text import TRAY_TITLE

_L, _R, _T, _B = Qt.Edge.LeftEdge, Qt.Edge.RightEdge, Qt.Edge.TopEdge, Qt.Edge.BottomEdge
EDGES = {
    "left": _L,
    "right": _R,
    "top": _T,
    "bottom": _B,
    "top-left": _T | _L,
    "top-right": _T | _R,
    "bottom-left": _B | _L,
    "bottom-right": _B | _R,
}


class GuiThread(QObject):
    """Create it on the GUI thread; `post` then runs a callable there from any thread."""

    _posted = Signal(object)

    def __init__(self) -> None:
        super().__init__()
        self._posted.connect(self._run, Qt.ConnectionType.QueuedConnection)

    def post(self, action: Callable[[], Any]) -> None:
        self._posted.emit(action)

    @Slot(object)
    def _run(self, action: Callable[[], Any]) -> None:
        action()


def to_qicon(image: Image.Image) -> QIcon:
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    pixmap = QPixmap()
    pixmap.loadFromData(buffer.getvalue())
    return QIcon(pixmap)


class Tray:
    def __init__(
        self,
        image: Image.Image,
        locked_image: Image.Image,
        on_open: Callable[[], None],
        on_quit: Callable[[], None],
        is_locked: Callable[[], bool],
        lock: Callable[[], None],
    ) -> None:
        self._can_lock = False
        self._icon_open = to_qicon(image)
        self._icon_locked = to_qicon(locked_image)
        self._icon = QSystemTrayIcon(self._icon_open)
        self._icon.setToolTip(TRAY_TITLE)
        self._menu = QMenu()
        self._menu.addAction("Open Uptime", on_open)
        unlock_action = self._menu.addAction("Unlock", on_open)  # unlocking needs the password page
        lock_action = self._menu.addAction("Lock", lock)
        self._menu.addAction("Quit", on_quit)

        def _refresh() -> None:  # the entries depend on the vault's state right now
            locked = is_locked()
            unlock_action.setVisible(locked)
            lock_action.setVisible(not locked and self._can_lock)

        _refresh()
        self._menu.aboutToShow.connect(_refresh)
        self._refresh = _refresh
        self._icon.setContextMenu(self._menu)
        clicks = (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick)
        self._icon.activated.connect(lambda reason: on_open() if reason in clicks else None)

    def show(self) -> None:
        self._icon.show()  # Qt adds it later by itself if the tray appears after sign-in

    def hide(self) -> None:
        self._icon.hide()

    def set_locked(self, locked: bool, title: str) -> None:
        self._icon.setIcon(self._icon_locked if locked else self._icon_open)
        self._icon.setToolTip(title)
        self._refresh()  # some desktops (D-Bus menus) never send aboutToShow

    def set_can_lock(self, can_lock: bool) -> None:
        if can_lock != self._can_lock:
            self._can_lock = can_lock
            self._refresh()

    @staticmethod
    def is_available() -> bool:
        return QSystemTrayIcon.isSystemTrayAvailable()
