"""resolve_3nf_issue_with_habitscompletions

Revision ID: 0cd18df14bda
Revises: adc96e52d6a3
Create Date: 2026-12-18 00:21:39.356787

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0cd18df14bda'
down_revision: Union[str, Sequence[str], None] = 'adc96e52d6a3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.drop_column('habit_completions', 'local_timestamp')

def downgrade() -> None:
    """Downgrade schema."""
    op.add_column('habit_completions', sa.Column('local_timestamp', sa.DATE(), autoincrement=False, nullable=True))
