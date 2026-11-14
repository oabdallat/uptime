class ProjectNotFoundError(Exception):
    def __init__(self, project_id: str | None = None) -> None:
        detail = f"Project with ID '{project_id}' not found." if project_id else "Project not found."
        super().__init__(detail)


class MonitoringNotEnabledError(Exception):
    def __init__(self, project_id: str | None = None) -> None:
        detail = (
            f"Project '{project_id}' does not have monitoring enabled."
            if project_id
            else "Monitoring is not enabled on this project."
        )
        super().__init__(detail)


class MonitoringAlreadyEnabledError(Exception):
    def __init__(self, project_id: str | None = None) -> None:
        detail = (
            f"Project '{project_id}' already has monitoring enabled."
            if project_id
            else "Monitoring is already enabled on this project."
        )
        super().__init__(detail)


class DuplicateEnvironmentNameError(Exception):
    def __init__(self, name: str) -> None:
        super().__init__(f"An environment named '{name}' already exists on this project.")


class EnvironmentNotFoundError(Exception):
    def __init__(self, environment_id: str) -> None:
        super().__init__(f"No environment '{environment_id}' on this project.")

