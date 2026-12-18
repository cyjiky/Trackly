from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, VARCHAR, ForeignKey, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..base import Base
from ..mixins import (
    CreatedAtMixin,
    DeletedAtMixin,
    IntIdMixin,
    UpdatedAtMixin,
)

if TYPE_CHECKING:
    from .habits import Habits


class HabitsCategories(
    Base,
    IntIdMixin,
    CreatedAtMixin,
    DeletedAtMixin,
    UpdatedAtMixin,
):
    __tablename__ = "habits_categories"

    user_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(VARCHAR(256), nullable=False)
    color: Mapped[str] = mapped_column(
        VARCHAR(8),
        default="#fff9e2",
        server_default=text("'#fff9e2'"),
        nullable=False,
    )

    user: Mapped["User"] = relationship("User")
    habits: Mapped[list["Habits"]] = relationship(
        "Habits",
        back_populates="category",
    )
