"""app users

Revision ID: c5d2e8f19a34
Revises: a3c1d7e45b92
Create Date: 2026-11-12 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

import src.domain.common.utc_datetime

revision: str = 'c5d2e8f19a34'
down_revision: Union[str, Sequence[str], None] = 'a3c1d7e45b92'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('app_users',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('username', sa.String(length=254), nullable=False),
    sa.Column('password_hash', sa.String(), nullable=False),
    sa.Column('created_at', src.domain.common.utc_datetime.UTCDateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.Column('updated_at', src.domain.common.utc_datetime.UTCDateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_app_users_created_at'), 'app_users', ['created_at'], unique=False)
    op.create_index(op.f('ix_app_users_username'), 'app_users', ['username'], unique=True)


def downgrade() -> None:
    op.drop_index(op.f('ix_app_users_username'), table_name='app_users')
    op.drop_index(op.f('ix_app_users_created_at'), table_name='app_users')
    op.drop_table('app_users')
