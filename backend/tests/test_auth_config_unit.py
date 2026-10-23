import pytest

from src.domain.common.auth_config import (
    MissingAuthSecretError,
    merge_auth_config,
    public_view,
)
from src.domain.entities.aggregates.endpoint.endpoint import Endpoint
from src.domain.common.auth_config import InvalidEndpointAuthError
from src.domain.entities.project_environment import ProjectEnvironment
from src.domain.enums.auth_type_enum import AuthTypeEnum
from src.domain.enums.endpoint_auth_mode_enum import EndpointAuthModeEnum
from uuid import uuid4

NONE, BASIC, BEARER = AuthTypeEnum.NONE, AuthTypeEnum.BASIC, AuthTypeEnum.BEARER


class TestMergeAuthConfig:
    def test_an_omitted_secret_keeps_the_stored_one(self):
        merged = merge_auth_config(BASIC, {"username": "a", "password": "old"}, BASIC, {"username": "b"})
        assert merged == {"username": "b", "password": "old"}

    def test_a_new_secret_replaces_the_stored_one(self):
        merged = merge_auth_config(BASIC, {"username": "a", "password": "old"}, BASIC, {"username": "a", "password": "new"})
        assert merged["password"] == "new"

    def test_a_secret_is_not_carried_over_to_another_method(self):
        with pytest.raises(MissingAuthSecretError):
            merge_auth_config(BASIC, {"username": "a", "password": "old"}, BEARER, {})

    def test_a_required_secret_cannot_be_cleared(self):
        with pytest.raises(MissingAuthSecretError):
            merge_auth_config(BEARER, {"token": "t"}, BEARER, {"token": ""})

    def test_an_optional_secret_can_be_cleared(self):
        old = {"grant_type": "client_credentials", "client_id": "c", "client_secret": "s"}
        merged = merge_auth_config(AuthTypeEnum.OAUTH2, old, AuthTypeEnum.OAUTH2, {**old, "client_secret": ""})
        assert "client_secret" not in merged

    def test_the_password_grant_requires_a_password(self):
        with pytest.raises(MissingAuthSecretError) as error:
            merge_auth_config(NONE, {}, AuthTypeEnum.OAUTH2, {"grant_type": "password", "username": "u"})
        assert error.value.field == "password"


def test_public_view_hides_secrets_and_reports_which_are_set():
    config = {"username": "ada", "password": "hunter2"}
    assert public_view(BASIC, config) == ({"username": "ada"}, ["password"])


class TestAuthHolder:
    def test_set_auth_stores_the_config_encrypted(self):
        environment = ProjectEnvironment.create(name="Prod", base_url="https://api.example.com")
        environment.set_auth(BEARER, {"token": "super-secret"})

        assert environment.auth_type is BEARER
        assert environment.auth_config == {"token": "super-secret"}
        assert "super-secret" not in str(environment._auth_config)

    def test_changing_the_auth_clears_the_cached_token(self):
        environment = ProjectEnvironment.create(name="Prod", base_url="https://api.example.com")
        environment.set_auth(BEARER, {"token": "t"})
        environment.cache_credentials(access_token_encrypted="a", refresh_token_encrypted=None)

        environment.set_auth(BEARER, {"token": "t"})
        assert environment.cached_access_token_encrypted == "a"

        environment.set_auth(BEARER, {"token": "other"})
        assert environment.cached_access_token_encrypted is None

    def test_none_stores_nothing(self):
        environment = ProjectEnvironment.create(name="Prod", base_url="https://api.example.com")
        environment.set_auth(BEARER, {"token": "t"})
        environment.set_auth(NONE, {})
        assert environment.auth_config == {}
        assert environment._auth_config is None


class TestEndpointAuth:
    @staticmethod
    def _endpoint(**kwargs) -> Endpoint:
        return Endpoint.create(
            project_id=uuid4(), environment_id=uuid4(), name="E", method="GET", path="/e", **kwargs
        )

    @staticmethod
    def _environment(auth_type: AuthTypeEnum = NONE) -> ProjectEnvironment:
        environment = ProjectEnvironment.create(name="Prod", base_url="https://api.example.com")
        environment.set_auth(auth_type, {"token": "t"} if auth_type is BEARER else {})
        return environment

    def test_inherit_is_the_default_and_follows_the_environment(self):
        endpoint = self._endpoint()
        environment = self._environment(BEARER)
        assert endpoint.auth_mode is EndpointAuthModeEnum.INHERIT
        assert endpoint.auth_source(environment) is environment

    def test_inherit_without_environment_auth_has_no_source(self):
        assert self._endpoint().auth_source(self._environment(NONE)) is None

    def test_none_ignores_the_environment(self):
        endpoint = self._endpoint(auth_mode=EndpointAuthModeEnum.NONE)
        assert endpoint.auth_source(self._environment(BEARER)) is None

    def test_custom_is_its_own_source(self):
        endpoint = self._endpoint(
            auth_mode=EndpointAuthModeEnum.CUSTOM, auth_type=BEARER, auth_config={"token": "mine"}
        )
        assert endpoint.auth_source(self._environment(NONE)) is endpoint

    def test_leaving_custom_forgets_the_endpoints_credentials(self):
        endpoint = self._endpoint(
            auth_mode=EndpointAuthModeEnum.CUSTOM, auth_type=BEARER, auth_config={"token": "mine"}
        )
        endpoint.configure_auth(EndpointAuthModeEnum.INHERIT)
        assert endpoint.auth_type is NONE
        assert endpoint.auth_config == {}

    @pytest.mark.parametrize("auth_type", [AuthTypeEnum.NONE, AuthTypeEnum.LOGIN_REQUEST])
    def test_custom_rejects_methods_that_make_no_sense_on_an_endpoint(self, auth_type):
        with pytest.raises(InvalidEndpointAuthError):
            self._endpoint(auth_mode=EndpointAuthModeEnum.CUSTOM, auth_type=auth_type)
