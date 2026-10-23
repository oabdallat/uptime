from typing import Any
from uuid import uuid4

import asyncio

import httpx
import pytest

from src.application.interfaces.i_cryptography_service import ICryptographyService
from src.domain.entities.aggregates.endpoint.endpoint import Endpoint
from src.domain.enums.auth_type_enum import AuthTypeEnum
from src.domain.enums.endpoint_auth_mode_enum import EndpointAuthModeEnum
from src.domain.enums.endpoint_status_enum import EndpointStatusEnum
from src.domain.enums.response_match_mode_enum import ResponseMatchModeEnum
from src.domain.entities.project_environment import ProjectEnvironment
from src.infrastructure.services.monitoring.http_checker_service import HttpCheckerService


class _FakeCryptoService(ICryptographyService):
    def encrypt_data(self, data: dict[str, Any]) -> str:
        return "encdata:" + str(data)

    def decrypt_data(self, encrypted_data: str) -> dict[str, Any]:
        return {}

    def encrypt_string(self, auth_data: str) -> str:
        return "enc:" + auth_data

    def decrypt_string(self, encrypted_auth: str) -> str:
        return encrypted_auth.removeprefix("enc:")


def _environment(
    *,
    base_url: str = "https://api.example.com",
    has_token_request: bool = False,
    token_path: str = "/oauth/token",
    token_method: str = "POST",
    token_headers: dict[str, str] | None = None,
    token_query_params: dict[str, str] | None = None,
    token_body: str | None = None,
    token_access_field: str | None = None,
    token_refresh_field: str | None = None,
    has_refresh_request: bool = False,
    refresh_path: str = "/oauth/refresh",
    refresh_method: str = "POST",
    refresh_headers: dict[str, str] | None = None,
    refresh_query_params: dict[str, str] | None = None,
    refresh_body: str | None = None,
) -> ProjectEnvironment:
    environment = ProjectEnvironment.create(name="Default", base_url=base_url, is_default=True)
    if has_token_request:
        environment.set_auth(AuthTypeEnum.LOGIN_REQUEST, {})
        environment.set_token_request(
            method=token_method, path=token_path,
            headers=token_headers or {}, query_params=token_query_params or {},
            body=token_body, access_field=token_access_field, refresh_field=token_refresh_field,
        )
    if has_refresh_request:
        environment.set_refresh_request(
            method=refresh_method, path=refresh_path,
            headers=refresh_headers or {}, query_params=refresh_query_params or {},
            body=refresh_body,
        )
    return environment


def _endpoint(
    *,
    name: str = "Health",
    path: str = "/health",
    requires_auth: bool = False,
    match_mode: ResponseMatchModeEnum = ResponseMatchModeEnum.STATUS_ONLY,
    expected_response: Any | None = None,
) -> Endpoint:
    endpoint = Endpoint.create(
        project_id=uuid4(),
        environment_id=uuid4(),
        name=name,
        method="GET",
        path=path,
        auth_mode=EndpointAuthModeEnum.INHERIT if requires_auth else EndpointAuthModeEnum.NONE,
        expected_status=200,
        match_mode=match_mode,
        expected_response=expected_response,
        timeout_seconds=5.0,
    )
    endpoint.id = uuid4()
    return endpoint


@pytest.mark.anyio
async def test_status_only_healthy_on_matching_status():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"ok": True})

    service = HttpCheckerService(_FakeCryptoService(), transport=httpx.MockTransport(handler))
    outcome = await service.check_endpoint(_environment(), _endpoint())

    assert outcome.status == EndpointStatusEnum.HEALTHY
    assert outcome.http_status == 200


@pytest.mark.anyio
async def test_status_mismatch_is_corrupted():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500)

    service = HttpCheckerService(_FakeCryptoService(), transport=httpx.MockTransport(handler))
    outcome = await service.check_endpoint(_environment(), _endpoint())

    assert outcome.status == EndpointStatusEnum.CORRUPTED
    assert outcome.http_status == 500


@pytest.mark.anyio
async def test_json_shape_match_is_healthy():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"id": 1, "name": "bob", "extra": True})

    endpoint = _endpoint(
        match_mode=ResponseMatchModeEnum.JSON_SHAPE,
        expected_response={"id": 1, "name": "x"},
    )
    service = HttpCheckerService(_FakeCryptoService(), transport=httpx.MockTransport(handler))
    outcome = await service.check_endpoint(_environment(), endpoint)

    assert outcome.status == EndpointStatusEnum.HEALTHY


