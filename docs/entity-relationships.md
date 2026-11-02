# Entity Relationships

Domain model for Uptime's SQLite schema, as defined under
`backend/src/domain/aggregates/`. `Project` is the shared anchor; the
**Monitoring** capability (health checks) hangs an optional 1:1 profile off
it, so a project can have it enabled or not.

## Overview

```mermaid
erDiagram
    PROJECT ||--o| PROJECT_MONITORING_PROFILE : enables
```

A project can have the profile or (briefly) not. The profile is
cascade-deleted with its project (`cascade="all, delete-orphan"`).

## Monitoring domain

Health-check scheduling: named environments (base URLs) hold endpoints,
cron jobs schedule checks across a scope, and every execution is recorded as
a `CheckRun` of `EndpointCheckResult` rows.

```mermaid
erDiagram
    PROJECT {
        uuid id PK
        string name UK
        string description
        string icon
        string color
        bool is_active
        datetime last_notified_at
    }
    PROJECT_MONITORING_PROFILE {
        uuid id PK
        uuid project_id FK
    }
    PROJECT_ENVIRONMENT {
        uuid id PK
        uuid monitoring_profile_id FK
        string name
        string base_url
        bool is_default
        int sort_order
        enum auth_type "none | basic | bearer | api_key | oauth2 | login_request"
        json auth_config "encrypted; secrets are write-only"
        string token_access_field "login request: how to read the response"
        string token_refresh_field
        string cached_access_token_encrypted
        string cached_refresh_token_encrypted
    }
    ENDPOINT {
        uuid id PK
        uuid project_id FK
        uuid environment_id FK
        enum type "monitor | token | refresh"
        string name
        string method
        string path
        string base_url_override "optional; replaces the environment base_url"
        json headers
        json query_params
        json body
        bool encrypt_request_data
        enum auth_mode "inherit | none | custom"
        enum auth_type "custom only: basic | bearer | api_key | oauth2"
        json auth_config "custom only; encrypted"
        string cached_access_token_encrypted
        string cached_refresh_token_encrypted
        float timeout_seconds
        bool verify_ssl
        int expected_status
        enum match_mode
        json expected_response
        bool is_active
        enum status "cached from latest check"
        string last_error
        datetime last_checked_at
    }
    CRON_JOB {
        uuid id PK
        string name
        enum trigger_type "once/interval/daily/weekly/cron"
        json trigger_config "shape depends on trigger_type"
        string timezone
        enum scope_type "all/project/endpoints"
        uuid project_id FK "set only when scope=project"
        bool is_enabled
        datetime last_run_at
    }
    CHECK_RUN {
        uuid id PK
        uuid cron_job_id FK "null = ad-hoc run"
        datetime started_at
        datetime finished_at
        int total_count
        int healthy_count
        int corrupted_count
        int unreachable_count
        int skipped_locked_count
    }
    ENDPOINT_CHECK_RESULT {
        uuid id PK
        uuid check_run_id FK
        uuid endpoint_id FK
        enum status
        int http_status
        int duration_ms
        string error
        string response_snapshot
    }

    PROJECT ||--o| PROJECT_MONITORING_PROFILE : enables
    PROJECT_MONITORING_PROFILE ||--o{ PROJECT_ENVIRONMENT : defines
    PROJECT ||--o{ ENDPOINT : owns
    PROJECT_ENVIRONMENT ||--o{ ENDPOINT : "resolves against"
    PROJECT |o--o{ CRON_JOB : "scope = project"
    CRON_JOB }o--o{ ENDPOINT : "scope = endpoints (join: cron_job_endpoint)"
    CRON_JOB |o--o{ CHECK_RUN : triggers
    CHECK_RUN ||--o{ ENDPOINT_CHECK_RESULT : contains
    ENDPOINT ||--o{ ENDPOINT_CHECK_RESULT : "checked in"
```

Notes:

- `CronJob.trigger_config` is a JSON blob whose shape depends on
  `trigger_type`; validated in the aggregate itself (SQLite can't
  schema-check it), not just at the Pydantic boundary.
- A `CronJob` scoped to `ENDPOINTS` links to endpoints many-to-many through
  the `cron_job_endpoint` join table; a `PROJECT`-scoped job uses
  `project_id` instead; an `ALL`-scoped job uses neither.
