"""resolve_1nf_issue_with_habits

Revision ID: adc96e52d6a3
Revises: ad6a8d7bc125
Create Date: 2026-12-18 00:18:07.652595

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = 'adc96e52d6a3'
down_revision: Union[str, Sequence[str], None] = 'ad6a8d7bc125'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table('weekdays',
        sa.Column('weekday', sa.SMALLINT(), autoincrement=False, nullable=False),
        sa.Column('name', sa.VARCHAR(length=9), nullable=False),
        sa.PrimaryKeyConstraint('weekday', name=op.f('pk_weekdays'))
    )
    op.create_table('habit_weekdays',
        sa.Column('habit_id', sa.BigInteger(), nullable=False),
        sa.Column('weekday', sa.SMALLINT(), nullable=False),
        sa.ForeignKeyConstraint(['habit_id'], ['habits.id'], name=op.f('fk_habit_weekdays_habit_id_habits'), ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['weekday'], ['weekdays.weekday'], name=op.f('fk_habit_weekdays_weekday_weekdays'), ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('habit_id', 'weekday', name=op.f('pk_habit_weekdays'))
    )

    connection = op.get_bind()

    weekday_names = [
        "Monday", "Tuesday", "Wednesday", "Thursday",
        "Friday", "Saturday", "Sunday",
    ]
    for number, name in enumerate(weekday_names, start=1):
        connection.execute(
            sa.text("INSERT INTO weekdays (weekday, name) VALUES (:weekday, :name)"),
            {"weekday": number, "name": name},
        )

    habits = connection.execute(
        sa.text("SELECT id, frequency_days FROM habits")
    ).all()

    for habit_id, frequency_days in habits:
        for weekday in frequency_days:
            connection.execute(
                sa.text(
                    "INSERT INTO habit_weekdays (habit_id, weekday) "
                    "VALUES (:habit_id, :weekday)"
                ),
                {"habit_id": habit_id, "weekday": weekday},
            )

    op.drop_column('habits', 'frequency_days')


def downgrade() -> None:
    """Downgrade schema."""
    op.add_column('habits', sa.Column('frequency_days', postgresql.ARRAY(sa.SMALLINT()), server_default=sa.text("'{1,2,3,4,5,6,7}'::smallint[]"), autoincrement=False, nullable=False))

    op.execute(
        """
        UPDATE habits AS h
        SET frequency_days = hw.days
        FROM (
            SELECT habit_id, array_agg(weekday ORDER BY weekday) AS days
            FROM habit_weekdays
            GROUP BY habit_id
        ) AS hw
        WHERE hw.habit_id = h.id;
        """
    )

    op.create_check_constraint(
        op.f('ck_habits_habits_frequency_days_check'),
        'habits',
        'array_ndims(frequency_days) = 1 AND cardinality(frequency_days) BETWEEN 1 AND 7',
    )

    op.drop_table('habit_weekdays')
    op.drop_table('weekdays')