@pytest.mark.anyio
async def test_json_shape_mismatch_is_corrupted():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"id": "not-an-int"})

    endpoint = _endpoint(
        match_mode=ResponseMatchModeEnum.JSON_SHAPE,
        expected_response={"id": 1},
    )
    service = HttpCheckerService(_FakeCryptoService(), transport=httpx.MockTransport(handler))
    outcome = await service.check_endpoint(_environment(), endpoint)

    assert outcome.status == EndpointStatusEnum.CORRUPTED
    assert outcome.error is not None


@pytest.mark.anyio
async def test_json_schema_validation():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"id": "wrong-type"})

    endpoint = _endpoint(
        match_mode=ResponseMatchModeEnum.JSON_SCHEMA,
        expected_response={
            "type": "object",
            "required": ["id"],
            "properties": {"id": {"type": "integer"}},
        },
    )
    service = HttpCheckerService(_FakeCryptoService(), transport=httpx.MockTransport(handler))
    outcome = await service.check_endpoint(_environment(), endpoint)

    assert outcome.status == EndpointStatusEnum.CORRUPTED


@pytest.mark.anyio
async def test_connection_error_is_unreachable():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)

    service = HttpCheckerService(_FakeCryptoService(), transport=httpx.MockTransport(handler))
    outcome = await service.check_endpoint(_environment(), _endpoint())

    assert outcome.status == EndpointStatusEnum.UNREACHABLE
    assert outcome.http_status is None


@pytest.mark.anyio
async def test_endpoint_query_params_are_sent():
    captured_query: str = ""

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal captured_query
        captured_query = str(request.url.params)
        return httpx.Response(200)

    endpoint = Endpoint.create(
        project_id=uuid4(), environment_id=uuid4(), name="Search", method="GET", path="/search",
        query_params={"pageNo": "1", "pageSize": "10"},
    )
    service = HttpCheckerService(_FakeCryptoService(), transport=httpx.MockTransport(handler))
    await service.check_endpoint(_environment(), endpoint)

    assert "pageNo=1" in captured_query
    assert "pageSize=10" in captured_query


@pytest.mark.anyio
async def test_oversized_response_body_is_capped():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, content=b"x" * (3 * 1024 * 1024))

    service = HttpCheckerService(_FakeCryptoService(), transport=httpx.MockTransport(handler))
    outcome = await service.check_endpoint(_environment(), _endpoint())

    assert outcome.status == EndpointStatusEnum.CORRUPTED
    assert outcome.response_snapshot is not None
    assert len(outcome.response_snapshot) == 4096


@pytest.mark.anyio
async def test_concurrent_401s_share_a_single_login():
    login_requests = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal login_requests
        if str(request.url).endswith("/oauth/token"):
            login_requests += 1
            return httpx.Response(200, json={"access_token": "fresh"})
        if request.headers.get("authorization") == "Bearer fresh":
            return httpx.Response(200)
        return httpx.Response(401)

    environment = _environment(has_token_request=True)
    service = HttpCheckerService(_FakeCryptoService(), transport=httpx.MockTransport(handler))

    outcomes = await asyncio.gather(
        *(service.check_endpoint(environment, _endpoint(requires_auth=True)) for _ in range(5))
    )

    assert all(o.status == EndpointStatusEnum.HEALTHY for o in outcomes)
    assert login_requests == 1


