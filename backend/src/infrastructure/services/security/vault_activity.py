import time
from collections.abc import Callable


class VaultActivity:
    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._last_activity = clock()

    def touch(self) -> None:
        self._last_activity = self._clock()

    def idle_seconds(self, unlocked_at: float | None) -> float:
        reference = max(self._last_activity, unlocked_at or 0.0)
        return self._clock() - reference


vault_activity = VaultActivity()
