"""endpoint base url override

Revision ID: a3c1d7e45b92
Revises: 77f778d4fdbf
Create Date: 2026-11-02 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a3c1d7e45b92'
down_revision: Union[str, Sequence[str], None] = '77f778d4fdbf'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('endpoints', sa.Column('base_url_override', sa.String(length=2048), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('endpoints', 'base_url_override')
