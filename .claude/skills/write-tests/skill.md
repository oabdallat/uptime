---
name: write-tests
description: Test-writing reference for the Uptime backend — file layout, fixture usage, response shapes, launch-token/vault auth, assertion patterns.
---

## Use this skill when

- Writing new tests for any backend feature
- Deciding which test type to use (unit vs integration)
- Working with the launch-token/vault auth model, mocks, or response assertions

---

# Test Types

| Type            | What it tests                                               | File name pattern            | Uses DB?               |
| --------------- | ----------------------------------------------------------- | ---------------------------- | ---------------------- |
| Domain unit     | Aggregate factory + validation/state transitions            | `test_<entity>_aggregate.py` | No                     |
| Service unit    | Infra service (crypto, response matching, trigger building) | `test_<service>_unit.py`     | No                     |
| API integration | HTTP round-trip through FastAPI                             | `test_<feature>_api.py`      | Yes (SQLite in-memory) |

Only write a domain-unit file for an aggregate when it has real invariants to test (e.g.
`CronJob`'s `trigger_config` shape per `trigger_type`) — simple aggregates are already covered by
their API integration tests.

---

# File Layout

```
backend/tests/
├── conftest.py             ← shared fixtures (db_session, client, launch_headers)
├── test_<x>_aggregate.py   ← pure domain unit tests, no fixtures needed
├── test_<x>_unit.py        ← service unit tests, no fixtures needed
└── test_<x>_api.py         ← API integration tests (use client / launch_headers)
```

---

# Fixtures (from `conftest.py`)

| Fixture          | Type         | What it provides                                                                                                                        |
| ---------------- | ------------ | --------------------------------------------------------------------------------------------------------------------------------------- |
| `db_session`     | `Session`    | Fresh SQLite in-memory session, tables created + dropped per test                                                                       |
| `client`         | `TestClient` | FastAPI test client wired to the SQLite session; app startup runs for real (auto-bootstraps an unprotected vault + default AppSettings) |
| `launch_headers` | `dict`       | `{"X-Launch-Token": <the real token>}` — attach to every request; without it every route (except `/health`) returns 401                 |
| `server_client`  | `TestClient` | Same as `client`, but the app is created in **server mode** (admin-password sessions instead of the launch token)                       |
| `auth_headers`   | `dict`       | Signs `server_client` in (cookie lands in its jar) and returns the CSRF header `{"X-Requested-With": "Uptime"}` — attach to state-changing server requests |
| `server_mode`    | `None`       | Just switches the process to server mode for the test; create the app/handlers after it                                                  |

There is no per-user login and no `bypass_auth`/`registered_user`-style fixture — this is a
single-user desktop app. The vault auto-bootstraps **unprotected and unlocked** on app startup, so
most tests need nothing beyond `client` + `launch_headers`. Only set a master password
(`POST /api/v1/vault/password`) in tests that specifically exercise the protected/locked vault
path.

---

# Domain Unit Tests

No fixtures needed — instantiate aggregates directly via their factory.

```python
# test_cron_job_aggregate.py
import pytest
from src.domain.aggregates.cron_job.cron_job import CronJob
from src.domain.aggregates.cron_job.cron_job_errors import InvalidCronTriggerConfigError
from src.domain.aggregates.cron_job.trigger_type_enum import TriggerTypeEnum

def _make(trigger_type: TriggerTypeEnum, trigger_config: dict) -> CronJob:
    return CronJob.create(
        name="job", trigger_type=trigger_type, trigger_config=trigger_config,
        timezone="UTC", scope_type=CronJobScopeEnum.ALL,
    )

class TestTriggerConfigValidation:
    def test_once_requires_valid_iso_run_at(self):
        job = _make(TriggerTypeEnum.ONCE, {"run_at": "2026-08-09T08:00:00"})
        assert job.trigger_type == TriggerTypeEnum.ONCE

    def test_once_rejects_missing_run_at(self):
        with pytest.raises(InvalidCronTriggerConfigError):
            _make(TriggerTypeEnum.ONCE, {})
```

Group related cases in a `class Test<Behavior>:` block. Rule: one test per valid state path, one
test per guard clause that should raise.

---

# Service Unit Tests (no DB)

Instantiate the service directly in `setup_method`. Use `monkeypatch` for env vars — never
`os.environ[...]` directly.

```python
# test_vault_crypto_unit.py
from src.infrastructure.services.vault_crypto_service import VaultCryptoService

class TestVaultCryptoService:
    def setup_method(self) -> None:
        self._svc = VaultCryptoService()

    def test_dek_round_trips_through_password_derived_kek(self):
        dek = self._svc.generate_dek()
        salt = self._svc.generate_salt()
        kek = self._svc.derive_kek_from_password("correct horse battery staple", salt, 2, 8192, 1)
        wrapped = self._svc.wrap_dek(dek, kek)
        assert self._svc.unwrap_dek(wrapped, kek) == dek

    def test_wrong_password_fails_to_unwrap(self):
        ...
        assert self._svc.unwrap_dek(wrapped, wrong_kek) is None
```

---

# API Integration Tests

Every request needs `headers=launch_headers` or it 401s. No further auth setup needed unless the
test is specifically about vault protection/locking.

```python
# test_project_api.py
from fastapi.testclient import TestClient
from src.i18n.keys import Keys

def test_create_project_with_none_auth(client: TestClient, launch_headers: dict):
    response = client.post(
        "/api/v1/projects",
        json={"name": "Prod API", "baseUrl": "https://api.example.com"},
        headers=launch_headers,
    )
    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Prod API"
    assert body["authType"] == "none"

def test_create_project_duplicate_name_returns_409(client: TestClient, launch_headers: dict):
    payload = {"name": "Prod API", "baseUrl": "https://api.example.com"}
    client.post("/api/v1/projects", json=payload, headers=launch_headers)
    response = client.post("/api/v1/projects", json=payload, headers=launch_headers)
    assert response.status_code == 409
    assert response.json()["message_code"] == Keys.project.already_exists

def test_create_project_missing_field_returns_422(client: TestClient, launch_headers: dict):
    response = client.post("/api/v1/projects", json={}, headers=launch_headers)
    assert response.status_code == 422
    assert "validations" in response.json()
```

## Testing the locked-vault path

```python
def test_projects_require_unlocked_vault(client: TestClient, launch_headers: dict):
    client.post("/api/v1/vault/password", json={"newPassword": "hunter22"}, headers=launch_headers)
    client.post("/api/v1/vault/lock", headers=launch_headers)

    response = client.get("/api/v1/projects", headers=launch_headers)
    assert response.status_code == 423
    assert response.json()["message_code"] == Keys.vault.locked
```

## Testing the launch-token gate itself

```python
def test_missing_launch_token_returns_401(client: TestClient):
    response = client.get("/api/v1/projects")
    assert response.status_code == 401
    assert response.json()["message_code"] == Keys.vault.invalid_launch_token
```

## Mocking infra dependencies (scheduler, HTTP checker, email)

```python
@pytest.fixture
def client_with_mock_scheduler(client: TestClient, mock_scheduler) -> TestClient:
    from src.api.dependencies import get_scheduler_service
    client.app.dependency_overrides[get_scheduler_service] = lambda: mock_scheduler
    yield client
    client.app.dependency_overrides.pop(get_scheduler_service, None)
```

Always `pop()` overrides individually — never `clear()` (that would also remove fixtures the app
startup itself relies on).

---

# Response Shapes (what to assert)

| Scenario         | Status                  | Body shape                                                                            |
| ---------------- | ----------------------- | ------------------------------------------------------------------------------------- |
| Created          | 201                     | Raw DTO fields directly: `data["id"]`, `data["name"]`                                 |
| Success          | 200                     | Raw DTO fields, or `PagedResponseDTO` shape (`data`/`totalCount`/`pageNo`/`pageSize`) |
| Client error     | 400/401/403/404/409/423 | `{"message": "...", "message_code": "feature.key"}`                                   |
| Validation error | 422                     | `{"validations": {"field": "msg"}}`                                                   |
| No content       | 204                     | Empty body                                                                            |

**Always assert `message_code`** (stable i18n key from `Keys`) — not `message` (translated,
language-dependent).

```python
# ✅ correct
assert response.json()["message_code"] == Keys.project.not_found

# ✗ wrong — message text changes with language/wording updates
assert "not found" in response.json()["message"].lower()
```

---

# What Not to Test

- Don't test translated `message` text (it changes by language and content updates) — assert
  `message_code` instead.
- Don't test framework behaviour (FastAPI routing, Pydantic serialization).
- Don't use `os.environ[...]` directly — use `monkeypatch.setenv()`.
- Don't leave timing/performance assertions in pytest — they're flaky in CI.
- Don't write tests that only `print()` with no assertions.
- Don't reach for a `bypass_auth`-style fixture — it doesn't exist here; use `launch_headers`.
