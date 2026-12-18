from datetime import date
from typing import TYPE_CHECKING

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    TEXT,
    VARCHAR,
    ForeignKey,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..base import Base
from ..mixins import (
    CreatedAtMixin,
    DeletedAtMixin,
    IntIdMixin,
    UpdatedAtMixin,
)

if TYPE_CHECKING:
    from .categories import HabitsCategories
    from .completions import HabitCompletions
    from .habit_weekdays import HabitWeekday


class Habits(Base, IntIdMixin, CreatedAtMixin, DeletedAtMixin, UpdatedAtMixin):
    __table_args__ = (
        CheckConstraint(
            "status IN ('ACTIVE', 'PAUSED', 'ARCHIVED', 'DRAFT', 'DROPPED', 'FAILED')",
            name="habits_status_check",
        ),
    )

    name: Mapped[str] = mapped_column(VARCHAR(256), nullable=False)
    description: Mapped[str | None] = mapped_column(TEXT, nullable=True)

    creator_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    category_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("habits_categories.id", ondelete="SET NULL"),
        nullable=True,
    )

    timezone: Mapped[str] = mapped_column(
        VARCHAR(32),
        default="Etc/UTC",
        server_default=text("'Etc/UTC'"),
        nullable=False,
    )
    status: Mapped[str] = mapped_column(
        VARCHAR(16),
        default="ACTIVE",
        server_default=text("'ACTIVE'"),
        nullable=False,
    )
    start_day: Mapped[date | None] = mapped_column(Date, nullable=True)
    end_day: Mapped[date | None] = mapped_column(Date, nullable=True)

    creator: Mapped["User"] = relationship("User")
    category: Mapped["HabitsCategories | None"] = relationship(
        "HabitsCategories",
        back_populates="habits",
        foreign_keys=[category_id],
    )
    completions: Mapped[list["HabitCompletions"]] = relationship(
        "HabitCompletions",
        back_populates="habit",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    # Rows of habit_weekdays. Replacing this list deletes the old rows
    # and inserts the new ones (delete-orphan).
    weekdays: Mapped[list["HabitWeekday"]] = relationship(
        "HabitWeekdays",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="HabitWeekdays.weekday",
    )

    @property
    def frequency_days(self) -> list[int]:
        """Weekday numbers, e.g. [1, 3, 5], for the API response."""
        return [habit_weekday.weekday for habit_weekday in self.weekdays]
