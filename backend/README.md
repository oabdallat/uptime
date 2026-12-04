# Uptime — Backend

FastAPI + SQLAlchemy (async) + SQLite backend for the Uptime desktop app. See the repo-root `README.md` for the product overview and `CLAUDE.md` for architecture/coding standards.

## Setup

```bash
uv sync
```

## Run (dev, against `ng serve`)

```bash
cd backend
uv run python main.py
```

Serves the API at `http://127.0.0.1:47291` (see `configurations.json`). Swagger UI at `/api/docs`.

## Database & data location

On Windows everything the app writes at runtime lives under `Documents/Uptime`, on
Linux under `~/.local/share/Uptime` (not in this
repo), in two named subfolders: `Data/` (SQLite DB, scheduler jobstore, vault key
material) and `Logs/`. On Windows it is resolved via `platformdirs.user_documents_dir()`, so it follows
Documents wherever it's actually configured (including OneDrive redirection). Override
the root with `UPTIME_DATA_DIR`.

## Migrations

```bash
uv run python ../.scripts/migrate.py revision --autogenerate -m "description"
uv run python ../.scripts/migrate.py upgrade head
```

## Tests

```bash
uv run pytest
uv run ty check .
```

The `.` matters — `main.py`/`desktop_main.py` live directly under `backend/`, outside `src/`/`tests/`, so `ty check src/ tests/` would silently skip them.
