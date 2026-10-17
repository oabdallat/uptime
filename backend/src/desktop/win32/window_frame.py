import ctypes
from ctypes import wintypes
from typing import Any

from src.desktop.win32.constants import (
    GWL_STYLE,
    GWLP_WNDPROC,
    SM_CXPADDEDBORDER,
    SM_CXSIZEFRAME,
    SM_CYSIZEFRAME,
    SWP_FRAMECHANGED,
    SWP_NOACTIVATE,
    SWP_NOMOVE,
    SWP_NOSIZE,
    SWP_NOZORDER,
    WM_NCCALCSIZE,
    WS_CAPTION,
    WS_MAXIMIZEBOX,
    WS_MINIMIZEBOX,
    WS_SYSMENU,
    WS_THICKFRAME,
)
from src.desktop.win32.user32 import user32

_WNDPROC = ctypes.WINFUNCTYPE(
    ctypes.c_ssize_t, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM
)


def enable_native_window_animations(hwnd: int) -> Any:
    previous_proc = user32.GetWindowLongPtrW(hwnd, GWLP_WNDPROC)
    if not previous_proc:
        return None

    def window_proc(hwnd_: int, message: int, wparam: int, lparam: int) -> int:
        if message == WM_NCCALCSIZE and wparam:
            if user32.IsZoomed(hwnd_):
                # Windows maximizes a framed window past the screen by the border width; pull it back
                dpi = user32.GetDpiForWindow(hwnd_) or 96
                padding = user32.GetSystemMetricsForDpi(SM_CXPADDEDBORDER, dpi)
                proposed = ctypes.cast(lparam, ctypes.POINTER(wintypes.RECT)).contents
                proposed.left += user32.GetSystemMetricsForDpi(SM_CXSIZEFRAME, dpi) + padding
                proposed.right -= user32.GetSystemMetricsForDpi(SM_CXSIZEFRAME, dpi) + padding
                proposed.top += user32.GetSystemMetricsForDpi(SM_CYSIZEFRAME, dpi) + padding
                proposed.bottom -= user32.GetSystemMetricsForDpi(SM_CYSIZEFRAME, dpi) + padding
            return 0  # the rest of the window is client area: no title bar, no border
        return user32.CallWindowProcW(previous_proc, hwnd_, message, wparam, lparam)

    proc = _WNDPROC(window_proc)
    user32.SetWindowLongPtrW(hwnd, GWLP_WNDPROC, ctypes.cast(proc, ctypes.c_void_p).value or previous_proc)
    user32.SetWindowLongPtrW(
        hwnd,
        GWL_STYLE,
        user32.GetWindowLongPtrW(hwnd, GWL_STYLE)
        | WS_CAPTION | WS_THICKFRAME | WS_SYSMENU | WS_MINIMIZEBOX | WS_MAXIMIZEBOX,
    )
    user32.SetWindowPos(  # make Windows re-read the styles
        hwnd, None, 0, 0, 0, 0,
        SWP_NOMOVE | SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE | SWP_FRAMECHANGED,
    )
    return proc
