import ctypes
from ctypes import wintypes

from src.desktop.win32.constants import TPM_BOTTOMALIGN, TPM_RETURNCMD, TPM_RIGHTALIGN, WM_NULL
from src.desktop.win32.user32 import kernel32, user32

_APP_MODE_ALLOW_DARK = 1  # PreferredAppMode: follow the system's "app mode" setting
_UXTHEME_SET_PREFERRED_APP_MODE = 135
_UXTHEME_FLUSH_MENU_THEMES = 136


def apply_menu_theme() -> None:
    try:
        uxtheme = ctypes.WinDLL("uxtheme")
        set_preferred_app_mode = ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_int)(
            (_UXTHEME_SET_PREFERRED_APP_MODE, uxtheme)
        )
        flush_menu_themes = ctypes.WINFUNCTYPE(None)((_UXTHEME_FLUSH_MENU_THEMES, uxtheme))
        set_preferred_app_mode(_APP_MODE_ALLOW_DARK)
        flush_menu_themes()
    except (OSError, AttributeError):
        return


def track_popup_menu(owner: int, hmenu: int) -> int:
    foreground = user32.GetForegroundWindow()
    this_thread = kernel32.GetCurrentThreadId()
    foreground_thread = user32.GetWindowThreadProcessId(foreground, None) if foreground else 0
    attached = bool(
        foreground_thread
        and foreground_thread != this_thread
        and user32.AttachThreadInput(this_thread, foreground_thread, True)
    )
    try:
        user32.SetForegroundWindow(owner)
    finally:
        if attached:
            user32.AttachThreadInput(this_thread, foreground_thread, False)

    point = wintypes.POINT()
    user32.GetCursorPos(ctypes.byref(point))
    index = user32.TrackPopupMenuEx(
        hmenu, TPM_RIGHTALIGN | TPM_BOTTOMALIGN | TPM_RETURNCMD, point.x, point.y, owner, None,
    )
    user32.PostMessageW(owner, WM_NULL, 0, 0)
    return index
