import sys
import threading

import pystray
import webview

from src.desktop.api_client import call_api, is_setup_completed
from src.desktop.bridge.launch_api import LaunchApi
from src.desktop.server import BackendBoot, bind_open_socket
from src.desktop.tray.icon import announce_locked, build_tray_icon
from src.desktop.tray.images import as_locked, load_tray_image
from src.desktop.tray.text import TRAY_TITLE, TRAY_TITLE_LOCKED
from src.desktop.win32.single_instance import acquire_single_instance, on_second_launch
from src.desktop.window.geometry import MIN_SIZE, is_on_a_screen
from src.desktop.window.host import WindowHost
from src.desktop.window.session import WindowSession
from src.desktop.window.state_store import WindowStateStore


def main() -> None:
    if not acquire_single_instance("Local\\Uptime.SingleInstance"):
        return  # already running: the first instance was asked to show its window

    from src.application.common.constants.path import (
        BACKEND_DIR,
        DATA_DIR,
        FRONTEND_DIST_DIR,
        LOCAL_STATE_DIR,
    )
    from src.infrastructure.services.security.key_holder import key_holder
    from src.infrastructure.services.security.launch_token import get_launch_token
    from src.infrastructure.services.system.autostart_service import TRAY_FLAG
    from src.infrastructure.services.system.os_notifier import register_os_notification_sink
    from src.shared.configuration import get_config
    from src.shared.logger import logger

    config = get_config()
    api_host = config.network.host
    sock = bind_open_socket(api_host, config.network.port)
    port = sock.getsockname()[1]

    boot = BackendBoot(sock)
    boot.start()  # the window opens on a loading page while this finishes

    index_path = FRONTEND_DIST_DIR / "index.html"
    if not index_path.exists():
        raise RuntimeError(
            f"Frontend build not found at {index_path} — run .scripts/build_desktop.py first"
        )

    icon_path = BACKEND_DIR / "assets" / "icon.ico"
    app_base_url = f"http://{api_host}:{port}"
    session = WindowSession()
    store = WindowStateStore(LOCAL_STATE_DIR / "window.json", MIN_SIZE, is_on_a_screen)
    launch_api = LaunchApi(
        token=get_launch_token(),
        api_base_url=f"{app_base_url}/api/v1",
        data_dir=DATA_DIR,
        session=session,
        save_theme=store.save_theme,
    )
    host = WindowHost(config.general.name, f"{app_base_url}/", launch_api, session, store, boot)

    # region Tray

    def _unlock_from_tray() -> None:
        token = launch_api.get_token()
        status = call_api("GET", app_base_url, token, "/vault/status", 3.0)
        if status is None or status.get("unlockMethod") != "windows":
            host.show()
            return
        if call_api("POST", app_base_url, token, "/vault/unlock/windows", 300.0) is None:
            tray_icon.notify("Windows could not confirm it is you, so Uptime is still locked.", "Uptime")

    def _can_lock() -> bool:
        status = call_api("GET", app_base_url, launch_api.get_token(), "/vault/status", 1.0)
        return bool(status and status.get("isProtected"))

    def _lock_from_tray() -> None:
        call_api("POST", app_base_url, launch_api.get_token(), "/vault/lock", 5.0)

    def _quit_app() -> None:
        boot.stop()
        host.quit()

    tray_image = load_tray_image(icon_path)
    locked_tray_image = as_locked(tray_image)
    tray_icon = build_tray_icon(
        tray_image,
        host.show,
        _quit_app,
        lambda: not key_holder.is_unlocked(),
        _can_lock,
        _unlock_from_tray,
        _lock_from_tray,
    )

    tray_requested = TRAY_FLAG in sys.argv[1:]
    if tray_requested:
        boot.ready.wait()  # only the tray start needs the backend before deciding to show a window
    setup_completed = (
        is_setup_completed(app_base_url, launch_api.get_token()) if tray_requested and not boot.failed else None
    )
    start_in_tray = tray_requested and bool(setup_completed)
    logger.info(
        "Starting {mode} (tray flag: {flag}, setup completed: {setup})",
        mode="in the tray" if start_in_tray else "with the window",
        flag=tray_requested,
        setup=setup_completed,
    )

    def _on_vault_lock_state(is_unlocked: bool) -> None:
        tray_icon.title = TRAY_TITLE if is_unlocked else TRAY_TITLE_LOCKED
        tray_icon.icon = tray_image if is_unlocked else locked_tray_image
        tray_icon.update_menu()

        if not is_unlocked and not host.is_window_open and not host.is_lock_silent:
            announce_locked(tray_icon)

    def _on_tray_ready(icon: pystray.Icon) -> None:
        icon.visible = True
        register_os_notification_sink(lambda title, message: icon.notify(message, title))
        if not key_holder.is_unlocked():
            icon.title = TRAY_TITLE_LOCKED
            icon.icon = locked_tray_image
            if start_in_tray:
                announce_locked(icon)

    key_holder.add_listener(_on_vault_lock_state)
    threading.Thread(
        target=tray_icon.run, kwargs={"setup": _on_tray_ready}, daemon=True, name="tray-icon"
    ).start()

    # endregion

    on_second_launch(host.show)
    if not start_in_tray:
        host.show()

    webview_storage = LOCAL_STATE_DIR / "webview"
    while True:
        host.wait_until_reopen_requested()  # idle in the tray until the window is wanted or we quit
        if host.quitting.is_set():
            break
        host.create_window()
        webview.start(
            icon=str(icon_path) if icon_path.exists() else None,
            private_mode=False,
            storage_path=str(webview_storage),
        )
        if not host.quitting.is_set():
            host.lock_vault_for_window_close()

    tray_icon.stop()
    boot.stop()
    logger.info("Desktop app shut down")
