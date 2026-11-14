import pytest

from src.infrastructure.services.security.unlock_throttle import UnlockThrottle


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


def test_first_failures_are_free_then_delay_doubles_up_to_the_cap():
    throttle = UnlockThrottle()
    delays = []
    for _ in range(9):
        delays.append(throttle.delay_seconds())
        throttle.failures += 1

    assert delays == [0.0, 0.0, 0.0, 1.0, 2.0, 4.0, 8.0, 16.0, 30.0]


@pytest.mark.anyio
async def test_success_clears_the_failure_count(monkeypatch: pytest.MonkeyPatch):
    sleeps: list[float] = []

    async def fake_sleep(seconds: float) -> None:
        sleeps.append(seconds)

    monkeypatch.setattr("src.infrastructure.services.security.unlock_throttle.asyncio.sleep", fake_sleep)
    throttle = UnlockThrottle()
    throttle.failures = 4

    async with throttle.attempt() as attempt:
        attempt.succeeded()
    async with throttle.attempt():
        pass

    assert sleeps == [2.0]
    assert throttle.failures == 0


def test_old_failures_are_forgotten(monkeypatch: pytest.MonkeyPatch):
    now = [1000.0]
    monkeypatch.setattr("src.infrastructure.services.security.unlock_throttle.time.monotonic", lambda: now[0])
    throttle = UnlockThrottle()
    throttle.failures, throttle.last_failure = 5, now[0]
    assert throttle.delay_seconds() == 4.0

    now[0] += 16 * 60
    assert throttle.delay_seconds() == 0.0
    assert throttle.failures == 0
