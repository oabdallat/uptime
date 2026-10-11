class CheckRunNotFoundError(Exception):
    def __init__(self, check_run_id: str | None = None) -> None:
        detail = (
            f"Check run with ID '{check_run_id}' not found." if check_run_id else "Check run not found."
        )
        super().__init__(detail)
