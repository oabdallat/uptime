---
name: new-feature
description: End-to-end checklist for adding a new backend feature to Uptime — correct file paths, class names, and order of creation from domain to API.
---

## Use this skill when

- Scaffolding a new entity or feature end-to-end
- You need the exact creation order and file paths

For code shapes, see `/backend-expert`. For the matching frontend pieces (DTO, service,
component, route, i18n), see `/frontend-expert`.

---

# Creation Order

## 1. Domain — Aggregate

`domain/aggregates/<entity>/<entity>.py`

```python
class Foo(UUIDPK, BaseAggregate):
    @declared_attr.directive
    def __tablename__(cls) -> str: return "foos"

    # region Columns
    # mapped columns …
    # endregion Columns

    # region Factory
    @classmethod
    def create(cls, *, ...) -> Self: ...
    # endregion Factory

    # region Behaviour
    def some_transition(self) -> None: ...  # plain verb method, not a setter
    # endregion Behaviour

    def __repr__(self) -> str: ...
```

Use `Base` (not `BaseAggregate`) for a singleton with no real lifecycle (like `AppSettings`);
use bare `TimestampMixin` for a lean, hard-deleted row (like `CheckRun`).

Also create:

- `domain/aggregates/<entity>/__init__.py`
- `domain/aggregates/<entity>/<entity>_errors.py`
- `domain/aggregates/<entity>/<entity>_<name>_enum.py` for each enum the aggregate needs

## 2. Domain — Repository Interface

`domain/interfaces/i_<entity>_repository.py`

```python
class IFooRepository(Protocol):   # Protocol — NOT ABC
    def save(self, foo: Foo) -> Foo: ...
    def get_by_id(self, foo_id: UUID) -> Foo | None: ...
    def list_paginated(self, page_no: int, page_size: int) -> tuple[list[Foo], int]: ...
```

## 3. Infrastructure — Repository

`infrastructure/repositories/<entity>_repository.py` (no `sql_` prefix on the filename)

```python
class SQLFooRepository:   # no explicit Protocol base — structural typing
    def __init__(self, db: Session) -> None:
        self._db = db
    # sync methods only; save() commits + refreshes itself
```

## 4. Application — DTOs

`application/dto/<entity>/responses.py` holds every response DTO for that entity.

| Class            | Notes                    |
| ---------------- | ------------------------ |
| `FooDetailsDTO`  | full field set           |
| `FooListItemDTO` | list/summary fields only |

Both: `model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)`.

Paged lists return `PagedResponseDTO[FooListItemDTO]` (generic from
`application/dto/paged_response_dto.py`) — never a bespoke pagination shape.

## 5. Application — Commands

`application/commands/<entity>/<action>_<entity>_command.py`

| File                    | Command class      | Handler class             |
| ----------------------- | ------------------ | ------------------------- |
| `create_foo_command.py` | `CreateFooCommand` | `CreateFooCommandHandler` |
| `update_foo_command.py` | `UpdateFooCommand` | `UpdateFooCommandHandler` |
| `delete_foo_command.py` | `DeleteFooCommand` | `DeleteFooCommandHandler` |

Return type: `FooDetailsDTO | Failure`. Never raise for an expected failure — see `/backend-expert`
for the `Failure` pattern. Re-export everything from `application/commands/<entity>/__init__.py`
with an explicit `__all__`.

## 6. Application — Queries

`application/queries/<entity>/<action>_<entity>_query.py`

| File                 | Query class     | Handler class          |
| -------------------- | --------------- | ---------------------- |
| `get_foo_query.py`   | `GetFooQuery`   | `GetFooQueryHandler`   |
| `list_foos_query.py` | `ListFoosQuery` | `ListFoosQueryHandler` |

Return types: `FooDetailsDTO | Failure` / `PagedResponseDTO[FooListItemDTO]` (only add `| Failure`
if the query can actually fail). Re-export from `application/queries/<entity>/__init__.py`.

## 7. Application — Service Interface (only if a new service is needed)

`application/interfaces/i_<service>_service.py`

