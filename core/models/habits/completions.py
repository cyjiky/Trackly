from datetime import date, datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    SMALLINT,
    TEXT,
    VARCHAR,
    ForeignKey,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, query_expression, relationship

from utils import utc_now

from ..base import Base
from ..mixins import IntIdMixin

if TYPE_CHECKING:
    from .habits import Habits


class HabitCompletions(Base, IntIdMixin):
    __tablename__ = "habit_completions"
    __table_args__ = (
        CheckConstraint(
            "status IN ('COMPLETED', 'SKIPPED', 'MISSED', 'PARTIALLY_COMPLETED')",
            name="habit_completions_status_check",
        ),
    )

    habit_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("habits.id", ondelete="CASCADE"),
        nullable=False,
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        default=utc_now,
        server_default=func.now(),
        nullable=True,
    )
    actual_value: Mapped[int | None] = mapped_column(
        SMALLINT,
        nullable=True,
    )
    note: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    status: Mapped[str] = mapped_column(
        VARCHAR(256),
        default="COMPLETED",
        server_default=text("'COMPLETED'"),
        nullable=False,
    )

    habit: Mapped["Habits"] = relationship(
        "Habits",
        back_populates="completions",
    )

    # Not stored (3NF): the day of completed_at in the habit's timezone.
    # Computed by Postgres when a query asks for it with
    # with_expression(HabitCompletions.local_timestamp, ...); None otherwise.
    local_timestamp: Mapped[date | None] = query_expression()