class TestAuthFallbackChain:
    @pytest.mark.anyio
    async def test_requires_auth_without_configured_token_request_sends_no_authorization(self):
        endpoint_authorizations: list[str] = []

        def handler(request: httpx.Request) -> httpx.Response:
            endpoint_authorizations.append(request.headers.get("authorization", ""))
            return httpx.Response(200)

        environment = _environment(has_token_request=False)
        service = HttpCheckerService(_FakeCryptoService(), transport=httpx.MockTransport(handler))

        outcome = await service.check_endpoint(environment, _endpoint(requires_auth=True))

        assert outcome.status == EndpointStatusEnum.HEALTHY
        assert endpoint_authorizations == [""]

    @pytest.mark.anyio
    async def test_cached_access_token_is_tried_first_without_any_auth_request(self):
        auth_requests = 0
        endpoint_authorizations: list[str] = []

        def handler(request: httpx.Request) -> httpx.Response:
            nonlocal auth_requests
            if str(request.url).endswith(("/oauth/token", "/oauth/refresh")):
                auth_requests += 1
                return httpx.Response(200, json={"access_token": "unexpected"})
            endpoint_authorizations.append(request.headers.get("authorization", ""))
            return httpx.Response(200)

        environment = _environment(has_token_request=True)
        environment.cache_credentials(access_token_encrypted="enc:cached-token", refresh_token_encrypted=None)
        service = HttpCheckerService(_FakeCryptoService(), transport=httpx.MockTransport(handler))

        outcome = await service.check_endpoint(environment, _endpoint(requires_auth=True))

        assert outcome.status == EndpointStatusEnum.HEALTHY
        assert auth_requests == 0
        assert endpoint_authorizations == ["Bearer cached-token"]

    @pytest.mark.anyio
    async def test_no_cached_token_logs_in_before_the_first_request(self):
        login_requests = 0

        def handler(request: httpx.Request) -> httpx.Response:
            nonlocal login_requests
            if str(request.url).endswith("/oauth/token"):
                login_requests += 1
                return httpx.Response(200, json={"access_token": "tok-1", "refresh_token": "rt-1"})
            if request.headers.get("authorization") == "Bearer tok-1":
                return httpx.Response(200)
            return httpx.Response(401)

        environment = _environment(has_token_request=True)
        service = HttpCheckerService(_FakeCryptoService(), transport=httpx.MockTransport(handler))

        outcome = await service.check_endpoint(environment, _endpoint(requires_auth=True))

        assert outcome.status == EndpointStatusEnum.HEALTHY
        assert login_requests == 1
        assert environment.cached_access_token_encrypted == "enc:tok-1"
        assert environment.cached_refresh_token_encrypted == "enc:rt-1"

    @pytest.mark.anyio
    async def test_login_response_field_mapping_supports_nested_dot_paths(self):
        captured_headers: dict[str, str] = {}

        def handler(request: httpx.Request) -> httpx.Response:
            if str(request.url).endswith("/api/auth/token"):
                captured_headers["client_id"] = request.headers.get("x-client-id", "")
                return httpx.Response(
                    200, json={"data": {"accessToken": "tok-2", "refreshToken": "rt-2"}}
                )
            if request.headers.get("authorization") == "Bearer tok-2":
                return httpx.Response(200)
            return httpx.Response(401)

        environment = _environment(
            has_token_request=True,
            token_path="/api/auth/token",
            token_headers={"X-Client-Id": "id"},
            token_access_field="data.accessToken",
            token_refresh_field="data.refreshToken",
        )
        service = HttpCheckerService(_FakeCryptoService(), transport=httpx.MockTransport(handler))

        outcome = await service.check_endpoint(environment, _endpoint(requires_auth=True))

        assert outcome.status == EndpointStatusEnum.HEALTHY
        assert captured_headers == {"client_id": "id"}
        assert environment.cached_access_token_encrypted == "enc:tok-2"
        assert environment.cached_refresh_token_encrypted == "enc:rt-2"

    @pytest.mark.anyio
    async def test_stale_cached_token_triggers_refresh_and_retries(self):
        refresh_requests = 0
        login_requests = 0
        captured_body = b""

        def handler(request: httpx.Request) -> httpx.Response:
            nonlocal refresh_requests, login_requests, captured_body
            if str(request.url).endswith("/oauth/refresh"):
                refresh_requests += 1
                captured_body = request.content
                return httpx.Response(200, json={"access_token": "new-token", "refresh_token": "new-rt"})
            if str(request.url).endswith("/oauth/token"):
                login_requests += 1
                return httpx.Response(200, json={"access_token": "should-not-be-used"})
            if request.headers.get("authorization") == "Bearer new-token":
                return httpx.Response(200)
            return httpx.Response(401)

        environment = _environment(
            has_token_request=True,
            has_refresh_request=True,
            refresh_body='{"refreshToken": "{{refreshToken}}"}',
        )
        environment.cache_credentials(
            access_token_encrypted="enc:stale-token", refresh_token_encrypted="enc:cached-refresh"
        )
        service = HttpCheckerService(_FakeCryptoService(), transport=httpx.MockTransport(handler))

        outcome = await service.check_endpoint(environment, _endpoint(requires_auth=True))

        assert outcome.status == EndpointStatusEnum.HEALTHY
        assert refresh_requests == 1
        assert login_requests == 0
        assert captured_body == b'{"refreshToken": "cached-refresh"}'
        assert environment.cached_access_token_encrypted == "enc:new-token"
        assert environment.cached_refresh_token_encrypted == "enc:new-rt"

    @pytest.mark.anyio
    async def test_refresh_failure_falls_back_to_login(self):
        refresh_requests = 0
        login_requests = 0

        def handler(request: httpx.Request) -> httpx.Response:
            nonlocal refresh_requests, login_requests
            if str(request.url).endswith("/oauth/refresh"):
                refresh_requests += 1
                return httpx.Response(401)
            if str(request.url).endswith("/oauth/token"):
                login_requests += 1
                return httpx.Response(200, json={"access_token": "login-token"})
            if request.headers.get("authorization") == "Bearer login-token":
                return httpx.Response(200)
            return httpx.Response(401)

        environment = _environment(has_token_request=True, has_refresh_request=True)
        environment.cache_credentials(
            access_token_encrypted="enc:stale-token", refresh_token_encrypted="enc:cached-refresh"
        )
        service = HttpCheckerService(_FakeCryptoService(), transport=httpx.MockTransport(handler))

        outcome = await service.check_endpoint(environment, _endpoint(requires_auth=True))

        assert outcome.status == EndpointStatusEnum.HEALTHY
        assert refresh_requests == 1
        assert login_requests == 1
        assert environment.cached_access_token_encrypted == "enc:login-token"

    @pytest.mark.anyio
    async def test_no_refresh_request_configured_falls_back_directly_to_login(self):
        login_requests = 0

        def handler(request: httpx.Request) -> httpx.Response:
            nonlocal login_requests
            if str(request.url).endswith("/oauth/token"):
                login_requests += 1
                return httpx.Response(200, json={"access_token": "login-token"})
            if request.headers.get("authorization") == "Bearer login-token":
                return httpx.Response(200)
            return httpx.Response(401)

        environment = _environment(has_token_request=True, has_refresh_request=False)
        environment.cache_credentials(
            access_token_encrypted="enc:stale-token", refresh_token_encrypted="enc:cached-refresh"
        )
        service = HttpCheckerService(_FakeCryptoService(), transport=httpx.MockTransport(handler))

        outcome = await service.check_endpoint(environment, _endpoint(requires_auth=True))

        assert outcome.status == EndpointStatusEnum.HEALTHY
        assert login_requests == 1

    @pytest.mark.anyio
    async def test_refresh_and_login_both_failing_returns_the_401(self):
        def handler(request: httpx.Request) -> httpx.Response:
            if str(request.url).endswith(("/oauth/refresh", "/oauth/token")):
                return httpx.Response(401, json={"error": "invalid_client"})
            return httpx.Response(401)

        environment = _environment(has_token_request=True, has_refresh_request=True)
        environment.cache_credentials(
            access_token_encrypted="enc:stale-token", refresh_token_encrypted="enc:cached-refresh"
        )
        service = HttpCheckerService(_FakeCryptoService(), transport=httpx.MockTransport(handler))

        outcome = await service.check_endpoint(environment, _endpoint(requires_auth=True))

        assert outcome.status == EndpointStatusEnum.CORRUPTED
        assert outcome.http_status == 401
        assert environment.cached_access_token_encrypted == "enc:stale-token"

    @pytest.mark.anyio
    async def test_second_check_reuses_the_token_cached_by_the_first(self):
        login_requests = 0

        def handler(request: httpx.Request) -> httpx.Response:
            nonlocal login_requests
            if str(request.url).endswith("/oauth/token"):
                login_requests += 1
                return httpx.Response(200, json={"access_token": "tok-1"})
            if request.headers.get("authorization") == "Bearer tok-1":
                return httpx.Response(200)
            return httpx.Response(401)

        environment = _environment(has_token_request=True)
        service = HttpCheckerService(_FakeCryptoService(), transport=httpx.MockTransport(handler))

        await service.check_endpoint(environment, _endpoint(requires_auth=True))
        await service.check_endpoint(environment, _endpoint(name="Health2", path="/health2", requires_auth=True))

        assert login_requests == 1

    @pytest.mark.anyio
    async def test_a_401_on_an_endpoint_not_requiring_auth_never_triggers_the_fallback_chain(self):
        auth_requests = 0

        def handler(request: httpx.Request) -> httpx.Response:
            nonlocal auth_requests
            if str(request.url).endswith(("/oauth/token", "/oauth/refresh")):
                auth_requests += 1
                return httpx.Response(200, json={"access_token": "tok-1"})
            return httpx.Response(401)

        environment = _environment(has_token_request=True, has_refresh_request=True)
        service = HttpCheckerService(_FakeCryptoService(), transport=httpx.MockTransport(handler))

        outcome = await service.check_endpoint(environment, _endpoint(requires_auth=False))

        assert outcome.status == EndpointStatusEnum.CORRUPTED
        assert outcome.http_status == 401
        assert auth_requests == 0


