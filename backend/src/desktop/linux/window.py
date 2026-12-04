"""The one window of the Linux shell. It is hidden rather than destroyed, because the tray needs Qt running."""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from typing import TYPE_CHECKING, Any
import sys

assert sys.platform != "win32"  # Linux only; also tells the type checker on Windows

from PySide6.QtGui import QGuiApplication

from src.desktop.bridge.launch_api import LaunchApi
from src.desktop.linux.qt_shell import EDGES, GuiThread

if TYPE_CHECKING:
    from src.desktop.window.state_store import WindowStateStore


SESSION_END_SECONDS = 60.0


class LinuxWindow:
    def __init__(
        self,
        gui: GuiThread,
        store: WindowStateStore,
        has_tray: Callable[[], bool],
        after_hide: Callable[[], None],
    ) -> None:
        self._gui = gui
        self._store = store
        self._has_tray = has_tray
        self._after_hide = after_hide
        self.window: Any = None  # the pywebview Window, set right after it is created
        self.quitting = threading.Event()
        self.visible = False
        self.maximize_on_show = False  # set when starting in the tray
        self._session_ending_until = 0.0

    @property
    def native(self) -> Any:
        return self.window.native if self.window is not None else None

    # region Any thread

    def show(self) -> None:
        self._gui.post(self._show)

    def close(self) -> None:
        """The window's close button: to the tray, or quit when there is no tray to come back from."""
        self._gui.post(self._close)

    def quit(self) -> None:
        self._gui.post(self._quit)

    def toggle_maximize(self) -> bool:
        native = self.native
        if native is None:
            return False
        maximize = not native.isMaximized()
        self._gui.post(native.showMaximized if maximize else native.showNormal)
        return maximize

    def is_maximized(self) -> bool:
        return self.native is not None and self.native.isMaximized()

    def begin_drag(self) -> None:
        # The compositor moves the window: Wayland does not let a window position itself.
        self._gui.post(lambda: self.native.windowHandle().startSystemMove())

    def begin_resize(self, edge: str) -> None:
        qt_edge = EDGES.get(edge)
        if qt_edge is None or self.is_maximized():
            return
        self._gui.post(lambda: self.native.windowHandle().startSystemResize(qt_edge))

    # endregion

    # region GUI thread

    def session_is_ending(self) -> None:
        """Lets closes through for a while only, because a log-out can be cancelled."""
        # shortcut: closing within a minute of cancelling still quits; Qt has no "log-out cancelled" signal.
        self._session_ending_until = time.monotonic() + SESSION_END_SECONDS

    def on_closing(self) -> bool | None:
        """pywebview's `closing` event; False cancels the close."""
        self._save_state()
        ending = time.monotonic() < self._session_ending_until
        if self.quitting.is_set() or ending or not self._has_tray():
            self.quitting.set()
            return None
        self._hide()
        return False

    def _show(self) -> None:
        native = self.native
        if native is None:
            return
        if self.maximize_on_show:
            self.maximize_on_show = False
            native.showMaximized()
        elif native.isMinimized():
            native.showNormal()
        else:
            native.show()
        native.raise_()
        native.activateWindow()
        self.visible = True

    def _hide(self) -> None:
        self.native.hide()
        self.visible = False
        self._after_hide()

    def _close(self) -> None:
        if self.native is not None:
            self.native.close()  # ends up in on_closing

    def _quit(self) -> None:
        self.quitting.set()
        if self.native is None:
            QGuiApplication.quit()
            return
        self.native.close()

    def _save_state(self) -> None:
        native = self.native
        if native is None or not self.visible:
            return  # never shown, or already saved when it was hidden
        maximized = native.isMaximized()
        geometry = native.normalGeometry() if maximized else native.geometry()
        size = (geometry.width(), geometry.height()) if geometry.width() > 0 else None
        wayland = QGuiApplication.platformName().startswith("wayland")  # positions are unknown there
        position = None if wayland or size is None else (geometry.x(), geometry.y())
        self._store.save(size, position, maximized)

    # endregion


class LinuxLaunchApi(LaunchApi):
    """The same js_api as Windows, with the window controls done through Qt."""

    def __init__(self, window: LinuxWindow, open_folder: Callable[[str], bool], **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self._linux_window = window
        self._open_folder = open_folder

    def open_data_folder(self) -> bool:
        return self._data_dir.exists() and self._open_folder(str(self._data_dir))

    def window_toggle_maximize(self) -> bool:
        return self._linux_window.toggle_maximize()

    def window_is_maximized(self) -> bool:
        return self._linux_window.is_maximized()

    def window_close(self) -> None:
        self._linux_window.close()

    def window_begin_drag(self) -> None:
        self._linux_window.begin_drag()

    def window_begin_resize(self, edge: str) -> None:
        self._linux_window.begin_resize(edge)
