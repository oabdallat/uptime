import sys

import pytest
from src.infrastructure.services.security.dpapi_key_protector import DpapiKeyProtector
from src.infrastructure.services.security.vault_crypto_service import (
    DEFAULT_KDF_MEMORY_COST_KIB,
    DEFAULT_KDF_PARALLELISM,
    DEFAULT_KDF_TIME_COST,
    VaultCryptoService,
)

_LEGACY_KEYFILE_PATHS = DpapiKeyProtector().legacy_keyfile_paths


class TestVaultCryptoService:
    def setup_method(self) -> None:
        self._svc = VaultCryptoService()
        for path in _LEGACY_KEYFILE_PATHS:
            path.unlink(missing_ok=True)

    def teardown_method(self) -> None:
        for path in _LEGACY_KEYFILE_PATHS:
            path.unlink(missing_ok=True)

    def test_dek_round_trips_through_password_derived_kek(self):
        dek = self._svc.generate_dek()
        salt = self._svc.generate_salt()
        kek = self._svc.derive_kek_from_password(
            "correct horse battery staple",
            salt,
            DEFAULT_KDF_TIME_COST,
            DEFAULT_KDF_MEMORY_COST_KIB,
            DEFAULT_KDF_PARALLELISM,
        )
        wrapped = self._svc.wrap_dek(dek, kek)

        unwrapped = self._svc.unwrap_dek(wrapped, kek)

        assert unwrapped == dek

    def test_wrong_password_fails_to_unwrap(self):
        dek = self._svc.generate_dek()
        salt = self._svc.generate_salt()
        kek = self._svc.derive_kek_from_password(
            "correct horse battery staple", salt, 2, 8192, 1
        )
        wrapped = self._svc.wrap_dek(dek, kek)

        wrong_kek = self._svc.derive_kek_from_password("wrong password", salt, 2, 8192, 1)

        assert self._svc.unwrap_dek(wrapped, wrong_kek) is None

    def test_key_check_verifies_correct_kek_and_rejects_wrong_kek(self):
        salt = self._svc.generate_salt()
        kek = self._svc.derive_kek_from_password("hunter2", salt, 2, 8192, 1)
        wrong_kek = self._svc.derive_kek_from_password("not hunter2", salt, 2, 8192, 1)

        key_check = self._svc.make_key_check(kek)

        assert self._svc.verify_key_check(key_check, kek) is True
        assert self._svc.verify_key_check(key_check, wrong_kek) is False

    def test_same_password_and_salt_derive_the_same_kek(self):
        salt = self._svc.generate_salt()
        kek1 = self._svc.derive_kek_from_password("hunter2", salt, 2, 8192, 1)
        kek2 = self._svc.derive_kek_from_password("hunter2", salt, 2, 8192, 1)
        assert kek1 == kek2

    def test_dpapi_round_trips(self):
        secret = b"a raw DEK's worth of bytes"
        protected = self._svc.protect_with_machine_key(secret)

        assert self._svc.unprotect_with_machine_key(protected) == secret

    def test_dpapi_rejects_garbage(self):
        assert self._svc.unprotect_with_machine_key("not a real dpapi blob") is None

    def test_dpapi_key_check_round_trips(self):
        key_check = self._svc.make_machine_key_check()
        assert self._svc.unprotect_with_machine_key(key_check) == b"uptime-vault-check-v1"

    def test_migrate_legacy_keyfile_dek_with_no_keyfile_returns_none_and_creates_nothing(self):
        assert self._svc.migrate_legacy_keyfile_dek("gAAAAA-doesnt-matter") is None
        assert not any(path.exists() for path in _LEGACY_KEYFILE_PATHS)

    @pytest.mark.skipif(sys.platform != "win32", reason="the loose keyfile only ever existed on Windows")
    def test_migrate_legacy_keyfile_dek_reads_and_deletes_a_matching_keyfile(self):
        dek = self._svc.generate_dek()
        legacy_kek = self._svc.generate_dek()  # any Fernet-format key works as a KEK
        wrapped_dek = self._svc.wrap_dek(dek, legacy_kek)
        legacy_path = _LEGACY_KEYFILE_PATHS[0]
        legacy_path.parent.mkdir(parents=True, exist_ok=True)
        legacy_path.write_bytes(legacy_kek)

        migrated = self._svc.migrate_legacy_keyfile_dek(wrapped_dek)

        assert migrated == dek
        assert not legacy_path.exists()

    def test_migrate_legacy_keyfile_dek_with_non_matching_keyfile_returns_none(self):
        dek = self._svc.generate_dek()
        legacy_kek = self._svc.generate_dek()
        wrapped_dek = self._svc.wrap_dek(dek, legacy_kek)
        legacy_path = _LEGACY_KEYFILE_PATHS[0]
        legacy_path.parent.mkdir(parents=True, exist_ok=True)
        legacy_path.write_bytes(self._svc.generate_dek())  # wrong key

        assert self._svc.migrate_legacy_keyfile_dek(wrapped_dek) is None
