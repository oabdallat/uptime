import sys

import pytest
from cryptography.fernet import Fernet

from src.application.commands.vault.bootstrap.bootstrap_vault_command import (
    BootstrapVaultCommand,
    BootstrapVaultCommandHandler,
)
from src.application.common.app_configurations.security_settings import SecuritySettings
from src.domain.entities.aggregates.app_vault.app_vault import AppVault
from src.domain.entities.aggregates.app_vault.app_vault_errors import (
    VaultAlreadyProtectedError,
    VaultNotProtectedError,
)
from src.infrastructure.repositories.app_configuration_repository import SQLAppConfigurationRepository
from src.infrastructure.repositories.app_vault_repository import SQLAppVaultRepository
from src.infrastructure.services.app_configuration_service import AppConfigurationService
from src.infrastructure.services.security.cryptography_service import CryptographyService
from src.infrastructure.services.security.key_holder import key_holder
from src.infrastructure.services.security.vault_crypto_service import VaultCryptoService
from src.infrastructure.services.security.windows_hello_verifier import WindowsHelloVerifier
from src.infrastructure.tasks import vault_auto_lock_executor


def _windows_locked_vault(crypto: VaultCryptoService) -> AppVault:
    vault = AppVault.create_unprotected(
        wrapped_dek=crypto.protect_with_machine_key(crypto.generate_dek()),
        key_check=crypto.make_machine_key_check(),
    )
    vault.enable_windows_lock()
    return vault


class _Repository:
    def __init__(self, vault: AppVault) -> None:
        self._vault = vault

    async def get(self) -> AppVault:
        return self._vault

    async def save(self, vault: AppVault) -> AppVault:
        return vault


class TestAppVault:
    def test_unlock_method_follows_the_protection(self):
        vault = AppVault.create_unprotected(wrapped_dek="w", key_check="c")
        assert (vault.unlock_method, vault.requires_unlock) == ("none", False)

        vault.enable_windows_lock()
        assert (vault.unlock_method, vault.requires_unlock) == ("windows", True)

        vault.disable_windows_lock()
        assert vault.unlock_method == "none"

    def test_a_password_vault_cannot_also_take_the_windows_lock(self):
        vault = AppVault.create_unprotected(wrapped_dek="w", key_check="c")
        vault.setup_password(
            wrapped_dek="w", key_check="c", kdf_salt=b"s", time_cost=1, memory_cost_kib=8, parallelism=1
        )

        with pytest.raises(VaultAlreadyProtectedError):
            vault.enable_windows_lock()

    def test_a_windows_locked_vault_cannot_take_a_password(self):
        vault = AppVault.create_unprotected(wrapped_dek="w", key_check="c")
        vault.enable_windows_lock()

        with pytest.raises(VaultAlreadyProtectedError):
            vault.setup_password(
                wrapped_dek="w", key_check="c", kdf_salt=b"s", time_cost=1, memory_cost_kib=8,
                parallelism=1,
            )

    def test_turning_off_a_lock_that_is_not_on_is_an_error(self):
        with pytest.raises(VaultNotProtectedError):
            AppVault.create_unprotected(wrapped_dek="w", key_check="c").disable_windows_lock()


@pytest.mark.anyio
async def test_a_windows_locked_vault_stays_locked_at_startup():
    key_holder.clear()
    crypto = VaultCryptoService()

    await BootstrapVaultCommandHandler(
        vault_repository=_Repository(_windows_locked_vault(crypto)), crypto=crypto
    ).handle(BootstrapVaultCommand())

    assert key_holder.is_unlocked() is False


@pytest.mark.anyio
async def test_a_windows_locked_vault_follows_the_auto_lock_setting(db_session, session_factory):
    dek = Fernet.generate_key()
    async with session_factory() as db:
        vault = AppVault.create_unprotected(wrapped_dek="w", key_check="c")
        vault.enable_windows_lock()
        await SQLAppVaultRepository(db).save(vault)
        await AppConfigurationService(
            repository=SQLAppConfigurationRepository(db), cryptography=CryptographyService()
        ).save_settings(SecuritySettings(vault_auto_lock_mode="on_window_close"))
    key_holder.set_key(dek)

    assert await vault_auto_lock_executor.lock_vault_on_window_close() is True
    assert key_holder.is_unlocked() is False


@pytest.mark.anyio
async def test_windows_hello_is_unavailable_away_from_windows(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(sys, "platform", "linux")
    verifier = WindowsHelloVerifier()

    assert await verifier.is_available() is False
    assert await verifier.verify("Unlock Uptime") == "unavailable"
