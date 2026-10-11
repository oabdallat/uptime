from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest

from src.domain.entities.aggregates.project.project import Project
from src.domain.entities.project_environment import ProjectEnvironment
from src.domain.entities.aggregates.project.project_errors import (
    DuplicateEnvironmentNameError,
    EnvironmentNotFoundError,
)
from src.domain.entities.project_monitoring_profile import ProjectMonitoringProfile


def _project() -> Project:
    return Project.create(name="PPlus")


def _environment(name: str = "Staging", base_url: str = "https://staging.example.com", **kwargs):
    return ProjectEnvironment.create(name=name, base_url=base_url, **kwargs)


class TestCapabilities:
    def test_a_new_project_has_no_capability(self):
        project = _project()
        assert project.has_monitoring is False

    def test_enable_and_disable_monitoring(self):
        project = _project()
        project.enable_monitoring(ProjectMonitoringProfile.create())
        assert project.has_monitoring is True

        project.disable_monitoring()
        assert project.has_monitoring is False
        assert project.monitoring is None

    def test_identity_survives_disabling_a_capability(self):
        project = _project()
        project.enable_monitoring(ProjectMonitoringProfile.create())
        project.disable_monitoring()
        assert project.name == "PPlus"


class TestNotifications:
    def test_a_never_notified_project_is_due(self):
        now = datetime.now(timezone.utc)
        assert _project().is_notification_due(now, timedelta(hours=24)) is True

    def test_is_not_due_inside_the_cooldown_and_due_once_it_has_passed(self):
        project = _project()
        notified_at = datetime.now(timezone.utc)
        project.mark_notified(notified_at)

        assert project.is_notification_due(notified_at + timedelta(hours=23), timedelta(hours=24)) is False
        assert project.is_notification_due(notified_at + timedelta(hours=24), timedelta(hours=24)) is True


class TestEnvironments:
    def test_add_environment(self):
        monitoring = ProjectMonitoringProfile.create()
        monitoring.add_environment(_environment())
        assert len(monitoring.environments) == 1

    def test_duplicate_name_raises(self):
        monitoring = ProjectMonitoringProfile.create()
        monitoring.add_environment(_environment("Staging"))
        with pytest.raises(DuplicateEnvironmentNameError):
            monitoring.add_environment(_environment("Staging", "https://other.example.com"))

    def test_adding_a_default_clears_the_flag_on_siblings(self):
        monitoring = ProjectMonitoringProfile.create()
        monitoring.add_environment(_environment("Staging", is_default=True))
        monitoring.add_environment(_environment("Prod", "https://prod.example.com", is_default=True))
        assert [e.is_default for e in monitoring.environments] == [False, True]

    def test_rename_onto_an_existing_name_raises(self):
        monitoring = ProjectMonitoringProfile.create()
        monitoring.add_environment(_environment("Staging"))
        prod = _environment("Prod", "https://prod.example.com")
        monitoring.add_environment(prod)

        with pytest.raises(DuplicateEnvironmentNameError):
            monitoring.update_environment(
                prod.id, name="Staging", base_url=prod.base_url, is_default=False, sort_order=0
            )

    def test_update_unknown_environment_raises(self):
        monitoring = ProjectMonitoringProfile.create()
        with pytest.raises(EnvironmentNotFoundError):
            monitoring.update_environment(
                uuid4(), name="X", base_url="https://x.example.com", is_default=False, sort_order=0
            )

    def test_remove_environment(self):
        monitoring = ProjectMonitoringProfile.create()
        environment = _environment()
        monitoring.add_environment(environment)
        monitoring.remove_environment(environment.id)
        assert monitoring.environments == []

    def test_remove_unknown_environment_raises(self):
        monitoring = ProjectMonitoringProfile.create()
        with pytest.raises(EnvironmentNotFoundError):
            monitoring.remove_environment(uuid4())


class TestEnvironmentTokenRequest:
    def test_new_environment_has_no_token_request(self):
        assert _environment().has_token_request is False
        assert _environment().has_refresh_request is False

    def test_set_token_request(self):
        environment = _environment()
        environment.set_token_request(
            method="POST", path="/oauth/token",
            headers={"X-Api-Key": "value"}, query_params={},
            body="grant_type=client_credentials", access_field=None, refresh_field=None,
        )
        assert environment.has_token_request is True
        assert environment.token_request is not None
        assert environment.token_request.path == "/oauth/token"
        assert environment.token_request.headers == {"X-Api-Key": "value"}
        assert environment.token_request.body == "grant_type=client_credentials"

    def test_set_token_request_clears_any_cached_credentials(self):
        environment = _environment()
        environment.cache_credentials(access_token_encrypted="enc:old", refresh_token_encrypted="enc:old-rt")
        environment.set_token_request(
            method="POST", path="/oauth/token", headers={}, query_params={},
            body=None, access_field=None, refresh_field=None,
        )
        assert environment.cached_access_token_encrypted is None
        assert environment.cached_refresh_token_encrypted is None

    def test_clear_token_request(self):
        environment = _environment()
        environment.set_token_request(
            method="POST", path="/oauth/token", headers={"X-Api-Key": "value"}, query_params={},
            body=None, access_field=None, refresh_field=None,
        )
        environment.clear_token_request()
        assert environment.has_token_request is False
        assert environment.token_request is None

    def test_set_refresh_request(self):
        environment = _environment()
        environment.set_refresh_request(
            method="POST", path="/oauth/refresh",
            headers={}, query_params={}, body='{"refreshToken": "{{refreshToken}}"}',
        )
        assert environment.has_refresh_request is True
        assert environment.refresh_request is not None
        assert environment.refresh_request.path == "/oauth/refresh"
        assert environment.refresh_request.body == '{"refreshToken": "{{refreshToken}}"}'

    def test_set_refresh_request_clears_any_cached_credentials(self):
        environment = _environment()
        environment.cache_credentials(access_token_encrypted="enc:old", refresh_token_encrypted="enc:old-rt")
        environment.set_refresh_request(
            method="POST", path="/oauth/refresh", headers={}, query_params={}, body=None,
        )
        assert environment.cached_access_token_encrypted is None
        assert environment.cached_refresh_token_encrypted is None

    def test_clear_refresh_request(self):
        environment = _environment()
        environment.set_refresh_request(
            method="POST", path="/oauth/refresh", headers={"X-Api-Key": "value"}, query_params={}, body=None,
        )
        environment.clear_refresh_request()
        assert environment.has_refresh_request is False
        assert environment.refresh_request is None
