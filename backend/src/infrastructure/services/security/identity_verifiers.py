from __future__ import annotations

import asyncio

from src.application.common.failure import Failure
from src.application.common.windows_verification import verification_failure
from src.application.interfaces.i_identity_verifier import IIdentityVerifier, VerificationMethod
from src.application.interfaces.i_password_hasher import IPasswordHasher
from src.application.interfaces.i_vault_crypto_service import IVaultCryptoService
from src.application.interfaces.i_windows_verifier import IWindowsVerifier
from src.domain.interfaces.i_app_user_repository import IAppUserRepository
from src.domain.interfaces.i_app_vault_repository import IAppVaultRepository
from src.i18n.keys import Keys
from src.infrastructure.services.security.unlock_throttle import (
    UnlockThrottle,
    credential_access_throttle,
)

_WINDOWS_PROMPT = "Reveal Uptime secrets"


def _denied() -> Failure:
    # 403, not 401: the caller is signed in, they just failed the extra check.
    return Failure.forbidden(Keys.credential.verification_failed)


class ServerAdminVerifier(IIdentityVerifier):
    """Hosted server: the owner types the admin account's password again."""

    def __init__(
        self,
        users: IAppUserRepository,
        hasher: IPasswordHasher,
        throttle: UnlockThrottle = credential_access_throttle,
    ) -> None:
        self._users = users
        self._hasher = hasher
        self._throttle = throttle

    async def method(self) -> VerificationMethod:
        return "password"

    async def verify(self, password: str | None) -> Failure | None:
        if not password:
            return _denied()
        async with self._throttle.attempt() as attempt:
            user = await self._users.get_primary()
            # Argon2 is deliberately slow; keep it off the event loop.
            verified = await asyncio.to_thread(
                self._hasher.verify, user.password_hash if user else None, password
            )
            if not verified:
                attempt.failed()
                return _denied()
            attempt.succeeded()
        return None


class DesktopOwnerVerifier(IIdentityVerifier):
    """Desktop: the vault's master password when one is set, otherwise the Windows prompt."""

    def __init__(
        self,
        vaults: IAppVaultRepository,
        crypto: IVaultCryptoService,
        windows: IWindowsVerifier,
        throttle: UnlockThrottle = credential_access_throttle,
    ) -> None:
        self._vaults = vaults
        self._crypto = crypto
        self._windows = windows
        self._throttle = throttle

    async def method(self) -> VerificationMethod:
        vault = await self._vaults.get()
        if vault is not None and vault.is_protected:
            return "password"
        return "windows" if await self._windows.is_available() else "unavailable"

    async def verify(self, password: str | None) -> Failure | None:
        method = await self.method()
        if method == "unavailable":
            return Failure.conflict(Keys.credential.verification_unavailable)
        if method == "windows":
            return await self._verify_with_windows()
        return await self._verify_master_password(password)

    async def _verify_with_windows(self) -> Failure | None:
        async with self._throttle.attempt() as attempt:
            outcome = await self._windows.verify(_WINDOWS_PROMPT)
            if outcome == "verified":
                attempt.succeeded()
                return None
            if outcome == "denied":
                attempt.failed()
                return _denied()
        return verification_failure(outcome)

    async def _verify_master_password(self, password: str | None) -> Failure | None:
        vault = await self._vaults.get()
        if (
            not password
            or vault is None
            or vault.kdf_salt is None
            or vault.kdf_time_cost is None
            or vault.kdf_memory_cost_kib is None
            or vault.kdf_parallelism is None
        ):
            return _denied()
        async with self._throttle.attempt() as attempt:
            kek = await asyncio.to_thread(
                self._crypto.derive_kek_from_password,
                password,
                vault.kdf_salt,
                vault.kdf_time_cost,
                vault.kdf_memory_cost_kib,
                vault.kdf_parallelism,
            )
            if not self._crypto.verify_key_check(vault.key_check, kek):
                attempt.failed()
                return _denied()
            attempt.succeeded()
        return None
