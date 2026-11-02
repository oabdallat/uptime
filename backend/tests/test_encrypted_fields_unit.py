import json
from uuid import UUID

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.domain.common.encrypted_types import ENCRYPTED_PREFIX, EncryptionUnavailableError
from src.domain.entities.aggregates.endpoint.endpoint import Endpoint
from src.domain.entities.aggregates.project.project import Project
from src.domain.entities.project_environment import ProjectEnvironment
from src.domain.entities.project_monitoring_profile import ProjectMonitoringProfile
from src.domain.enums.endpoint_type_enum import EndpointTypeEnum
from src.domain.enums.auth_type_enum import AuthTypeEnum
from src.domain.enums.endpoint_auth_mode_enum import EndpointAuthModeEnum
from src.domain.enums.response_match_mode_enum import ResponseMatchModeEnum
from src.infrastructure.repositories.data_transfer_repository import SQLDataTransferRepository
from src.infrastructure.repositories.endpoint_repository import SQLEndpointRepository
from src.infrastructure.repositories.project_repository import SQLProjectRepository
from src.infrastructure.services.security.key_holder import key_holder

_SECRET = "s3cr3t-value-that-must-not-hit-disk"


async def _seed_project(db: AsyncSession, name: str = "P") -> tuple[Project, ProjectEnvironment]:
    project = Project.create(name=name)
    monitoring = ProjectMonitoringProfile.create()
    environment = ProjectEnvironment.create(name="Default", base_url="https://api.example.com", is_default=True)
    environment.set_auth(AuthTypeEnum.LOGIN_REQUEST, {})
    environment.set_token_request(
        method="POST",
        path="/login",
        headers={"X-Client-Secret": _SECRET},
        query_params={"api_key": _SECRET},
        body=json.dumps({"username": "me", "password": _SECRET}),
        access_field="token",
        refresh_field=None,
    )
    monitoring.add_environment(environment)
    project.enable_monitoring(monitoring)
    await SQLProjectRepository(db).save(project)
    return project, environment


async def _seed_endpoint(
    db: AsyncSession, *, encrypt: bool, project: Project | None = None, environment: ProjectEnvironment | None = None
) -> Endpoint:
    if project is None or environment is None:
        project, environment = await _seed_project(db)
    endpoint = Endpoint.create(
        project_id=project.id,
        environment_id=environment.id,
        name="Orders",
        method="POST",
        path="/orders",
        headers={"Authorization": f"Bearer {_SECRET}"},
        query_params={"key": _SECRET},
        body={"password": _SECRET},
        encrypt_request_data=encrypt,
    )
    await SQLEndpointRepository(db).save(endpoint)
    return endpoint


async def _raw(db: AsyncSession, sql: str) -> list[tuple]:
    return [tuple(r) for r in (await db.execute(text(sql)))]


# region Endpoint request data (opt-in)

@pytest.mark.anyio
async def test_endpoint_request_data_is_plaintext_by_default(db_session: AsyncSession):
    endpoint = await _seed_endpoint(db_session, encrypt=False)

    row = (await _raw(db_session, "SELECT headers, query_params, body, encrypt_request_data FROM endpoints WHERE type = 'MONITOR'"))[0]
    assert ENCRYPTED_PREFIX not in "".join(str(v) for v in row[:3])
    assert not row[3]
    assert endpoint.headers == {"Authorization": f"Bearer {_SECRET}"}


@pytest.mark.anyio
async def test_encrypted_endpoint_is_ciphertext_at_rest_and_round_trips(db_session: AsyncSession):
    endpoint = await _seed_endpoint(db_session, encrypt=True)

    row = (await _raw(db_session, "SELECT headers, query_params, body, encrypt_request_data FROM endpoints WHERE type = 'MONITOR'"))[0]
    for stored in row[:3]:
        assert _SECRET not in stored
        assert ENCRYPTED_PREFIX in stored
    assert row[3]

    db_session.expunge_all()
    loaded = await SQLEndpointRepository(db_session).get_by_id(endpoint.id)
    assert loaded is not None
    assert loaded.encrypt_request_data is True
    assert loaded.headers == {"Authorization": f"Bearer {_SECRET}"}
    assert loaded.query_params == {"key": _SECRET}
    assert loaded.body == {"password": _SECRET}


