import re
from datetime import timezone

from cryptography import x509
from cryptography.hazmat.primitives import hashes

from src.application.interfaces.i_certificate_inspector import CertificateInfo, ICertificateInspector

_PEM_CERTIFICATE = re.compile(
    r"-----BEGIN CERTIFICATE-----.+?-----END CERTIFICATE-----", re.DOTALL
)


class CryptographyCertificateInspector(ICertificateInspector):
    def inspect_pem(self, pem: str) -> CertificateInfo | None:
        match = _PEM_CERTIFICATE.search(pem)
        if match is None:
            return None
        try:
            certificate = x509.load_pem_x509_certificate(match.group(0).encode())
        except ValueError:
            return None
        return CertificateInfo(
            subject=certificate.subject.rfc4514_string()[:512],
            issuer=certificate.issuer.rfc4514_string()[:512],
            not_after=certificate.not_valid_after_utc.astimezone(timezone.utc),
            fingerprint_sha256=certificate.fingerprint(hashes.SHA256()).hex(":").upper(),
        )
