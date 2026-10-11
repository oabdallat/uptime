# Scripts Directory

This directory contains utility scripts for project maintenance.

## Available Scripts

### 🗄️ migrate.py

Database migration helper using Alembic.

```bash
# Apply all migrations
python _scripts/migrate.py upgrade head

# Create new migration
python _scripts/migrate.py revision --autogenerate -m "description"

# Rollback last migration
python _scripts/migrate.py downgrade -1

# Check status
python _scripts/migrate.py current
python _scripts/migrate.py history
```

See [docs/MIGRATIONS.md](../docs/MIGRATIONS.md) for detailed migration guide.

### 🧹 clean_pycache.py

Remove all Python cache files and `__pycache__` directories.

```bash
python _scripts/clean_pycache.py
```

This will recursively clean:

- `__pycache__/` directories
- `.pyc` files
- `.pyo` files

**When to use:**

- Before committing to git
- When switching Python versions
- To free up disk space
- When encountering import issues

## Running Scripts

All scripts should be run from the `backend` directory:

```bash
cd backend
python _scripts/script_name.py
```

Or with absolute path:

```bash
python c:\path\to\backend\_scripts\script_name.py
```
