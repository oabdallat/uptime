---
name: backend-expert
description: Uptime Python backend reference — naming conventions, DTO/command/query structure, domain patterns, DI wiring, Failure return type, i18n keys, APScheduler tasks.
---

## Use this skill when

- Creating or modifying any aggregate, repository, command, query, DTO, or service
- Adding a new API endpoint or wiring DI in `api/dependencies.py`
- Writing APScheduler-triggered tasks, infrastructure services, or application interfaces

Apply all patterns below exactly — they're drawn directly from the existing codebase, not a template.

---

# File & Directory Layout

```
application/
├── commands/<entity>/
│   ├── __init__.py              ← re-exports every Command + CommandHandler, with __all__
│   └── <action>_<entity>_command.py
├── queries/<entity>/
│   ├── __init__.py              ← re-exports every Query + QueryHandler
│   └── <action>_<entity>_query.py
├── dto/
│   ├── camel_config.py          ← shared CAMEL_CONFIG for every request/response DTO
│   └── <entity>/
│       ├── requests.py          ← validated Pydantic request DTOs (the input boundary)
│       └── responses.py         ← response DTOs (no validation)
├── interfaces/
│   └── i_<service>_service.py   ← ABC
└── common/
    ├── failure.py
    └── paged_response_dto.py    ← shared generic

domain/
├── aggregates/<entity>/
│   ├── __init__.py
│   ├── <entity>.py
│   ├── <entity>_errors.py
│   └── <entity>_<name>_enum.py   (one file per enum, if any)
└── interfaces/
    └── i_<entity>_repository.py  ← Protocol

infrastructure/
├── repositories/
│   └── <entity>_repository.py    ← class SQL<Entity>Repository (no leading `sql_` in the filename)
├── services/
│   └── <service>_service.py
└── tasks/
    └── <feature>_executor.py     ← APScheduler-invoked module-level functions
```

---

# Naming Conventions

## Files

| Kind                 | Pattern                                        | Example                                                  |
| -------------------- | ---------------------------------------------- | -------------------------------------------------------- |
| DTO module           | `<entity>/requests.py` · `<entity>/responses.py` | `project/responses.py` (every response DTO for that entity) |
| Command              | `<action>_<entity>_command.py`                 | `create_project_command.py`                              |
| Query                | `<action>_<entity>_query.py` (or `get_/list_`) | `list_projects_query.py`                                 |
| Repository interface | `i_<entity>_repository.py`                     | `i_project_repository.py`                                |
| Repository impl      | `<entity>_repository.py`                       | `project_repository.py`                                  |
| Service interface    | `i_<name>_service.py`                          | `i_http_checker_service.py`                              |
| Service impl         | `<name>_service.py`                            | `http_checker_service.py`                                |
| Aggregate            | `<entity>.py` inside its package               | `project.py`                                             |
| Errors               | `<entity>_errors.py`                           | `cron_job_errors.py`                                     |
| Enum                 | `<entity>_<name>_enum.py`                      | `trigger_type_enum.py`                                   |
| Task executor        | `<feature>_executor.py`                        | `retention_prune_executor.py`                               |

## Classes

| Kind                 | Pattern                                                | Example                                |
| -------------------- | ------------------------------------------------------ | -------------------------------------- |
| DTO (details)        | `<Entity>DetailsDTO`                                   | `ProjectDetailsDTO`                    |
| DTO (list item)      | `<Entity>ListItemDTO`                                  | `ProjectListItemDTO`                   |
| Paged response       | `PagedResponseDTO[T]`                                  | `PagedResponseDTO[ProjectListItemDTO]` |
| Command              | `<Action><Entity>Command`                              | `CreateProjectCommand`                 |
| CommandHandler       | `<Action><Entity>CommandHandler`                       | `CreateProjectCommandHandler`          |
| Query                | `<Action><Entity>Query` (`Get`/`List`)                 | `ListProjectsQuery`                    |
| QueryHandler         | `<Action><Entity>QueryHandler`                         | `ListProjectsQueryHandler`             |
| Repository interface | `I<Entity>Repository`                                  | `IProjectRepository`                   |
| Repository impl      | `SQL<Entity>Repository`                                | `SQLProjectRepository`                 |
| Service interface    | `I<Name>Service`                                       | `IHttpCheckerService`                  |
| Aggregate            | PascalCase, no suffix                                  | `Project`, `CronJob`                   |
| Enum                 | `<Name>Enum`, `str, Enum`, lowercase snake_case values | `TriggerTypeEnum.ONCE = "once"`        |
| Domain error         | `<Reason>Error`                                        | `InvalidCronTriggerConfigError`        |

