from enum import Enum


class EndpointTypeEnum(str, Enum):

    MONITOR = "monitor"
    TOKEN = "token"
    REFRESH = "refresh"
