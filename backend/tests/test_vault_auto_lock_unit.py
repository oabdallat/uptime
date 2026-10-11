import time

import pytest
from cryptography.fernet import Fernet

from src.application.common.app_configurations.security_settings import AutoLockMode, SecuritySettings
from src.domain.entities.aggregates.app_vault.app_vault import AppVault
from src.infrastructure.repositories.app_configuration_repository import SQLAppConfigurationRepository
from src.infrastructure.repositories.app_vault_repository import SQLAppVaultRepository
from src.infrastructure.services.app_configuration_service import AppConfigurationService
from src.infrastructure.services.security.cryptography_service import CryptographyService
from src.infrastructure.services.security.key_holder import KeyHolder, key_holder
from src.infrastructure.services.security.vault_activity import VaultActivity
from src.infrastructure.tasks import vault_auto_lock_executor


class _Clock:
    def __init__(self) -> None:
        self.now = time.monotonic()

    def __call__(self) -> float:
        return self.now


# region KeyHolder listeners

class TestKeyHolderListeners:
    def test_listener_hears_lock_and_unlock_transitions(self):
        holder = KeyHolder()
        events: list[bool] = []
        holder.add_listener(events.append)

        holder.set_key(Fernet.generate_key())
        holder.clear()

        assert events == [True, False]

    def test_listener_is_not_called_when_state_does_not_change(self):
        holder = KeyHolder()
        events: list[bool] = []
        holder.add_listener(events.append)

        holder.clear()  # already locked
        holder.set_key(Fernet.generate_key())
        holder.set_key(Fernet.generate_key())  # re-key while unlocked

        assert events == [True]

    def test_a_failing_listener_does_not_break_the_others(self):
        holder = KeyHolder()
        events: list[bool] = []

        def boom(_: bool) -> None:
            raise RuntimeError("listener bug")

        holder.add_listener(boom)
        holder.add_listener(events.append)
        holder.set_key(Fernet.generate_key())

        assert events == [True]
        assert holder.is_unlocked()

    def test_unlocked_at_tracks_the_current_key(self):
        holder = KeyHolder()
        assert holder.unlocked_at() is None
        holder.set_key(Fernet.generate_key())
        assert holder.unlocked_at() is not None
        holder.clear()
        assert holder.unlocked_at() is None

# endregion KeyHolder listeners


# region VaultActivity

class TestVaultActivity:
    def test_idle_time_counts_from_the_last_activity(self):
        clock = _Clock()
        activity = VaultActivity(clock)
        clock.now += 120
        activity.touch()
        clock.now += 30

        assert activity.idle_seconds(unlocked_at=None) == 30

    def test_unlocking_resets_the_idle_clock(self):
        clock = _Clock()
        activity = VaultActivity(clock)
        clock.now += 600
        unlocked_at = clock.now  # unlocked just now, no other activity yet
        clock.now += 10

        assert activity.idle_seconds(unlocked_at) == 10

# endregion VaultActivity


# region Executor

@pytest.fixture
def preserve_key_holder():
    was_unlocked = key_holder.is_unlocked()
    dek = key_holder.require_dek() if was_unlocked else None
    yield
    if dek is not None:
        key_holder.set_key(dek)
    else:
        key_holder.clear()


async def _seed(session_factory, *, protected: bool, mode: AutoLockMode, minutes: int = 5) -> None:
    async with session_factory() as db:
        vault = AppVault.create_unprotected(wrapped_dek="wrapped", key_check="check")
        if protected:
            vault.setup_password(
                wrapped_dek="wrapped",
                key_check="check",
                kdf_salt=b"salt",
                time_cost=1,
                memory_cost_kib=8,
                parallelism=1,
            )
        await SQLAppVaultRepository(db).save(vault)
        await AppConfigurationService(
            repository=SQLAppConfigurationRepository(db), cryptography=CryptographyService()
        ).save_settings(SecuritySettings(vault_auto_lock_mode=mode, vault_auto_lock_minutes=minutes))


@pytest.fixture
def clock_and_activity():
    clock = _Clock()
    return clock, VaultActivity(clock)


@pytest.mark.anyio
async def test_idle_vault_is_locked_after_the_configured_minutes(
    db_session, session_factory, preserve_key_holder, clock_and_activity
):
    await _seed(session_factory, protected=True, mode="after_idle", minutes=5)
    clock, activity = clock_and_activity
    key_holder.set_key(Fernet.generate_key())

    clock.now += 4 * 60
    assert await vault_auto_lock_executor.lock_vault_if_idle(activity) is False
    assert key_holder.is_unlocked()

    clock.now += 2 * 60
    assert await vault_auto_lock_executor.lock_vault_if_idle(activity) is True
    assert not key_holder.is_unlocked()


@pytest.mark.anyio
async def test_recent_activity_keeps_the_vault_unlocked(
    db_session, session_factory, preserve_key_holder, clock_and_activity
):
    await _seed(session_factory, protected=True, mode="after_idle", minutes=5)
    clock, activity = clock_and_activity
    key_holder.set_key(Fernet.generate_key())

    clock.now += 4 * 60
    activity.touch()
    clock.now += 4 * 60

    assert await vault_auto_lock_executor.lock_vault_if_idle(activity) is False
    assert key_holder.is_unlocked()


@pytest.mark.anyio
@pytest.mark.parametrize("mode", ["never", "on_window_close"])
async def test_idle_check_ignores_other_modes(
    db_session, session_factory, preserve_key_holder, clock_and_activity, mode: AutoLockMode
):
    await _seed(session_factory, protected=True, mode=mode)
    clock, activity = clock_and_activity
    key_holder.set_key(Fernet.generate_key())
    clock.now += 24 * 3600

    assert await vault_auto_lock_executor.lock_vault_if_idle(activity) is False
    assert key_holder.is_unlocked()


@pytest.mark.anyio
async def test_unprotected_vault_is_never_auto_locked(
    db_session, session_factory, preserve_key_holder, clock_and_activity
):
    await _seed(session_factory, protected=False, mode="after_idle", minutes=1)
    clock, activity = clock_and_activity
    key_holder.set_key(Fernet.generate_key())
    clock.now += 3600

    assert await vault_auto_lock_executor.lock_vault_if_idle(activity) is False
    assert await vault_auto_lock_executor.lock_vault_on_window_close() is False
    assert key_holder.is_unlocked()


@pytest.mark.anyio
async def test_window_close_locks_only_in_that_mode(
    db_session, session_factory, preserve_key_holder
):
    await _seed(session_factory, protected=True, mode="never")
    key_holder.set_key(Fernet.generate_key())
    assert await vault_auto_lock_executor.lock_vault_on_window_close() is False
    assert key_holder.is_unlocked()

    async with session_factory() as db:
        await AppConfigurationService(
            repository=SQLAppConfigurationRepository(db), cryptography=CryptographyService()
        ).save_settings(SecuritySettings(vault_auto_lock_mode="on_window_close"))

    assert await vault_auto_lock_executor.lock_vault_on_window_close() is True
    assert not key_holder.is_unlocked()


@pytest.mark.anyio
async def test_nothing_happens_when_already_locked(
    db_session, session_factory, preserve_key_holder, clock_and_activity
):
    await _seed(session_factory, protected=True, mode="after_idle", minutes=1)
    clock, activity = clock_and_activity
    key_holder.clear()
    clock.now += 3600

    assert await vault_auto_lock_executor.lock_vault_if_idle(activity) is False

# endregion Executor


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"
