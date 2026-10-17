# Architecture & Coding Standards

> **Context**: Uptime — a single-user desktop app (PyWebView) that acts as a personal control panel for
> your projects. Its Monitoring capability schedules HTTP health checks against user-defined
> endpoints and notifies you (OS notification and/or email) when a project goes down. More capabilities are expected over time.
> Python 3.12 backend (Clean Architecture · DDD · CQRS) + Angular 21 frontend, packaged as one
> Windows app.
>
> Act as a senior developer. For backend patterns see `/backend-expert`. For frontend patterns see
> `/frontend-expert`. For scaffolding a new backend feature see `/new-feature`. For writing tests
> see `/write-tests`.

---

## Clean Code Priorities

1. **Always use type hints** on all public signatures (backend); avoid `any` in TypeScript.
2. **Async-first** — prefer `async def` for backend handlers and services.
3. **Use `uv`** for Python deps (`uv add`, `uv sync`); `npm` for frontend deps.
4. **Avoid `# type: ignore`** — fix the root cause instead.
5. **Before implementing anything new**, check if it already exists in the project.
6. **After finishing a backend task**, run `uv run ty check backend` (the whole tree — `main.py`
   and `desktop_main.py` live directly under `backend/`, outside `src`/`tests`, and are otherwise
   never type-checked or covered by any test) and `uv run pytest` (from repo root) to verify.
7. **Only add `.md` files** in `/docs` when explaining a specific task/feature is necessary.
8. **Input validation belongs at the Pydantic boundary** — the request DTOs in
   `application/dto/<entity>/requests.py`. Handlers never catch `ValueError` from value objects.
9. **Schema changes need an Alembic revision** in the same change (see `docs/database-migrations.md`).
   The app migrates databases at startup and when restoring a backup, and a test fails if the
   models and migrations disagree.
10. **Commands/queries never raise for expected failures** — they return `DTO | Failure` (see
   `/backend-expert`). Routers translate `Failure` into an `HTTPException`.

---

## Technology Stack

| Layer               | Technology                                                                 |
| ------------------- | -------------------------------------------------------------------------- |
| Language            | Python 3.12+ (backend) · TypeScript (frontend)                             |
| Web Framework       | FastAPI (async endpoints)                                                  |
| ORM / Database      | SQLAlchemy 2.x (async engine/AsyncSession, `aiosqlite`) over SQLite         |
| Migrations          | Alembic (via `.scripts/migrate.py`)                                        |
| Scheduler           | APScheduler 3.11 (`BackgroundScheduler` + `SQLAlchemyJobStore`)            |
| Validation          | Pydantic v2 (camelCase on the wire via `to_camel`)                         |
| Email               | SMTP via `aiosmtplib` (daily failure report; any provider)                 |
| Encryption          | `cryptography.Fernet` + Argon2id (envelope-encrypted vault)                |
| Desktop shell       | PyWebView + pystray (tray icon), packaged via PyInstaller + Inno Setup     |
| Frontend            | Angular 21 (standalone, signals) + PrimeNG 21 (MIT) + ngx-translate (en/ar, RTL) |
| Python deps         | `uv`                                                                       |
| Python type checker | `ty`                                                                       |
| Python lint         | `ruff`                                                                     |

---

## Project Layout

```
Uptime/
├── version.json              # single source of truth for app version
├── .scripts/                 # sync_version.py, migrate.py, build_desktop.py, clean_pycache.py,
│   │                           desktop.spec (PyInstaller spec)
│   └── templates/installer/  # uptime.iss.template, uptime.nsi.template
├── .build/                   # gitignored — every generated build artifact, nothing else writes
│   │                           outside this dir. installer/ (rendered .iss/.nsi), frontend/
│   │                           (ng build output), pyinstaller/ (PyInstaller workpath), dist/
│   │                           (packaged .exe + final installer .exe)
├── backend/
│   ├── main.py                # dev entrypoint (pairs with `ng serve`)
│   ├── desktop_main.py         # packaged-build entrypoint, a few lines: calls src/desktop/app.py
│   ├── configurations.json     # runtime config (app/network/database/scheduler sections)
│   ├── alembic/
│   ├── src/
│   │   ├── api/                # FastAPI routers, models.py (input validation), dependencies.py (DI)
│   │   ├── application/        # commands/, queries/, dto/, interfaces/, common/ (Failure, paged response)
│   │   ├── domain/              # aggregates/, common/ (Base, BaseAggregate), interfaces/ (repo Protocols)
│   │   ├── infrastructure/      # repositories/, services/, tasks/ (APScheduler executors), database/
│   │   ├── desktop/             # the PyWebView shell, outside the clean-architecture layers:
│   │   │   │                      app.py (wiring + main loop), server.py, api_client.py,
│   │   │   ├── bridge/            # LaunchApi, the js_api object the page calls
│   │   │   ├── window/            # geometry, state_store (window.json), session, host
│   │   │   ├── tray/              # icon.py (menu), images.py
│   │   │   └── win32/             # ctypes only, knows nothing about Uptime (constants, user32,
│   │   │                            window_frame, pointer, menu, screen)
│   │   ├── i18n/                # keys.py + locales/en.json + ar.json
│   │   └── shared/              # logger, configuration
│   └── tests/
└── frontend/
    └── src/app/
        ├── core/                # dtos/, services/, guards/, interceptors/, constants/
        ├── layout/shell/         # sidebar + topbar shell (behind unlockedGuard)
        └── pages/                # one folder per route, all lazy-loaded via loadComponent
```