## General

- `snake_case` — functions, methods, variables, file names.
- `PascalCase` — classes.
- `UPPER_SNAKE_CASE` — module-level constants.
- Private handler/service fields use short aliases, not the full constructor param name:
  `self._projects = project_repository`, `self._crypto = crypto`. DI-wiring functions in
  `dependencies.py` mirror this: `project_repo: Annotated[IProjectRepository, Depends(...)]`.
- `from __future__ import annotations` at the top of command/query/aggregate files.

---

# Return Type — `Failure` Pattern

Every handler returns `SomeDTO | Failure` (or `PagedResponseDTO[T] | Failure`). Never raise for an
expected/known failure — only genuinely unexpected errors propagate as real exceptions (caught by
`general_exception_handler`).

```python
# application/common/failure.py
@dataclass(frozen=True)
class Failure:
    code: str            # an i18n key, e.g. Keys.project.not_found
    http_status: int = 400

    @classmethod
    def unauthorized(cls, code: str) -> "Failure": ...   # 401
    @classmethod
    def forbidden(cls, code: str) -> "Failure": ...       # 403
    @classmethod
    def not_found(cls, code: str) -> "Failure": ...       # 404
    @classmethod
    def conflict(cls, code: str) -> "Failure": ...        # 409
    @classmethod
    def locked(cls, code: str) -> "Failure": ...           # 423 (vault locked)
```

```python
# Success
return ProjectDetailsDTO(id=project.id, name=project.name, ...)

# Known failure — return, never raise
return Failure.not_found(Keys.project.not_found)
return Failure.conflict(Keys.project.already_exists)
```

In the router:

```python
result = await handler.handle(command)
if isinstance(result, Failure):
    raise HTTPException(status_code=result.http_status, detail=result.code)
return result
```

---

# DTOs

Per entity, `application/dto/<entity>/responses.py` holds every response DTO and
`requests.py` holds every validated request DTO (see "Request DTOs" under API Layer).

```python
# application/dto/project/responses.py
from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

class ProjectListItemDTO(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    id: UUID
    name: str
    description: str | None
    icon: str | None
    color: str | None
    is_active: bool
    has_monitoring: bool     # capability flag, not the capability's own fields —
    created_at: datetime     # see "Capability Profiles" below

class ProjectDetailsDTO(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)
    # ... full field set, no separate file
```

Paginated queries return `PagedResponseDTO[T]` (from `application/dto/paged_response_dto.py`):

```python
data: list[T]
total_count: int
page_no: int
page_size: int
```

It's also `ConfigDict(alias_generator=to_camel, populate_by_name=True)` — camelCase on the wire.

Building a DTO from an aggregate is a private module-level helper in the command/query file when
reused across handlers in that file, e.g. `_to_details_dto(project: Project) -> ProjectDetailsDTO`.

---

# Domain Layer

## Aggregate

