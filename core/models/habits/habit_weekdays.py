from sqlalchemy import SMALLINT, BigInteger, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from ..base import Base


class HabitWeekday(Base):
    __tablename__ = "habit_weekdays"

    habit_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("habits.id", ondelete="CASCADE"),
        primary_key=True,
    )
    weekday: Mapped[int] = mapped_column(
        SMALLINT,
        ForeignKey("weekdays.weekday", ondelete="CASCADE"),
        primary_key=True,
    )