---

## Dependency Rule (backend)

```
API  →  Application  →  Domain
              ↓
        Infrastructure
```

- **Domain** — zero imports from any other layer.
- **Application** — imports Domain + its own `interfaces/` only.
- **Infrastructure** — implements Domain `Protocol` (repositories) + Application `ABC` (services).
- **API** — wires everything via `dependencies.py`.

Exceptions:

- SQLAlchemy `Base` lives in `domain/common/base.py`.
- DTOs in `application/dto/<entity>/` are Pydantic models, not dataclasses, split by direction:
  `requests.py` (validated input — the Pydantic boundary of rule 8, used by routers as request
  bodies and mapped to a command) and `responses.py` (output shapes, no validation). Response
  DTOs carry no behavior, so routers use them directly as `response_model=...` and return them
  as-is — no separate API-layer model duplicating the same fields. Commands and queries stay
  frozen dataclasses. The shared `CAMEL_CONFIG` lives in `application/dto/camel_config.py`.

---

## Cross-Cutting Conventions

- **Errors are values, not exceptions.** Command/query handlers return `SomeDTO | Failure`
  (`application/common/failure.py`). Routers do `if isinstance(result, Failure): raise
HTTPException(status_code=result.http_status, detail=result.code)`.
- **i18n keys**, not English strings, flow through `Failure`/`HTTPException.detail`. Defined as
  nested classes in `i18n/keys.py`, accessed as `Keys.<entity>.<key>` (e.g. `Keys.project.not_found`).
  Add matching entries to both `i18n/locales/en.json` and `ar.json`.
- **Security model** (single-user desktop app, no per-user auth): `require_launch_token`
  (`api/security.py`) proves a request came from this app's own PyWebView window; `require_unlocked`
  additionally requires the encryption vault to be unlocked (423 otherwise). Applied per-router in
  `api/routers/routers.py`, not per-endpoint. The vault unlocks by nothing, a master password, or the
  Windows lock (Windows Hello via `IWindowsVerifier`; the backend itself raises the prompt, so the UI
  cannot skip it).
- **`#region` / `#endregion` folding** — used in both backend (aggregates, `dependencies.py`,
  services) and frontend (components, services) once a file grows past ~60–100 lines. See the
  expert skills for the standard region names per file type.
- **camelCase on the wire everywhere** — every Pydantic DTO/request model uses
  `alias_generator=to_camel`; the one deliberate exception is `CronJob.trigger_config`, an opaque
  snake_case JSON blob. TypeScript DTOs mirror the camelCase shape directly.
- **Versioning**: bump `version.json` at the repo root, then run
  `uv run python .scripts/sync_version.py` — it propagates the version into `pyproject.toml`,
  `backend/configurations.json`, and `frontend/package.json`, and renders every installer script
  in `.scripts/templates/installer/*.template` into `.build/installer/` with the version
  substituted (currently Inno Setup and NSIS). Never hand-edit a generated
  `.build/installer/*.iss`/`*.nsi` file or the version in more than one place — edit the template
  instead.
- **Build output**: every artifact `sync_version.py`/`build_desktop.py` generate — installer
  scripts, the `ng build` output, the PyInstaller work dir, the packaged `.exe`, the final
  installer `.exe` — lands under the single gitignored `.build/` directory at the repo root.
  Nothing is ever written into `backend/` or `frontend/` by these scripts.
