from sqlalchemy import SMALLINT, VARCHAR
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class Weekdays(Base):
    __tablename__ = "weekdays"

    weekday: Mapped[int] = mapped_column(SMALLINT, primary_key=True, autoincrement=False)
    name: Mapped[str] = mapped_column(VARCHAR(9), nullable=False)