```python
# domain/aggregates/project/project.py
from __future__ import annotations
from typing import Self
from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column, declared_attr
from src.domain.common.base_aggregate import BaseAggregate
from src.domain.common.base_pk import UUIDPK   # mixin FIRST in the class bases

class Project(UUIDPK, BaseAggregate):
    @declared_attr.directive
    def __tablename__(cls) -> str:
        return "projects"

    # region Columns
    name: Mapped[str] = mapped_column(String(128), nullable=False, unique=True, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    # endregion Columns

    # region Factory
    @classmethod
    def create(cls, *, name: str, ...) -> Self:
        return cls(name=name, ..., is_active=True)
    # endregion Factory

    # region Behaviour
    def deactivate(self) -> None:
        self.is_active = False

    @property
    def has_credentials(self) -> bool:
        return self.credentials_encrypted is not None
    # endregion Behaviour

    def __repr__(self) -> str:
        return f"<Project(id={self.id}, name='{self.name}')>"
```

- `create()` is `@classmethod`, keyword-only (`*,`), returns `Self`.
- Mutating methods are plain verbs (`deactivate`, `enable`, `record_run`), not setters.
- When an aggregate has a field whose valid shape depends on another field (e.g. `CronJob`'s
  `trigger_config` depends on `trigger_type` — SQLite can't schema-validate a JSON column), put a
  module-level `_validate_*` helper under a trailing `# region Validation helpers` block at the
  bottom of the file, called from both `create()` and the corresponding `update_*()` method, and
  raise a domain error from `<entity>_errors.py` on failure.
- `BaseAggregate` (via `domain/common/base_aggregate.py`) provides `created_at`/`updated_at`,
  `deleted_at`/`deleted_by` + `active_filter()`/`soft_delete()`/`restore()`. Query methods filter
  with `Project.active_filter()`. Note: the domain-events and `created_by`/`updated_by` audit-trail
  machinery on `BaseAggregate` is inherited scaffolding — check whether a given piece is actually
  wired up (dispatched/populated anywhere) before relying on it or copying the pattern forward.
- Singletons with no lifecycle beyond "the one row" (`AppVault`, `AppSettings`) inherit `Base`
  directly instead of `BaseAggregate` — no soft delete, no audit trail.
- Lean, hard-deleted rows (`CheckRun`, `EndpointCheckResult`) use `TimestampMixin` only.

## Capability Profiles — optional 1:1 children

`Project` is the running example above but is itself the reference implementation of a second
pattern: an entity whose real feature-specific data lives on an **optional** child aggregate rather
than flat columns, so a tool that doesn't use a capability never sees its columns. `Project` itself
only carries identity (`name`/`description`/`icon`/`color`/`is_active`); `monitoring` (auth +
named environments) is a separate aggregate hanging off it 1:1. Apply the same shape again for the
next capability this app grows.

```python
# domain/aggregates/project/project.py
monitoring: Mapped["ProjectMonitoringProfile | None"] = relationship(
    "ProjectMonitoringProfile", back_populates="project", uselist=False,
    cascade="all, delete-orphan",
)

@property
def has_monitoring(self) -> bool:
    return self.monitoring is not None

def enable_monitoring(self, profile: "ProjectMonitoringProfile") -> None:
    if self.monitoring is not None:
        raise MonitoringAlreadyEnabledError(str(self.id))
    self.monitoring = profile

def disable_monitoring(self) -> None:
    self.monitoring = None   # cascade="all, delete-orphan" deletes the profile + its children
```

- The "already enabled" guard is raised **inside the domain method**, not only pre-checked in the
  command handler — `enable_monitoring` must never silently clobber (and cascade-delete) an existing
  profile just because a caller forgot to check first. The command handler still catches the
  specific error and translates it to `Failure.conflict(...)`; the handler's own check (if any) is
  a redundant fast-path, not the source of truth.
- Child aggregates are lazy-loaded by default (`lazy="select"`, the SQLAlchemy default — do **not**
  set `lazy="selectin"` on the parent relationship). The repository decides what to eager-load per
  use case (`get_with_monitoring`, see below), so a plain identity read never drags in a profile's
  own child collections.
- A profile's _own_ children (e.g. `ProjectMonitoringProfile.environments`) may set
  `lazy="selectin"` on themselves — once you've loaded the profile at all, you generally want its
  children too.
- This shape is worth reaching for again whenever a new tool needs to hang genuinely
  tool-specific data off a shared entity without polluting that entity's base columns or forcing
  every reader to pay for data it doesn't use.

## Repository Interface — `Protocol` (structural typing)

```python
# domain/interfaces/i_project_repository.py
from typing import Protocol
from uuid import UUID

class IProjectRepository(Protocol):
    def save(self, project: Project) -> Project: ...
    def get_by_id(self, project_id: UUID) -> Project | None: ...           # identity only
    def get_with_monitoring(self, project_id: UUID) -> Project | None: ... # + selectinload(monitoring)
    def exists_by_name(self, name: str, exclude_id: UUID | None = None) -> bool: ...
    def list_paginated(self, page_no: int, page_size: int) -> tuple[list[Project], int]: ...
```

For an aggregate with capability profiles (see below), add one `get_with_<capability>` method per
capability rather than a single `get_full()` that always eager-loads everything — command/query
handlers call the narrowest one that covers what they touch.

## Domain Errors

```python
# domain/aggregates/cron_job/cron_job_errors.py
class CronJobNotFoundError(Exception):
    def __init__(self, cron_job_id: str | None = None) -> None:
        super().__init__(f"Cron job with ID '{cron_job_id}' not found." if cron_job_id else "Cron job not found.")

class InvalidCronTriggerConfigError(Exception):
    def __init__(self, trigger_type: str, reason: str) -> None:
        super().__init__(f"Invalid trigger config for '{trigger_type}': {reason}")
```

## Enum

```python
# domain/aggregates/cron_job/trigger_type_enum.py
from enum import Enum

class TriggerTypeEnum(str, Enum):
    ONCE = "once"
    INTERVAL = "interval"
```

---

# Application Layer

## Command

```python
# application/commands/project/create_project_command.py
from __future__ import annotations
from dataclasses import dataclass
from typing import Any
from src.application.common.failure import Failure
from src.application.dto.project.responses import ProjectDetailsDTO
from src.domain.interfaces.i_project_repository import IProjectRepository
from src.i18n.keys import Keys

@dataclass(frozen=True)
class CreateProjectCommand:
    name: str
    description: str | None = None

class CreateProjectCommandHandler:
    def __init__(self, project_repository: IProjectRepository) -> None:
        self._projects = project_repository

    async def handle(self, command: CreateProjectCommand) -> ProjectDetailsDTO | Failure:
        if self._projects.exists_by_name(command.name):
            return Failure.conflict(Keys.project.already_exists)
        project = Project.create(name=command.name, description=command.description)
        self._projects.save(project)
        return _to_details_dto(project)

def _to_details_dto(project: Project) -> ProjectDetailsDTO:
    return ProjectDetailsDTO(id=project.id, name=project.name, ...)
```

Then re-export from `application/commands/<entity>/__init__.py`:

```python
from .create_project_command import CreateProjectCommand, CreateProjectCommandHandler

__all__ = ["CreateProjectCommand", "CreateProjectCommandHandler"]
```

## Query

```python
# application/queries/project/list_projects_query.py
from __future__ import annotations
from dataclasses import dataclass
from src.application.dto.paged_response_dto import PagedResponseDTO
from src.application.dto.project.responses import ProjectListItemDTO

@dataclass(frozen=True)
class ListProjectsQuery:
    page_no: int = 1
    page_size: int = 20

class ListProjectsQueryHandler:
    def __init__(self, project_repository: IProjectRepository) -> None:
        self._projects = project_repository

    async def handle(self, query: ListProjectsQuery) -> PagedResponseDTO[ProjectListItemDTO]:
        projects, total = self._projects.list_paginated(query.page_no, query.page_size)
        return PagedResponseDTO(
            data=[ProjectListItemDTO(id=p.id, name=p.name, ...) for p in projects],
            total_count=total,
            page_no=query.page_no,
            page_size=query.page_size,
        )
```

A query with no failure path (like the one above) skips the `| Failure` union — only add it when
the query can genuinely fail (e.g. `GetProjectQuery` returns `ProjectDetailsDTO | Failure`).

## Application Interface — `ABC` (nominal typing)

Pair the interface with any small value type the method returns, in the same file:

```python
# application/interfaces/i_http_checker_service.py
from abc import ABC, abstractmethod
from dataclasses import dataclass

@dataclass(frozen=True)
class EndpointCheckOutcome:
    status: EndpointStatusEnum
    http_status: int | None
    duration_ms: int

class IHttpCheckerService(ABC):
    @abstractmethod
    async def check_endpoint(self, project: Project, endpoint: Endpoint) -> EndpointCheckOutcome: ...
```

---

# Infrastructure Layer

## Repository (sync Session)

```python
# infrastructure/repositories/project_repository.py
from sqlalchemy import select, func
from sqlalchemy.orm import Session

class SQLProjectRepository:
    def __init__(self, db: Session) -> None:
        self._db = db

    def save(self, project: Project) -> Project:
        self._db.add(project)
        self._db.commit()
        self._db.refresh(project)
        return project

    def get_by_id(self, project_id: UUID) -> Project | None:
        return self._db.execute(
            select(Project).where(Project.id == project_id, Project.active_filter())
        ).scalar_one_or_none()

    def list_paginated(self, page_no: int, page_size: int) -> tuple[list[Project], int]:
        offset = (page_no - 1) * page_size
        base = select(Project).where(Project.active_filter())
        total = self._db.execute(select(func.count()).select_from(base.subquery())).scalar_one()
        items = list(
            self._db.execute(
                base.order_by(Project.created_at.desc()).offset(offset).limit(page_size)
            ).scalars().all()
        )
        return items, total
```

Note: no explicit `(IProjectRepository)` base class — `Protocol` is structural, the class just
needs matching method signatures. Constructor param is `db`, not `session`. DB ops are **sync
only** — this app has no async DB driver. Commits happen inside the repository (`save()`), not in
the handler.

## Multi-aggregate unit of work — `IDataTransferRepository`

Per-aggregate repositories commit inside `save()`, so they can't take part in an operation that
must be **all-or-nothing across aggregates**. Data import is that operation: it stages new
projects/endpoints/cron jobs with `add()`, `flush()`es to get primary keys for cross-references,
mutates already-loaded aggregates in place (they're session-tracked), and calls `commit()` once
(returns `False` after rolling back on a uniqueness violation). Reuse this pattern — don't chain
several `save()` calls and hope. Anything outside the DB transaction (scheduler registration, the
settings store) happens **after** a successful commit. See `docs/data-export-format.md`.

## APScheduler Task Executor

Module-level function, not a class — APScheduler's `SQLAlchemyJobStore` pickles a reference to it
by import path, so it must be a plain top-level function taking simple (picklable) arguments.

```python
import asyncio
from src.infrastructure.database.core import SessionLocal
from src.shared.logger import logger

def execute_cron_job(cron_job_id: str) -> None:
    try:
        with SessionLocal() as db:
            ...
        asyncio.run(_run_checks(...))
    except Exception:
        logger.exception("Cron job execution failed: {id}", id=cron_job_id)
```

Each task opens its **own** `SessionLocal()` — never share a session across threads/requests.

---

# API Layer

## Request DTOs — the Pydantic validation boundary

They live in `application/dto/<entity>/requests.py` (not in the API layer), sharing one camelCase
config from `application/dto/camel_config.py`. The router builds a command from the validated
request; commands/queries themselves are plain dataclasses.

```python
# application/dto/project/requests.py
from src.application.dto.camel_config import CAMEL_CONFIG

class CreateProjectRequest(BaseModel):
    model_config = CAMEL_CONFIG
    name: str = Field(..., max_length=128)

    @field_validator("name")
    @classmethod
    def _check_name(cls, v: str) -> str: ...

    @model_validator(mode="after")
    def _check_cross_field(self) -> "CreateProjectRequest": ...
```

Don't re-export request DTOs from a package `__init__`; import them from `.requests` directly
(avoids import cycles with `application/common`).

## Router

```python
# api/routers/project.py
router = APIRouter(prefix="/projects", tags=["projects"])

@router.get("", response_model=PagedResponseDTO[ProjectListItemDTO])
async def list_projects(
    handler: Annotated[ListProjectsQueryHandler, Depends(get_list_projects_query)],
    page_no: int = Query(default=1, ge=1, alias="pageNo"),
    page_size: int = Query(default=20, ge=1, le=100, alias="pageSize"),
) -> PagedResponseDTO[ProjectListItemDTO]:
    return await handler.handle(ListProjectsQuery(page_no=page_no, page_size=page_size))

@router.post("", response_model=ProjectDetailsDTO, status_code=status.HTTP_201_CREATED)
async def create_project(
    body: CreateProjectRequest,
    handler: Annotated[CreateProjectCommandHandler, Depends(get_create_project_command)],
) -> ProjectDetailsDTO:
    result = await handler.handle(CreateProjectCommand(name=body.name, description=body.description))
    if isinstance(result, Failure):
        raise HTTPException(status_code=result.http_status, detail=result.code)
    return result
```

Every `Query(...)` param that isn't already camelCase-shaped needs an explicit `alias="camelCase"`
— FastAPI query params don't go through a model's `alias_generator`.

`detail=` on every `HTTPException` must be an **i18n key** (see below) — middleware translates it.
Never pass a plain English string.

Auth is **not** a per-endpoint dependency — it's applied per-router in `api/routers/routers.py`
(`_access_required` / `_unlocked_required`, both built on `require_access`, which checks the launch token on
desktop and the session on a server), which is also where new routers get registered. A router that
exists in only one deployment mode goes in the `if mode is AppMode.SERVER` / `else` branch of
`build_api_router`. See "Two Deployment Modes" in `CLAUDE.md`.

## DI in `dependencies.py`

```python
# region Repositories
def get_project_repository(db: DbSession) -> IProjectRepository:
    return SQLProjectRepository(db)
# endregion Repositories

# region <Entity> Command Handlers
def get_create_project_command(
    project_repo: Annotated[IProjectRepository, Depends(get_project_repository)],
) -> CreateProjectCommandHandler:
    return CreateProjectCommandHandler(project_repository=project_repo)
# endregion <Entity> Command Handlers

# region Query Handlers
def get_list_projects_query(
    project_repo: Annotated[IProjectRepository, Depends(get_project_repository)],
) -> ListProjectsQueryHandler:
    return ListProjectsQueryHandler(project_repository=project_repo)
# endregion Query Handlers
```

Services that must be process-wide singletons (the scheduler, the HTTP checker's OAuth2 token
cache) are wrapped in `@lru_cache(maxsize=1)`.

Standard region names in `dependencies.py`: `Repositories` · `Services` · `<Entity> Command
Handlers` (one block per entity) · `Query Handlers`.

---

# i18n Keys

```python
# i18n/keys.py — one class per feature, then registered on Keys
class ProjectKeys:
    not_found      = "projects.not_found"
    already_exists = "projects.already_exists"

class Keys:
    project = ProjectKeys()
    # ...
```

Used as `Keys.project.not_found`, `Keys.project.already_exists` — never the raw string, never the
`ProjectKeys` class directly. Add matching translations to both `i18n/locales/en.json` and
`ar.json`.

---

# Code Regions

Use `# region` / `# endregion` in files > ~60–100 lines. Standard names:

- **Aggregates**: `Columns` · `Factory` · `Behaviour` · (bottom-of-file) `Validation helpers`
- **`dependencies.py`**: `Repositories` · `Services` · `<Entity> Command Handlers` · `Query Handlers`
- **`requests.py`**: a `# region <Entity>` block only if one file ever covers several sub-entities

```python
# region Section Name
...
# endregion Section Name
```