```python
class IFooService(ABC):   # ABC — NOT Protocol
    @abstractmethod
    async def do_something(self, ...) -> ...: ...
```

Define any small result value type (a `@dataclass(frozen=True)`) in the same file.

## 8. Infrastructure — Service (if Step 7 added one)

`infrastructure/services/<service>_service.py` — implement the ABC.

## 9. i18n Keys

`i18n/keys.py`:

```python
class FooKeys:
    not_found      = "foos.not_found"
    already_exists = "foos.already_exists"

class Keys:
    foo = FooKeys()   # register it — accessed everywhere as Keys.foo.not_found
    ...
```

`i18n/locales/en.json` and `ar.json` — add a `"foos": {...}` section with matching keys/messages.

## 10. Request DTOs

`application/dto/<entity>/requests.py` — Pydantic input validation (the boundary; commands never catch `ValueError`; import `CAMEL_CONFIG` from `application/dto/camel_config.py`):

```python
class CreateFooRequest(BaseModel):
    model_config = CAMEL_CONFIG   # from application/dto/camel_config.py
    name: str = Field(..., min_length=1, max_length=255)
```

The router maps the validated request onto the command.

## 11. API — Router

`api/routers/<entity>.py`

```python
router = APIRouter(prefix="/foos", tags=["foos"])

@router.post("", response_model=FooDetailsDTO, status_code=status.HTTP_201_CREATED)
async def create_foo(
    body: CreateFooRequest,
    handler: Annotated[CreateFooCommandHandler, Depends(get_create_foo_command)],
) -> FooDetailsDTO:
    result = await handler.handle(CreateFooCommand(name=body.name))
    if isinstance(result, Failure):
        raise HTTPException(status_code=result.http_status, detail=result.code)
    return result
```

Register the router in `api/routers/routers.py` (choose `_access_required` vs
`_unlocked_required` — almost every feature router needs the vault unlocked). If the feature behaves
differently on desktop and on a server, see "Two Deployment Modes" in `CLAUDE.md` (capabilities,
mode-specific routers).

## 12. API — DI Wiring

`api/dependencies.py` — add inside the correct `# region` block:

```python
# region Repositories
def get_foo_repository(db: DbSession) -> IFooRepository:
    return SQLFooRepository(db)

# region Foo Command Handlers
def get_create_foo_command(
    foo_repo: Annotated[IFooRepository, Depends(get_foo_repository)],
) -> CreateFooCommandHandler:
    return CreateFooCommandHandler(foo_repository=foo_repo)

# region Query Handlers
def get_list_foos_query(
    foo_repo: Annotated[IFooRepository, Depends(get_foo_repository)],
) -> ListFoosQueryHandler:
    return ListFoosQueryHandler(foo_repository=foo_repo)
```

## 13. Migration

```bash
uv run python .scripts/migrate.py revision --autogenerate -m "add_foos_table"
# review the generated file, then:
uv run python .scripts/migrate.py upgrade
```

## 14. Tests

`backend/tests/test_<entity>_aggregate.py` (domain) and/or `test_<feature>_api.py` (integration).
See `/write-tests`.

---

# Checklist

- [ ] Domain aggregate + `__init__.py` + errors file + enums
- [ ] Domain `IFooRepository` Protocol
- [ ] `SQLFooRepository` (sync)
- [ ] DTOs: `FooDetailsDTO`, `FooListItemDTO` in `dto/foo/responses.py`
- [ ] Commands with handlers, re-exported via `__init__.py`
- [ ] Queries with handlers, re-exported via `__init__.py`
- [ ] Service interface + implementation _(only if a new service is needed)_
- [ ] i18n keys in `keys.py` (registered on `Keys`) + `en.json` + `ar.json`
- [ ] Request DTOs in `dto/foo/requests.py`
- [ ] Router registered in `api/routers/routers.py` with the right auth dependency
- [ ] DI wiring in `dependencies.py`
- [ ] Alembic migration generated and applied
- [ ] Tests written
- [ ] `uv run ty check backend/src backend/tests` and `uv run pytest` both pass