@pytest.mark.anyio
async def test_toggling_encryption_rewrites_the_stored_data(db_session: AsyncSession):
    endpoint = await _seed_endpoint(db_session, encrypt=False)

    def _update(encrypt: bool) -> None:
        endpoint.update_details(
            name=endpoint.name, method=endpoint.method, path=endpoint.path, base_url_override=None,
            headers=endpoint.headers, query_params=endpoint.query_params, body=endpoint.body,
            encrypt_request_data=encrypt, auth_mode=EndpointAuthModeEnum.INHERIT, auth_type=AuthTypeEnum.NONE, auth_config=None,
            timeout_seconds=30.0, verify_ssl=True,
            expected_status=200, match_mode=ResponseMatchModeEnum.STATUS_ONLY, expected_response=None,
        )

    _update(True)
    await SQLEndpointRepository(db_session).save(endpoint)
    assert _SECRET not in "".join((await _raw(db_session, "SELECT headers, body FROM endpoints WHERE type = 'MONITOR'"))[0])

    _update(False)
    await SQLEndpointRepository(db_session).save(endpoint)
    stored = (await _raw(db_session, "SELECT headers, body, encrypt_request_data FROM endpoints WHERE type = 'MONITOR'"))[0]
    assert _SECRET in stored[0] and not stored[2]
    assert endpoint.headers == {"Authorization": f"Bearer {_SECRET}"}


@pytest.mark.anyio
async def test_locked_vault_blocks_reading_encrypted_endpoint_but_not_plain_one(db_session: AsyncSession):
    project, environment = await _seed_project(db_session)
    encrypted = await _seed_endpoint(db_session, encrypt=True, project=project, environment=environment)
    plain = await _seed_endpoint(db_session, encrypt=False, project=project, environment=environment)
    db_session.expunge_all()
    stored_before = await _raw(db_session, "SELECT id, headers, body FROM endpoints WHERE type = 'MONITOR' ORDER BY id")

    key_holder.clear()
    repo = SQLEndpointRepository(db_session)
    locked_endpoint = await repo.get_by_id(encrypted.id)
    plain_endpoint = await repo.get_by_id(plain.id)
    assert locked_endpoint is not None and plain_endpoint is not None

    assert plain_endpoint.headers == {"Authorization": f"Bearer {_SECRET}"}
    with pytest.raises(EncryptionUnavailableError):
        _ = locked_endpoint.headers

    locked_endpoint.mark_check_attempted(locked_endpoint.created_at)
    await repo.save(locked_endpoint)
    assert await _raw(db_session, "SELECT id, headers, body FROM endpoints WHERE type = 'MONITOR' ORDER BY id") == stored_before

    with pytest.raises(EncryptionUnavailableError):
        locked_endpoint.set_request_data(headers={"X": "y"}, query_params=None, body=None, encrypt=True)

# endregion Endpoint request data (opt-in)


# region Environment token/refresh requests (type != monitor, always encrypted)

@pytest.mark.anyio
async def test_token_request_is_an_encrypted_endpoint_row(db_session: AsyncSession):
    project, environment = await _seed_project(db_session)

    rows = await _raw(
        db_session,
        "SELECT type, headers, query_params, body, encrypt_request_data, project_id FROM endpoints",
    )
    assert len(rows) == 1
    type_, headers, query_params, body, encrypted, project_id = rows[0]
    assert type_ == "TOKEN"
    assert encrypted
    for stored in (headers, query_params, body):
        assert _SECRET not in stored
        assert ENCRYPTED_PREFIX in stored
    assert project_id == project.id.hex  # filled from the environment at insert time


@pytest.mark.anyio
async def test_token_request_round_trips_through_the_environment(db_session: AsyncSession):
    project, _ = await _seed_project(db_session)
    db_session.expunge_all()

    loaded = await SQLProjectRepository(db_session).get_with_monitoring(project.id)
    assert loaded is not None and loaded.monitoring is not None
    env = loaded.monitoring.environments[0]
    assert env.has_token_request and not env.has_refresh_request
    assert env.token_request is not None
    assert env.token_request.headers == {"X-Client-Secret": _SECRET}
    assert json.loads(env.token_request.body or "")["password"] == _SECRET
    assert env.token_access_field == "token"


