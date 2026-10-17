import ctypes
import threading
from collections.abc import Callable
from ctypes import wintypes

_ERROR_ALREADY_EXISTS = 183
_INFINITE = 0xFFFFFFFF

_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)  # own handle: last-error capture is per-DLL
_kernel32.CreateMutexW.argtypes = (ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR)
_kernel32.CreateMutexW.restype = wintypes.HANDLE
_kernel32.CreateEventW.argtypes = (ctypes.c_void_p, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR)
_kernel32.CreateEventW.restype = wintypes.HANDLE
_kernel32.SetEvent.argtypes = (wintypes.HANDLE,)
_kernel32.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
_kernel32.WaitForSingleObject.restype = wintypes.DWORD

_mutex: int | None = None
_show_event: int | None = None


def acquire_single_instance(name: str) -> bool:
    global _mutex, _show_event
    _mutex = _kernel32.CreateMutexW(None, False, f"{name}.Mutex")
    is_first = ctypes.get_last_error() != _ERROR_ALREADY_EXISTS
    _show_event = _kernel32.CreateEventW(None, False, False, f"{name}.Show")
    if not is_first:
        _kernel32.SetEvent(_show_event)
    return is_first


def on_second_launch(callback: Callable[[], None]) -> None:
    event = _show_event

    def _wait() -> None:
        while _kernel32.WaitForSingleObject(event, _INFINITE) == 0:
            callback()

    threading.Thread(target=_wait, daemon=True, name="single-instance").start()
