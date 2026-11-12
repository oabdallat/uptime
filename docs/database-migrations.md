# Database migrations

The schema is versioned with Alembic (`backend/alembic/versions`). The app applies migrations
itself, so users never run anything by hand:

- **At startup** (`migrate_database()` in `infrastructure/database/migrations.py`). A new install
  is built from the migrations; an existing install is brought to the newest revision.
- **On restore.** A backup made by an older version is loaded in memory, migrated there, and only
  then replaces the live data (see `backup-format.md`). If the migration fails, nothing is changed.

## Changing the schema

1. Change the model.
2. Generate a revision: `uv run python .scripts/migrate.py revision --autogenerate -m "what changed"`.
   Review it. The generated file is not always right; in particular check that
   `import src.domain.common.utc_datetime` survives and that new `NOT NULL` columns have a
   `server_default` so existing rows can be filled.
3. Run the tests. `test_the_migrations_produce_exactly_what_the_models_declare` fails if the
   models and the migrations disagree, so a forgotten migration cannot ship.

SQLite specifics:

- Use `op.batch_alter_table(...)` for anything beyond adding a column (drop, rename, change type).
- Foreign key enforcement is on while migrations run, so order batch operations accordingly.
- A migration that moves data must work on a database from any earlier revision, because restored
  backups arrive from any of them.

## Databases that predate migrations

A database with tables but no `alembic_version` (created before migrations existed) is accepted
as the baseline revision, but only if its tables match the baseline layout. The comparison is a
hash of table, column, type, nullability and primary key; column order and indexes are ignored, so
a database patched with `ALTER TABLE ... ADD COLUMN` still counts. Anything else is refused
rather than guessed at, and the app logs why at startup.

## Databases from the old standalone web build

The hosted service used to be its own project whose chain forked after `77f778d4fdbf`: it dropped
`app_vault.windows_lock` (`c3a1d7e5b902`) and added the endpoint base URL override on top
(`b8e2f41a6d07`). This chain keeps the `windows_lock` column (the desktop app uses it), so such a
database is adopted instead of rejected: `Migrator` recognises those two revisions, restores the
column if it is missing, points the database at the equivalent revision in this chain, and carries
on to the head. `tests/test_retired_web_database_unit.py` covers it. Do not reuse those two
revision ids.

## Packaging

The packaged build ships `alembic/env.py` and `alembic/versions/` (see `.scripts/desktop.spec`
and `ALEMBIC_DIR` in `application/common/constants/path.py`).