- `CheckRun`/`EndpointCheckResult` are high-volume time-series data, hard-deleted
  by a retention job (`AppSettings.check_run_retention_days`) — not soft-deletable.
- `Endpoint.status`/`last_checked_at` are caches, only ever written by
  `mark_checked` alongside a real (non-skipped) result, so they can't drift
  from the check-run history.
- **Authentication.** An environment has one auth method (`AuthHolderMixin`: `auth_type`, an
  encrypted `auth_config`, and the token it last obtained). An endpoint's `auth_mode` is `inherit`
  (the environment's method, the default), `none`, or `custom` (its own `basic`/`bearer`/`api_key`/
  `oauth2`; a login request is environment-only). Secrets inside `auth_config` (passwords, tokens,
  keys, client secrets) are write-only: responses carry only the names of the ones that are set,
  and an update that omits one keeps the stored value (`domain/common/auth_config.py`).
  `basic`/`bearer`/`api_key` are static; `oauth2` and `login_request` fetch a token, cache it, and
  renew it on a 401 (`AuthService`).
- With the `login_request` method, the environment's login and token-refresh requests are `ENDPOINT` rows with
  `type` = `token` / `refresh` (at most one of each per environment — partial unique
  index), owned by `ProjectEnvironment.token_request` / `.refresh_request`. They are
  always stored encrypted, never monitored, and invisible to every monitored-endpoint
  query (`Endpoint.monitored_filter()`: lists, counts, cron scopes, reports, export).
  Their `project_id` is filled in at insert time from the environment.
- `Endpoint` request data (headers/params/body) is plain JSON unless
  `encrypt_request_data` is set; encrypted endpoints are skipped (`SKIPPED_LOCKED`)
  while a password-protected vault is locked. The fetched bearer tokens
  (`cached_*_token_encrypted`) are always encrypted.

## Singleton control rows

Two tables hold exactly one row each (`id = 1`), with no relationship to
`Project` — app-wide config that a desktop app has no server-side `.env`
editing story for.

**`app_vault`** — master-password protection state for the encryption
vault. Envelope encryption: this row only ever re-wraps one DEK (`is_protected`,
`wrapped_dek`, `key_check`, `kdf_salt`, `kdf_time_cost`,
`kdf_memory_cost_kib`, `kdf_parallelism`); it never touches encrypted
project data directly. `windows_lock` adds a third unlock method: the DEK stays
wrapped by DPAPI (so there is nothing to forget or lose), but unlocking first asks
Windows Hello to confirm the person at the keyboard. A vault is unlocked by nothing,
a master password, or the Windows lock, never two at once (`AppVault.unlock_method`).

**App settings** — typed groups stored as key/value rows (`AppConfiguration`):
`EmailProviderSettings` (SMTP; the password is encrypted), `NotificationSettings`
(`os_enabled`, `email_enabled`, `email_recipients`, `renotify_after_hours`),
`MonitoringSettings` (`check_run_retention_days`, `default_endpoint_timeout_seconds`),
plus security and setup state. Adding a setting needs no migration.

`Project.last_notified_at` is when the user was last told the project is down. While it is
younger than `renotify_after_hours`, further failures in that project are not announced.

## Aggregate boundaries

Only three entities are `BaseAggregate` (soft-delete + audit fields + domain
events); everything else is a plain `Base` + `TimestampMixin` child, a join
table, or one of the two singletons above — deleted for real, not
soft-deleted, when their parent goes.

| Aggregate root | Owns (cascade delete-orphan)                                |
| -------------- | ----------------------------------------------------------- |
| `Project`      | `ProjectMonitoringProfile` (1:1)                            |
| `Endpoint`     | — (references a project + environment, not owned by either) |
| `CronJob`      | — (many-to-many to endpoints via join table)                |

Every other table — `ProjectEnvironment`, `CheckRun`/`EndpointCheckResult`,
`AppVault`, `AppSettings` — is a child entity or singleton row with
`TimestampMixin` only, deleted permanently alongside its owner.

---

_Generated from `backend/src/domain/aggregates/**` — regenerate by re-reading
the aggregate files rather than trusting this snapshot once the schema
changes._
