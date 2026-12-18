from sqlalchemy import (
    String,
    text
)
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base 
from .mixins import (
    IntIdMixin, 
    CreatedAtMixin, 
    UpdatedAtMixin
)

class User(IntIdMixin, CreatedAtMixin, UpdatedAtMixin, Base):
    name: Mapped[str | None] = mapped_column(String(40), nullable=True)
    nickname: Mapped[str] = mapped_column(String(256), unique=True, nullable=False)
    phone_number: Mapped[str | None] = mapped_column(String(20), unique=True, nullable=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    timezone: Mapped[str] = mapped_column(
        String(32), 
        default='Etc/UTC', 
        server_default=text("'Etc/UTC'"),
        nullable=False
    )
