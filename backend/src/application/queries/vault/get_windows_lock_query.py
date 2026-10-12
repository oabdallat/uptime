from __future__ import annotations

from dataclasses import dataclass

from src.application.dto.vault.responses import WindowsLockDTO
from src.application.interfaces.i_windows_verifier import IWindowsVerifier


@dataclass(frozen=True)
class GetWindowsLockQuery:
    pass


class GetWindowsLockQueryHandler:
    def __init__(self, verifier: IWindowsVerifier) -> None:
        self._verifier = verifier

    async def handle(self, _: GetWindowsLockQuery) -> WindowsLockDTO:
        return WindowsLockDTO(is_available=await self._verifier.is_available())
