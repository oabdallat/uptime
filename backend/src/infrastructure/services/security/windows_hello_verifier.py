import asyncio
import ctypes
import sys
from ctypes import wintypes

from src.application.interfaces.i_windows_verifier import IWindowsVerifier, WindowsVerification
from src.shared.logger import logger

_PROMPT_WINDOW_CLASS = "Credential Dialog Xaml Host"
_PROMPT_POLL_SECONDS = 0.1
_PROMPT_POLL_ATTEMPTS = 100  # gives up after ~10 s; the prompt shows up within a second or so

_HWND_TOPMOST = wintypes.HWND(-1)
_SWP_NOSIZE = 0x0001
_SWP_NOMOVE = 0x0002
_SWP_SHOWWINDOW = 0x0040
_VK_MENU = 0x12
_KEYEVENTF_KEYUP = 0x0002


class WindowsHelloVerifier(IWindowsVerifier):
    async def is_available(self) -> bool:
        if sys.platform != "win32":
            return False
        try:
            from winrt.windows.security.credentials.ui import (
                UserConsentVerifier,
                UserConsentVerifierAvailability,
            )

            availability = await UserConsentVerifier.check_availability_async()
        except Exception as exc:
            logger.warning("Could not ask Windows whether Hello is available: {error}", error=exc)
            return False
        return availability == UserConsentVerifierAvailability.AVAILABLE

    async def verify(self, reason: str) -> WindowsVerification:
        if not await self.is_available():
            return "unavailable"
        try:
            from winrt.windows.security.credentials.ui import (
                UserConsentVerificationResult,
                UserConsentVerifier,
            )

            operation = UserConsentVerifier.request_verification_async(reason)
            raiser = asyncio.create_task(_bring_prompt_to_front())
            try:
                result = await operation
            finally:
                raiser.cancel()
        except Exception as exc:
            logger.warning("The Windows Hello prompt failed: {error}", error=exc)
            return "unavailable"

        if result == UserConsentVerificationResult.VERIFIED:
            return "verified"
        if result in (
            UserConsentVerificationResult.CANCELED,
            UserConsentVerificationResult.RETRIES_EXHAUSTED,
        ):
            return "denied"
        logger.warning("Windows Hello could not verify the user: {result}", result=result)
        return "unavailable"


# region Prompt visibility

async def _bring_prompt_to_front() -> None:
    for _ in range(_PROMPT_POLL_ATTEMPTS):
        await asyncio.sleep(_PROMPT_POLL_SECONDS)
        if _raise_prompt_window():
            return
    logger.debug("The Windows Hello prompt window was not found, so it was left where it opened")


def _raise_prompt_window() -> bool:
    user32 = ctypes.windll.user32
    user32.IsWindowVisible.argtypes = [wintypes.HWND]
    user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.SetWindowPos.argtypes = [
        wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        wintypes.UINT,
    ]
    user32.SetForegroundWindow.argtypes = [wintypes.HWND]
    found: list[int] = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def visit(hwnd: int, _lparam: int) -> bool:
        if user32.IsWindowVisible(hwnd):
            name = ctypes.create_unicode_buffer(64)
            user32.GetClassNameW(hwnd, name, 64)
            if name.value == _PROMPT_WINDOW_CLASS:
                found.append(hwnd)
        return True

    user32.EnumWindows(visit, 0)
    for hwnd in found:
        user32.SetWindowPos(
            hwnd, _HWND_TOPMOST, 0, 0, 0, 0, _SWP_NOMOVE | _SWP_NOSIZE | _SWP_SHOWWINDOW
        )
        user32.keybd_event(_VK_MENU, 0, 0, 0)
        user32.keybd_event(_VK_MENU, 0, _KEYEVENTF_KEYUP, 0)
        user32.SetForegroundWindow(hwnd)
    return bool(found)

# endregion Prompt visibility
