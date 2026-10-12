import re
from datetime import datetime, timedelta
from datetime import timezone as dt_timezone
from typing import Any

from apscheduler.triggers.base import BaseTrigger
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.date import DateTrigger
from apscheduler.triggers.interval import IntervalTrigger

from src.domain.enums.trigger_type_enum import TriggerTypeEnum

_DAY_NAMES = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
_OFFSET_PATTERN = re.compile(r"^([+-])(\d{2}):(\d{2})$")


def resolve_timezone(value: str) -> str | dt_timezone:
    if value == "UTC":
        return dt_timezone.utc
    match = _OFFSET_PATTERN.match(value)
    if match is None:
        return value
    sign, hours, minutes = match.groups()
    delta = timedelta(hours=int(hours), minutes=int(minutes))
    return dt_timezone(-delta if sign == "-" else delta)


def build_trigger(trigger_type: TriggerTypeEnum, config: dict[str, Any], timezone: str) -> BaseTrigger:
    tz = resolve_timezone(timezone)

    if trigger_type == TriggerTypeEnum.ONCE:
        return DateTrigger(run_date=datetime.fromisoformat(config["run_at"]), timezone=tz)

    if trigger_type == TriggerTypeEnum.INTERVAL:
        return IntervalTrigger(seconds=config["interval_seconds"], timezone=tz)

    if trigger_type == TriggerTypeEnum.DAILY:
        return CronTrigger(hour=config["hour"], minute=config["minute"], timezone=tz)

    if trigger_type == TriggerTypeEnum.WEEKLY:
        day_of_week = ",".join(_DAY_NAMES[d] for d in config["days_of_week"])
        return CronTrigger(day_of_week=day_of_week, hour=config["hour"], minute=config["minute"], timezone=tz)

    if trigger_type == TriggerTypeEnum.CRON:
        return CronTrigger.from_crontab(config["expression"], timezone=tz)

    raise ValueError(f"Unknown trigger_type: {trigger_type}")
