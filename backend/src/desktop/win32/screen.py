import ctypes
from ctypes import wintypes

from src.desktop.win32.constants import SPI_GETWORKAREA


def work_area() -> tuple[int, int, int, int]:
    work = wintypes.RECT()
    ctypes.windll.user32.SystemParametersInfoW(SPI_GETWORKAREA, 0, ctypes.byref(work), 0)
    return work.left, work.top, work.right, work.bottom
