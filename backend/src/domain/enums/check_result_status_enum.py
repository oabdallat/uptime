from enum import Enum


class CheckResultStatusEnum(str, Enum):
    HEALTHY = "healthy"
    CORRUPTED = "corrupted"
    UNREACHABLE = "unreachable"
    SKIPPED_LOCKED = "skipped_locked"
