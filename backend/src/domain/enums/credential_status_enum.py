from enum import Enum


class CredentialStatusEnum(str, Enum):
    NO_EXPIRY = "no_expiry"
    OK = "ok"
    EXPIRING = "expiring"
    EXPIRED = "expired"
