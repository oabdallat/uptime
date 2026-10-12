from enum import Enum


class ResponseMatchModeEnum(str, Enum):
    STATUS_ONLY = "status_only"
    JSON_SHAPE = "json_shape"
    JSON_SCHEMA = "json_schema"
