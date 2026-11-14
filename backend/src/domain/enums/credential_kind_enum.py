from enum import Enum


class CredentialKindEnum(str, Enum):
    SECRET = "secret"
    CERTIFICATE = "certificate"
