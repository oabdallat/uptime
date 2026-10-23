"""auth methods

Revision ID: 77f778d4fdbf
Revises: 0fd239868640
Create Date: 2026-10-22 21:36:01.887885

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '77f778d4fdbf'
down_revision: Union[str, Sequence[str], None] = '0fd239868640'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _add_missing(table: str, columns: list[sa.Column]) -> None:
    # SQLite does not roll DDL back, so an earlier attempt that failed halfway may have added some.
    existing = {column['name'] for column in sa.inspect(op.get_bind()).get_columns(table)}
    for column in columns:
        if column.name not in existing:
            op.add_column(table, column)


def upgrade() -> None:
    """Upgrade schema."""
    auth_type = sa.Enum('NONE', 'BASIC', 'BEARER', 'API_KEY', 'OAUTH2', 'LOGIN_REQUEST', name='authtypeenum', native_enum=False)
    _add_missing('endpoints', [
        sa.Column('auth_mode', sa.Enum('INHERIT', 'NONE', 'CUSTOM', name='endpointauthmodeenum', native_enum=False), server_default='INHERIT', nullable=False),
        sa.Column('auth_type', auth_type, server_default='NONE', nullable=False),
        sa.Column('auth_config', sa.JSON(), nullable=True),
        sa.Column('cached_access_token_encrypted', sa.String(), nullable=True),
        sa.Column('cached_refresh_token_encrypted', sa.String(), nullable=True),
    ])
    _add_missing('project_environments', [
        sa.Column('auth_type', auth_type, server_default='NONE', nullable=False),
        sa.Column('auth_config', sa.JSON(), nullable=True),
    ])

    # "Requires auth" meant "use the environment's login"; the login itself becomes an auth method.
    op.execute(
        "UPDATE project_environments SET auth_type = 'LOGIN_REQUEST' WHERE id IN "
        "(SELECT environment_id FROM endpoints WHERE type = 'TOKEN' AND path <> '')"
    )
    endpoint_columns = {column['name'] for column in sa.inspect(op.get_bind()).get_columns('endpoints')}
    if 'requires_auth' in endpoint_columns:
        op.execute("UPDATE endpoints SET auth_mode = CASE WHEN requires_auth THEN 'INHERIT' ELSE 'NONE' END")
        # Not a batch operation: that would rebuild `endpoints`, which check results and cron jobs
        # reference, and foreign keys are enforced while migrations run.
        op.execute("ALTER TABLE endpoints DROP COLUMN requires_auth")


def downgrade() -> None:
    """Downgrade schema."""
    op.execute("ALTER TABLE endpoints ADD COLUMN requires_auth BOOLEAN NOT NULL DEFAULT 0")
    op.execute("UPDATE endpoints SET requires_auth = (auth_mode <> 'NONE')")
    for column in ('auth_config', 'auth_type'):
        op.execute(f"ALTER TABLE project_environments DROP COLUMN {column}")
    for column in (
        'cached_refresh_token_encrypted', 'cached_access_token_encrypted',
        'auth_config', 'auth_type', 'auth_mode',
    ):
        op.execute(f"ALTER TABLE endpoints DROP COLUMN {column}")
