import pytest

from src.domain.entities.aggregates.cron_job.cron_job import CronJob
from src.domain.entities.aggregates.cron_job.cron_job_errors import (
    InvalidCronJobScopeError,
    InvalidCronTriggerConfigError,
)
from src.domain.enums.cron_job_scope_enum import CronJobScopeEnum
from src.domain.enums.trigger_type_enum import TriggerTypeEnum


def _make(trigger_type: TriggerTypeEnum, trigger_config: dict) -> CronJob:
    return CronJob.create(
        name="job",
        trigger_type=trigger_type,
        trigger_config=trigger_config,
        timezone="UTC",
        scope_type=CronJobScopeEnum.ALL,
    )


class TestTriggerConfigValidation:
    def test_once_requires_valid_iso_run_at(self):
        job = _make(TriggerTypeEnum.ONCE, {"run_at": "2026-08-09T08:00:00"})
        assert job.trigger_type == TriggerTypeEnum.ONCE

    def test_once_rejects_missing_run_at(self):
        with pytest.raises(InvalidCronTriggerConfigError):
            _make(TriggerTypeEnum.ONCE, {})

    def test_once_rejects_invalid_run_at(self):
        with pytest.raises(InvalidCronTriggerConfigError):
            _make(TriggerTypeEnum.ONCE, {"run_at": "not-a-date"})

    def test_interval_requires_positive_seconds(self):
        job = _make(TriggerTypeEnum.INTERVAL, {"interval_seconds": 3600})
        assert job.trigger_config["interval_seconds"] == 3600

    def test_interval_rejects_zero_or_negative(self):
        with pytest.raises(InvalidCronTriggerConfigError):
            _make(TriggerTypeEnum.INTERVAL, {"interval_seconds": 0})

    def test_interval_rejects_non_int(self):
        with pytest.raises(InvalidCronTriggerConfigError):
            _make(TriggerTypeEnum.INTERVAL, {"interval_seconds": "3600"})

    def test_daily_requires_hour_and_minute(self):
        job = _make(TriggerTypeEnum.DAILY, {"hour": 8, "minute": 0})
        assert job.trigger_config == {"hour": 8, "minute": 0}

    def test_daily_rejects_out_of_range_hour(self):
        with pytest.raises(InvalidCronTriggerConfigError):
            _make(TriggerTypeEnum.DAILY, {"hour": 24, "minute": 0})

    def test_weekly_requires_days_of_week(self):
        job = _make(TriggerTypeEnum.WEEKLY, {"days_of_week": [0, 2, 4], "hour": 8, "minute": 0})
        assert job.trigger_config["days_of_week"] == [0, 2, 4]

    def test_weekly_rejects_empty_days(self):
        with pytest.raises(InvalidCronTriggerConfigError):
            _make(TriggerTypeEnum.WEEKLY, {"days_of_week": [], "hour": 8, "minute": 0})

    def test_weekly_rejects_out_of_range_day(self):
        with pytest.raises(InvalidCronTriggerConfigError):
            _make(TriggerTypeEnum.WEEKLY, {"days_of_week": [7], "hour": 8, "minute": 0})

    def test_cron_requires_expression(self):
        job = _make(TriggerTypeEnum.CRON, {"expression": "0 8 * * 1-5"})
        assert job.trigger_config["expression"] == "0 8 * * 1-5"

    def test_cron_rejects_empty_expression(self):
        with pytest.raises(InvalidCronTriggerConfigError):
            _make(TriggerTypeEnum.CRON, {"expression": ""})


class TestScopeValidation:
    def test_project_scope_requires_project_id(self):
        with pytest.raises(InvalidCronJobScopeError):
            CronJob.create(
                name="job",
                trigger_type=TriggerTypeEnum.DAILY,
                trigger_config={"hour": 8, "minute": 0},
                timezone="UTC",
                scope_type=CronJobScopeEnum.PROJECT,
                project_id=None,
            )

    def test_endpoints_scope_requires_at_least_one_endpoint(self):
        with pytest.raises(InvalidCronJobScopeError):
            CronJob.create(
                name="job",
                trigger_type=TriggerTypeEnum.DAILY,
                trigger_config={"hour": 8, "minute": 0},
                timezone="UTC",
                scope_type=CronJobScopeEnum.ENDPOINTS,
                endpoints=[],
            )

    def test_all_scope_needs_neither(self):
        job = CronJob.create(
            name="job",
            trigger_type=TriggerTypeEnum.DAILY,
            trigger_config={"hour": 8, "minute": 0},
            timezone="UTC",
            scope_type=CronJobScopeEnum.ALL,
        )
        assert job.project_id is None
        assert job.endpoints == []


class TestDisable:
    def test_disable_sets_is_enabled_false(self):
        job = _make(TriggerTypeEnum.DAILY, {"hour": 8, "minute": 0})
        job.disable()
        assert job.is_enabled is False
