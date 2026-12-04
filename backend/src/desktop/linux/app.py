"""Linux desktop entry point (pywebview on Qt). The Windows one is `src/desktop/app.py`."""

import os
import signal
import subprocess
import sys
import threading

assert sys.platform != "win32"  # Linux only; also tells the type checker on Windows

os.environ.setdefault("QT_API", "pyside6")  # PySide6 is LGPL; PyQt is GPL or commercial

import webview
import webview.platforms.qt  # noqa: F401 — QtWebEngine must be imported before the QApplication exists
from PySide6.QtWidgets import QApplication

from src.desktop.api_client import call_api, is_setup_completed
from src.desktop.linux.notifications import send_notification
from src.desktop.linux.qt_shell import GuiThread, Tray
from src.desktop.linux.single_instance import SingleInstance, runtime_dir
from src.desktop.linux.window import LinuxLaunchApi, LinuxWindow
from src.desktop.server import BackendBoot, bind_open_socket
from src.desktop.tray.images import as_locked, load_tray_image
from src.desktop.tray.text import LOCKED_MESSAGE, LOCKED_TITLE, TRAY_TITLE, TRAY_TITLE_LOCKED
from src.desktop.window.geometry import MIN_SIZE, fit_window_to_screen, is_on_a_screen, primary_screen_size
from src.desktop.window.loading import build_error_html, build_loading_html
from src.desktop.window.session import WindowSession
from src.desktop.window.state_store import WindowStateStore

DESKTOP_FILE_NAME = "io.github.oabdallat.Uptime"  # ties the window and its icon to the .desktop entry


def _open_folder(path: str) -> bool:
    try:
        subprocess.Popen(["xdg-open", path])  # noqa: S603, S607 — fixed local path
    except OSError:
        return False
    return True


async def _is_vault_protected() -> bool:
    from src.application.queries.vault import GetVaultStatusQuery, GetVaultStatusQueryHandler
    from src.infrastructure.database import core as db_core
    from src.infrastructure.repositories.app_vault_repository import SQLAppVaultRepository

    async with db_core.SessionLocal() as db:
        return (await GetVaultStatusQueryHandler(SQLAppVaultRepository(db)).handle(GetVaultStatusQuery())).is_protected


