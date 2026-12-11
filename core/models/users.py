from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base
from .mixins.int_id import IntIdMixin
from .mixins.created_at import CreatedAtMixin

class User(IntIdMixin, CreatedAtMixin, Base):
    name: Mapped[str] = mapped_column(String(40), nullable=True)
    nickname: Mapped[str] = mapped_column(unique=True, nullable=False)
    phone_number: Mapped[str] = mapped_column(String(20), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    timezone: Mapped[str] = mapped_column(String(40)) # TODO
