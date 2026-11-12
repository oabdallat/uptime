import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

_FREE_ATTEMPTS = 3
_MAX_DELAY_SECONDS = 30.0


class UnlockAttempt:
    def __init__(self, throttle: "UnlockThrottle") -> None:
        self._throttle = throttle

    def failed(self) -> None:
        self._throttle.failures += 1

    def succeeded(self) -> None:
        self._throttle.failures = 0


class UnlockThrottle:
    def __init__(self) -> None:
        self.failures = 0
        self._lock = asyncio.Lock()

    def delay_seconds(self) -> float:
        if self.failures < _FREE_ATTEMPTS:
            return 0.0
        return min(2.0 ** (self.failures - _FREE_ATTEMPTS), _MAX_DELAY_SECONDS)

    def reset(self) -> None:
        self.failures = 0

    @asynccontextmanager
    async def attempt(self) -> AsyncIterator[UnlockAttempt]:
        async with self._lock:
            delay = self.delay_seconds()
            if delay:
                await asyncio.sleep(delay)
            yield UnlockAttempt(self)


unlock_throttle = UnlockThrottle()

login_throttle = UnlockThrottle()
