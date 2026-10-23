from enum import Enum


class EndpointAuthModeEnum(str, Enum):
    INHERIT = "inherit"
    NONE = "none"
    CUSTOM = "custom"