def main() -> None:
    instance = SingleInstance(runtime_dir())
    if not instance.acquire():
        return  # already running: the first instance was asked to show its window

    from src.application.common.constants.path import BACKEND_DIR, DATA_DIR, FRONTEND_DIST_DIR, LOCAL_STATE_DIR
    from src.infrastructure.services.security.key_holder import key_holder
    from src.infrastructure.services.security.launch_token import get_launch_token
    from src.infrastructure.services.system.autostart_service import TRAY_FLAG
    from src.infrastructure.services.system.os_notifier import register_os_notification_sink
    from src.shared.configuration import get_config
    from src.shared.logger import logger

    if not (FRONTEND_DIST_DIR / "index.html").exists():
        raise RuntimeError(f"Frontend build not found in {FRONTEND_DIST_DIR} — build it first (see docs/linux.md)")

    config = get_config()
    sock = bind_open_socket(config.network.host, config.network.port)
    base_url = f"http://{config.network.host}:{sock.getsockname()[1]}"
    # shortcut: an unanswered keyring prompt holds startup; past this the window reports a failed start.
    boot = BackendBoot(sock, ready_timeout_seconds=300.0)
    boot.start()  # the window opens on a loading page while this finishes

    existing = QApplication.instance()
    app = existing if isinstance(existing, QApplication) else QApplication(sys.argv)
    app.setApplicationName(config.general.name)
    app.setDesktopFileName(DESKTOP_FILE_NAME)
    app.setQuitOnLastWindowClosed(False)

    gui = GuiThread()
    store = WindowStateStore(LOCAL_STATE_DIR / "window.json", MIN_SIZE, is_on_a_screen)
    hiding = threading.Event()  # set while the close-the-window policy locks the vault: no announcement

    def _lock_after_hide() -> None:
        def _lock() -> None:
            from src.infrastructure.database.core import run_in_isolated_loop
            from src.infrastructure.tasks.vault_auto_lock_executor import lock_vault_on_window_close

            hiding.set()
            try:
                run_in_isolated_loop(lock_vault_on_window_close)
            except Exception:
                logger.exception("Could not apply the lock-on-window-close policy")
            finally:
                hiding.clear()
            if not key_holder.is_unlocked():
                host.window.load_url(f"{base_url}/")  # drop anything decrypted that is still on the page

        threading.Thread(target=_lock, daemon=True, name="lock-on-hide").start()

    host = LinuxWindow(gui, store, Tray.is_available, _lock_after_hide)

    def _lock_from_tray() -> None:
        def _lock() -> None:
            call_api("POST", base_url, get_launch_token(), "/vault/lock", 5.0)
            host.window.load_url(f"{base_url}/")

        threading.Thread(target=_lock, daemon=True, name="tray-lock").start()

    icon_path = BACKEND_DIR / "assets" / "icon.ico"
    image = load_tray_image(icon_path)
    tray = Tray(
        image,
        as_locked(image),
        host.show,
        host.quit,
        lambda: not key_holder.is_unlocked(),
        _lock_from_tray,
    )

    def _on_vault_lock_state(is_unlocked: bool) -> None:
        def _apply() -> None:
            tray.set_locked(not is_unlocked, TRAY_TITLE if is_unlocked else TRAY_TITLE_LOCKED)
            if not is_unlocked and not host.visible and not hiding.is_set():
                try:
                    send_notification(LOCKED_TITLE, LOCKED_MESSAGE)
                except OSError as error:
                    logger.warning("{error}", error=error)

        gui.post(_apply)

    key_holder.add_listener(_on_vault_lock_state)
    register_os_notification_sink(send_notification)
    tray.show()

    # Starting hidden needs somewhere to be opened from again, so only with a tray (and a finished setup).
    start_in_tray = False
    if TRAY_FLAG in sys.argv[1:] and Tray.is_available():
        boot.ready.wait()
        start_in_tray = not boot.failed and is_setup_completed(base_url, get_launch_token())

    api = LinuxLaunchApi(
        host,
        _open_folder,
        token=get_launch_token(),
        api_base_url=f"{base_url}/api/v1",
        data_dir=DATA_DIR,
        session=WindowSession(),
        save_theme=store.save_theme,
    )
    (width, height), min_size = fit_window_to_screen()
    saved = store.load(primary_screen_size())
    if saved:
        width, height = saved.size
        min_size = (min(min_size[0], width), min(min_size[1], height))
    position = saved.position if saved else None
    app_ready = boot.ready.is_set() and not boot.failed
    theme = store.load_theme()
    window = webview.create_window(
        config.general.name,
        url=f"{base_url}/" if app_ready else None,
        html=None if app_ready else (build_error_html(theme) if boot.failed else build_loading_html(theme)),
        js_api=api,
        width=width,
        height=height,
        x=position[0] if position else None,
        y=position[1] if position else None,
        min_size=min_size,
        frameless=True,  # the title bar and resize edges are drawn by the frontend
        easy_drag=False,
        hidden=start_in_tray,
    )
    if window is None:
        raise RuntimeError("webview.create_window() failed to create a window")
    host.window = window
    api._session.window = window  # for the file dialogs

    def _on_shown() -> None:
        if start_in_tray:
            host.maximize_on_show = bool(saved and saved.maximized)
            return  # pywebview reports a hidden window as shown once
        host.visible = True
        if saved and saved.maximized:
            gui.post(lambda: host.native.showMaximized())

    window.events.shown += _on_shown
    window.events.closing += host.on_closing

    def _watch_protection() -> None:
        # Setting a password changes no lock state, so ask. Not over HTTP: that would count as vault
        # activity and keep auto-lock from ever firing.
        from src.infrastructure.database.core import run_in_isolated_loop

        boot.ready.wait()
        while not boot.failed:
            try:
                protected = run_in_isolated_loop(_is_vault_protected)
                gui.post(lambda value=protected: tray.set_can_lock(value))
            except Exception:  # e.g. mid-restore; the next round asks again
                logger.debug("Could not read the vault's protection state")
            if host.quitting.wait(3.0):
                return

    def _after_start() -> None:
        instance.on_second_launch(host.show)
        threading.Thread(target=_watch_protection, daemon=True, name="tray-protection").start()
        if app_ready:
            return
        boot.ready.wait()
        if host.quitting.is_set():
            return
        if boot.failed:
            window.load_html(build_error_html(store.load_theme()))
        else:
            window.load_url(f"{base_url}/")

    app.commitDataRequest.connect(lambda _manager: host.session_is_ending())  # never block a log-out
    signal.signal(signal.SIGTERM, lambda *_: host.quit())

    webview.start(
        _after_start,
        gui="qt",
        icon=str(icon_path) if icon_path.exists() else None,
        private_mode=False,
        storage_path=str(LOCAL_STATE_DIR / "webview"),
    )
    tray.hide()
    boot.stop()
    logger.info("Desktop app shut down")
