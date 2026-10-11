from src.application.common.failure import Failure
from src.application.interfaces.i_windows_verifier import WindowsVerification
from src.i18n.keys import Keys


def verification_failure(outcome: WindowsVerification) -> Failure | None:
    if outcome == "verified":
        return None
    if outcome == "denied":
        return Failure.unauthorized(Keys.vault.windows_denied)
    return Failure.conflict(Keys.vault.windows_unavailable)
