from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class CertificateInfo:
    subject: str
    issuer: str
    not_after: datetime
    fingerprint_sha256: str


class ICertificateInspector(ABC):
    @abstractmethod
    def inspect_pem(self, pem: str) -> CertificateInfo | None:
        """Reads the first certificate in a PEM text. None when there is no readable certificate."""
