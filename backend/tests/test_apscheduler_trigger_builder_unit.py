import pytest
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.date import DateTrigger
from apscheduler.triggers.interval import IntervalTrigger

from src.domain.enums.trigger_type_enum import TriggerTypeEnum
from src.infrastructure.services.scheduler.apscheduler_trigger_builder import build_trigger


class TestBuildTrigger:
    def test_once_builds_date_trigger(self):
        trigger = build_trigger(TriggerTypeEnum.ONCE, {"run_at": "2026-08-09T08:00:00"}, "UTC")
        assert isinstance(trigger, DateTrigger)

    def test_interval_builds_interval_trigger(self):
        trigger = build_trigger(TriggerTypeEnum.INTERVAL, {"interval_seconds": 300}, "UTC")
        assert isinstance(trigger, IntervalTrigger)

    def test_daily_builds_cron_trigger_with_hour_minute(self):
        trigger = build_trigger(TriggerTypeEnum.DAILY, {"hour": 8, "minute": 30}, "UTC")
        assert isinstance(trigger, CronTrigger)
        fields = {f.name: str(f) for f in trigger.fields}
        assert fields["hour"] == "8"
        assert fields["minute"] == "30"

    def test_weekly_builds_cron_trigger_with_day_of_week(self):
        trigger = build_trigger(
            TriggerTypeEnum.WEEKLY, {"days_of_week": [0, 2, 4], "hour": 8, "minute": 0}, "UTC"
        )
        assert isinstance(trigger, CronTrigger)
        fields = {f.name: str(f) for f in trigger.fields}
        assert fields["day_of_week"] == "mon,wed,fri"

    def test_cron_builds_from_crontab_expression(self):
        trigger = build_trigger(TriggerTypeEnum.CRON, {"expression": "0 8 * * 1-5"}, "UTC")
        assert isinstance(trigger, CronTrigger)

    def test_timezone_is_applied(self):
        trigger = build_trigger(TriggerTypeEnum.DAILY, {"hour": 8, "minute": 0}, "Asia/Amman")
        assert isinstance(trigger, CronTrigger)
        assert str(trigger.timezone) == "Asia/Amman"

    def test_once_with_invalid_run_at_raises(self):
        with pytest.raises(ValueError):
            build_trigger(TriggerTypeEnum.ONCE, {"run_at": "not-a-date"}, "UTC")

    def test_positive_offset_timezone_is_resolved(self):
        trigger = build_trigger(TriggerTypeEnum.DAILY, {"hour": 8, "minute": 0}, "+03:00")
        assert isinstance(trigger, CronTrigger)
        offset = trigger.timezone.utcoffset(None)
        assert offset is not None
        assert offset.total_seconds() == 3 * 3600

    def test_negative_offset_timezone_is_resolved(self):
        trigger = build_trigger(TriggerTypeEnum.DAILY, {"hour": 8, "minute": 0}, "-05:30")
        assert isinstance(trigger, CronTrigger)
        offset = trigger.timezone.utcoffset(None)
        assert offset is not None
        assert offset.total_seconds() == -5.5 * 3600

    def test_zero_offset_timezone_resolves_like_utc(self):
        trigger = build_trigger(TriggerTypeEnum.DAILY, {"hour": 8, "minute": 0}, "+00:00")
        assert isinstance(trigger, CronTrigger)
        offset = trigger.timezone.utcoffset(None)
        assert offset is not None
        assert offset.total_seconds() == 0
