class CronJobNotFoundError(Exception):
    def __init__(self, cron_job_id: str | None = None) -> None:
        detail = (
            f"Cron job with ID '{cron_job_id}' not found." if cron_job_id else "Cron job not found."
        )
        super().__init__(detail)


class InvalidCronTriggerConfigError(Exception):
    def __init__(self, trigger_type: str, reason: str) -> None:
        super().__init__(f"Invalid trigger config for '{trigger_type}': {reason}")


class InvalidCronJobScopeError(Exception):
    def __init__(self, scope_type: str, reason: str) -> None:
        super().__init__(f"Invalid scope for '{scope_type}': {reason}")
