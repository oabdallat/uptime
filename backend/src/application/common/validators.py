import re
from typing import Annotated

from pydantic import AfterValidator

from src.domain.enums.trigger_type_enum import TriggerTypeEnum

HTTP_METHODS = frozenset({"GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"})
MIN_INTERVAL_SECONDS = 900
_MAX_EMAIL_LENGTH = 255
_EMAIL_PATTERN = re.compile(r"^[^@\s<>,;\"]+@[^@\s<>,;\"]+$")


def _check_http_method(value: str) -> str:
    method = value.upper()
    if method not in HTTP_METHODS:
        raise ValueError(f"must be one of {', '.join(sorted(HTTP_METHODS))}")
    return method


def _check_email_address(value: str) -> str:
    if len(value) > _MAX_EMAIL_LENGTH or _EMAIL_PATTERN.match(value) is None:
        raise ValueError("must be an email address")
    return value


HttpMethod = Annotated[str, AfterValidator(_check_http_method)]
EmailAddress = Annotated[str, AfterValidator(_check_email_address)]


def check_min_interval(trigger_type: TriggerTypeEnum, trigger_config: dict[str, object]) -> None:
    seconds = trigger_config.get("interval_seconds")
    if (
        trigger_type == TriggerTypeEnum.INTERVAL
        and isinstance(seconds, int)
        and not isinstance(seconds, bool)
        and 0 < seconds < MIN_INTERVAL_SECONDS
    ):
        raise ValueError(f"interval_seconds must be at least {MIN_INTERVAL_SECONDS}")
