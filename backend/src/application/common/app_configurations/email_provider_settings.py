from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar, Literal

SmtpSecurity = Literal["starttls", "ssl", "none"]

DEFAULT_SMTP_PORT = 587
DEFAULT_SMTP_SECURITY: SmtpSecurity = "starttls"


@dataclass
class EmailProviderSettings:
    smtp_host: str | None = None
    smtp_port: int = DEFAULT_SMTP_PORT
    smtp_security: SmtpSecurity = DEFAULT_SMTP_SECURITY
    smtp_username: str | None = None
    smtp_password: str | None = None
    sender_email: str | None = None

    ENCRYPTED_FIELDS: ClassVar[frozenset[str]] = frozenset({"smtp_password"})

    @property
    def is_configured(self) -> bool:
        return bool(self.smtp_host and self.sender_email)

    @property
    def has_credentials(self) -> bool:
        return bool(self.smtp_host or self.smtp_username or self.smtp_password or self.sender_email)