def _static_environment(auth_type: AuthTypeEnum, config: dict[str, Any]) -> ProjectEnvironment:
    environment = _environment()
    environment.set_auth(auth_type, config)
    return environment


async def _check_capturing_request(
    environment: ProjectEnvironment, endpoint: Endpoint
) -> httpx.Request:
    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(200)

    service = HttpCheckerService(_FakeCryptoService(), transport=httpx.MockTransport(handler))
    outcome = await service.check_endpoint(environment, endpoint)
    assert outcome.status == EndpointStatusEnum.HEALTHY
    assert len(captured) == 1
    return captured[0]


class TestStaticAuthMethods:
    @pytest.mark.anyio
    async def test_basic_auth_sends_base64_credentials(self):
        environment = _static_environment(AuthTypeEnum.BASIC, {"username": "ada", "password": "s3cr:et"})
        request = await _check_capturing_request(environment, _endpoint(requires_auth=True))
        assert request.headers["authorization"] == "Basic YWRhOnMzY3I6ZXQ="

    @pytest.mark.anyio
    async def test_bearer_token_uses_the_configured_prefix(self):
        environment = _static_environment(AuthTypeEnum.BEARER, {"token": "abc", "prefix": "Token"})
        request = await _check_capturing_request(environment, _endpoint(requires_auth=True))
        assert request.headers["authorization"] == "Token abc"

    @pytest.mark.anyio
    async def test_api_key_in_a_header(self):
        environment = _static_environment(
            AuthTypeEnum.API_KEY, {"name": "X-Api-Key", "value": "k1", "location": "header"}
        )
        request = await _check_capturing_request(environment, _endpoint(requires_auth=True))
        assert request.headers["x-api-key"] == "k1"

    @pytest.mark.anyio
    async def test_api_key_in_the_query_string_keeps_the_endpoints_own_params(self):
        environment = _static_environment(
            AuthTypeEnum.API_KEY, {"name": "key", "value": "k1", "location": "query"}
        )
        endpoint = _endpoint(requires_auth=True)
        endpoint.set_request_data(headers={}, query_params={"page": "2"}, body=None, encrypt=False)
        request = await _check_capturing_request(environment, endpoint)
        assert dict(request.url.params) == {"page": "2", "key": "k1"}

    @pytest.mark.anyio
    async def test_a_static_credential_is_not_retried_on_401(self):
        calls = 0

        def handler(request: httpx.Request) -> httpx.Response:
            nonlocal calls
            calls += 1
            return httpx.Response(401)

        environment = _static_environment(AuthTypeEnum.BEARER, {"token": "abc"})
        service = HttpCheckerService(_FakeCryptoService(), transport=httpx.MockTransport(handler))
        outcome = await service.check_endpoint(environment, _endpoint(requires_auth=True))

        assert outcome.http_status == 401
        assert calls == 1


