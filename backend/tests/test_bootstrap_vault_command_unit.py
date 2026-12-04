import sys

import pytest

from src.application.commands.vault.bootstrap.bootstrap_vault_command import (
    BootstrapVaultCommand,
    BootstrapVaultCommandHandler,
)
from src.domain.entities.aggregates.app_vault.app_vault import AppVault
from src.infrastructure.services.security.key_holder import key_holder
from src.infrastructure.services.security.dpapi_key_protector import DpapiKeyProtector
from src.infrastructure.services.security.vault_crypto_service import VaultCryptoService

_LEGACY_KEYFILE_PATHS = DpapiKeyProtector().legacy_keyfile_paths


class _FakeVaultRepository:
    def __init__(self, vault: AppVault | None) -> None:
        self._vault = vault

    async def get(self) -> AppVault | None:
        return self._vault

    async def save(self, vault: AppVault) -> AppVault:
        self._vault = vault
        return vault


class TestBootstrapVaultCommandHandler:
    def setup_method(self) -> None:
        key_holder.clear()
        self._crypto = VaultCryptoService()
        for path in _LEGACY_KEYFILE_PATHS:
            path.unlink(missing_ok=True)

    def teardown_method(self) -> None:
        key_holder.clear()
        for path in _LEGACY_KEYFILE_PATHS:
            path.unlink(missing_ok=True)

    @pytest.mark.anyio
    async def test_undecryptable_dek_leaves_existing_vault_locked_without_inventing_a_key(self):
        vault = AppVault.create_unprotected(
            wrapped_dek="not-a-real-dpapi-blob",
            key_check=self._crypto.make_machine_key_check(),
        )

        handler = BootstrapVaultCommandHandler(
            vault_repository=_FakeVaultRepository(vault), crypto=self._crypto
        )
        await handler.handle(BootstrapVaultCommand())

        assert key_holder.is_unlocked() is False

    @pytest.mark.anyio
    async def test_dpapi_wrapped_dek_auto_unlocks(self):
        dek = self._crypto.generate_dek()
        vault = AppVault.create_unprotected(
            wrapped_dek=self._crypto.protect_with_machine_key(dek),
            key_check=self._crypto.make_machine_key_check(),
        )

        handler = BootstrapVaultCommandHandler(
            vault_repository=_FakeVaultRepository(vault), crypto=self._crypto
        )
        await handler.handle(BootstrapVaultCommand())

        assert key_holder.is_unlocked() is True

    @pytest.mark.skipif(sys.platform != "win32", reason="the loose keyfile only ever existed on Windows")
    @pytest.mark.anyio
    async def test_legacy_keyfile_wrapped_dek_migrates_to_dpapi_and_unlocks(self):
        dek = self._crypto.generate_dek()
        legacy_kek = self._crypto.generate_dek()
        legacy_path = _LEGACY_KEYFILE_PATHS[0]
        legacy_path.parent.mkdir(parents=True, exist_ok=True)
        legacy_path.write_bytes(legacy_kek)
        vault = AppVault.create_unprotected(
            wrapped_dek=self._crypto.wrap_dek(dek, legacy_kek),
            key_check=self._crypto.make_key_check(legacy_kek),
        )

        handler = BootstrapVaultCommandHandler(
            vault_repository=_FakeVaultRepository(vault), crypto=self._crypto
        )
        await handler.handle(BootstrapVaultCommand())

        assert key_holder.is_unlocked() is True
        assert not legacy_path.exists()
        assert self._crypto.unprotect_with_machine_key(vault.wrapped_dek) == dek

    @pytest.mark.anyio
    async def test_no_existing_vault_creates_one_via_dpapi_and_unlocks(self):
        handler = BootstrapVaultCommandHandler(
            vault_repository=_FakeVaultRepository(None), crypto=self._crypto
        )
        await handler.handle(BootstrapVaultCommand())

        assert key_holder.is_unlocked() is True


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"