@pytest.mark.anyio
async def test_changing_a_request_updates_the_row_and_clearing_deletes_it(db_session: AsyncSession):
    project, environment = await _seed_project(db_session)
    first_id = (await _raw(db_session, "SELECT id FROM endpoints"))[0][0]

    environment.set_token_request(
        method="POST", path="/v2/login", headers={}, query_params={}, body=None,
        access_field=None, refresh_field=None,
    )
    environment.set_refresh_request(method="POST", path="/refresh", headers={}, query_params={}, body=None)
    await SQLProjectRepository(db_session).save(project)

    rows = await _raw(db_session, "SELECT id, type, path FROM endpoints ORDER BY type")
    assert [(r[1], r[2]) for r in rows] == [("REFRESH", "/refresh"), ("TOKEN", "/v2/login")]
    assert next(r[0] for r in rows if r[1] == "TOKEN") == first_id  # same row, updated in place

    environment.clear_token_request()
    environment.clear_refresh_request()
    await SQLProjectRepository(db_session).save(project)
    assert await _raw(db_session, "SELECT id FROM endpoints") == []


@pytest.mark.anyio
async def test_an_environment_cannot_have_two_token_requests(db_session: AsyncSession):
    _, environment = await _seed_project(db_session)

    db_session.add(
        Endpoint.create_request(
            environment_id=environment.id, type=EndpointTypeEnum.TOKEN, method="POST", path="/other"
        )
    )
    with pytest.raises(IntegrityError):
        await db_session.commit()
    await db_session.rollback()


@pytest.mark.anyio
async def test_removing_an_environment_removes_its_requests(db_session: AsyncSession):
    project, environment = await _seed_project(db_session)
    assert project.monitoring is not None
    project.monitoring.remove_environment(environment.id)
    await SQLProjectRepository(db_session).save(project)
    assert await _raw(db_session, "SELECT id FROM endpoints") == []


@pytest.mark.anyio
async def test_token_requests_are_invisible_to_every_monitored_endpoint_query(db_session: AsyncSession):
    project, environment = await _seed_project(db_session)
    environment.set_refresh_request(method="POST", path="/refresh", headers={}, query_params={}, body=None)
    await SQLProjectRepository(db_session).save(project)
    token_id = (await _raw(db_session, "SELECT id FROM endpoints WHERE type = 'TOKEN'"))[0][0]
    monitored = await _seed_endpoint(db_session, encrypt=False, project=project, environment=environment)

    repo = SQLEndpointRepository(db_session)
    assert [e.id for e in await repo.list_active()] == [monitored.id]
    items, total = await repo.list_paginated(1, 50)
    assert total == 1 and [e.id for e in items] == [monitored.id]
    assert [e.id for e in await repo.list_by_project_id(project.id)] == [monitored.id]
    assert await repo.count_by_project_id(project.id) == 1
    assert await repo.count_by_project_ids([project.id]) == {project.id: 1}
    assert await repo.get_by_id(UUID(token_id)) is None
    assert await repo.list_by_ids([UUID(token_id)]) == []
    # An environment holding only auth requests is not "in use" by monitored endpoints.
    empty_project, empty_env = await _seed_project(db_session, name="Other")
    assert await repo.exists_by_environment_id(empty_env.id) is False

    exported = await SQLDataTransferRepository(db_session).list_endpoints()
    assert [e.id for e in exported] == [monitored.id]


@pytest.mark.anyio
async def test_locked_vault_loads_projects_but_blocks_reading_token_requests(db_session: AsyncSession):
    project, _ = await _seed_project(db_session)
    db_session.expunge_all()

    key_holder.clear()
    loaded = await SQLProjectRepository(db_session).get_with_monitoring(project.id)
    assert loaded is not None and loaded.monitoring is not None
    env = loaded.monitoring.environments[0]
    assert env.has_token_request  # plain columns only — no key needed
    assert env.token_request is not None
    with pytest.raises(EncryptionUnavailableError):
        _ = env.token_request.headers

# endregion Environment token/refresh requests (type != monitor, always encrypted)