class TestEndpointOverrides:
    @pytest.mark.anyio
    async def test_none_sends_no_credentials_even_when_the_environment_has_them(self):
        environment = _static_environment(AuthTypeEnum.BEARER, {"token": "abc"})
        request = await _check_capturing_request(environment, _endpoint(requires_auth=False))
        assert "authorization" not in request.headers

    @pytest.mark.anyio
    async def test_inherit_uses_the_environments_credentials(self):
        environment = _static_environment(AuthTypeEnum.BEARER, {"token": "abc"})
        request = await _check_capturing_request(environment, _endpoint(requires_auth=True))
        assert request.headers["authorization"] == "Bearer abc"

    @pytest.mark.anyio
    async def test_custom_replaces_the_environments_credentials(self):
        environment = _static_environment(AuthTypeEnum.BEARER, {"token": "env-token"})
        endpoint = _endpoint(requires_auth=True)
        endpoint.configure_auth(
            EndpointAuthModeEnum.CUSTOM, AuthTypeEnum.BASIC, {"username": "u", "password": "p"}
        )
        request = await _check_capturing_request(environment, endpoint)
        assert request.headers["authorization"].startswith("Basic ")


class TestOAuth2:
    @staticmethod
    def _environment(**config: Any) -> ProjectEnvironment:
        return _static_environment(
            AuthTypeEnum.OAUTH2,
            {"grant_type": "client_credentials", "token_url": "https://auth.example.com/token",
             "client_id": "cid", "client_secret": "csecret", **config},
        )

    @pytest.mark.anyio
    async def test_client_credentials_fetches_a_token_once_and_caches_it(self):
        token_requests: list[httpx.Request] = []

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.host == "auth.example.com":
                token_requests.append(request)
                return httpx.Response(200, json={"access_token": "t1", "refresh_token": "r1"})
            return httpx.Response(200 if request.headers.get("authorization") == "Bearer t1" else 401)

        environment = self._environment(scope="read")
        service = HttpCheckerService(_FakeCryptoService(), transport=httpx.MockTransport(handler))
        for _ in range(2):
            outcome = await service.check_endpoint(environment, _endpoint(requires_auth=True))
            assert outcome.status == EndpointStatusEnum.HEALTHY

        assert len(token_requests) == 1
        form = dict(httpx.QueryParams(token_requests[0].content.decode()))
        assert form == {
            "grant_type": "client_credentials", "scope": "read",
            "client_id": "cid", "client_secret": "csecret",
        }
        assert environment.cached_refresh_token_encrypted == "enc:r1"

    @pytest.mark.anyio
    async def test_client_can_authenticate_with_a_basic_header(self):
        token_requests: list[httpx.Request] = []

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.host == "auth.example.com":
                token_requests.append(request)
                return httpx.Response(200, json={"access_token": "t1"})
            return httpx.Response(200)

        environment = self._environment(client_authentication="basic_header")
        service = HttpCheckerService(_FakeCryptoService(), transport=httpx.MockTransport(handler))
        await service.check_endpoint(environment, _endpoint(requires_auth=True))

        request = token_requests[0]
        assert request.headers["authorization"] == "Basic Y2lkOmNzZWNyZXQ="
        assert "client_secret" not in request.content.decode()

    @pytest.mark.anyio
    async def test_password_grant_sends_the_user_credentials(self):
        token_requests: list[httpx.Request] = []

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.host == "auth.example.com":
                token_requests.append(request)
                return httpx.Response(200, json={"access_token": "t1"})
            return httpx.Response(200)

        environment = self._environment(grant_type="password", username="ada", password="pw")
        service = HttpCheckerService(_FakeCryptoService(), transport=httpx.MockTransport(handler))
        await service.check_endpoint(environment, _endpoint(requires_auth=True))

        form = dict(httpx.QueryParams(token_requests[0].content.decode()))
        assert form["grant_type"] == "password"
        assert (form["username"], form["password"]) == ("ada", "pw")

    @pytest.mark.anyio
    async def test_expired_token_is_renewed_with_the_refresh_grant(self):
        grants: list[str] = []

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.host == "auth.example.com":
                form = dict(httpx.QueryParams(request.content.decode()))
                grants.append(form["grant_type"])
                assert form.get("refresh_token") == "old-refresh"
                return httpx.Response(200, json={"access_token": "new"})
            return httpx.Response(200 if request.headers.get("authorization") == "Bearer new" else 401)

        environment = self._environment()
        environment.cache_credentials(
            access_token_encrypted="enc:expired", refresh_token_encrypted="enc:old-refresh"
        )
        service = HttpCheckerService(_FakeCryptoService(), transport=httpx.MockTransport(handler))
        outcome = await service.check_endpoint(environment, _endpoint(requires_auth=True))

        assert outcome.status == EndpointStatusEnum.HEALTHY
        assert grants == ["refresh_token"]
        # The server sent no new refresh token, so the old one stays usable.
        assert environment.cached_refresh_token_encrypted == "enc:old-refresh"

    @pytest.mark.anyio
    async def test_a_custom_oauth2_endpoint_caches_its_token_on_the_endpoint(self):
        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.host == "auth.example.com":
                return httpx.Response(200, json={"access_token": "ep-token"})
            return httpx.Response(200 if request.headers.get("authorization") == "Bearer ep-token" else 401)

        endpoint = _endpoint(requires_auth=True)
        endpoint.configure_auth(
            EndpointAuthModeEnum.CUSTOM, AuthTypeEnum.OAUTH2,
            {"grant_type": "client_credentials", "token_url": "https://auth.example.com/token", "client_id": "c"},
        )
        environment = _environment()
        service = HttpCheckerService(_FakeCryptoService(), transport=httpx.MockTransport(handler))
        outcome = await service.check_endpoint(environment, endpoint)

        assert outcome.status == EndpointStatusEnum.HEALTHY
        assert endpoint.cached_access_token_encrypted == "enc:ep-token"
        assert environment.cached_access_token_encrypted is None


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"
