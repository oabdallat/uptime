from enum import Enum


class EndpointStatusEnum(str, Enum):
    UNKNOWN = "unknown"
    HEALTHY = "healthy"
    CORRUPTED = "corrupted"
    UNREACHABLE = "unreachable"
