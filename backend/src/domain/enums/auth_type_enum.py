from enum import Enum


class AuthTypeEnum(str, Enum):
    NONE = "none"
    BASIC = "basic"
    BEARER = "bearer"
    API_KEY = "api_key"
    OAUTH2 = "oauth2"
    LOGIN_REQUEST = "login_request"
