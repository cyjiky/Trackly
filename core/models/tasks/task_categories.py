from typing import TYPE_CHECKING

from sqlalchemy import (
    BigInteger,
    ForeignKey,
    String,
    text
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
    from ..users import User
    from ..workspace.workspaces import Workspace
    from .tasks import Task

class TaskCategory(IntIdMixin, CreatedAtMixin, UpdatedAtMixin, DeletedAtMixin, Base):
    __tablename__ = 'task_categories'

    creator_id: Mapped[int] = mapped_column(
        BigInteger, 
        ForeignKey('users.id', ondelete='CASCADE'), 
        nullable=False
    )
    workspace_id: Mapped[int | None] = mapped_column(
        BigInteger, 
        ForeignKey('workspaces.id', ondelete='CASCADE'), 
        nullable=True
    )

    name: Mapped[str] = mapped_column(String(100), nullable=False)
    color: Mapped[str] = mapped_column(
        String(8),
        default='#f8f8f8',
        server_default=text("'#f8f8f8'"),
        nullable=False
    )

    user: Mapped['User'] = relationship(
        'User',
        foreign_keys=[creator_id]
    )
    workspace: Mapped['Workspace | None'] = relationship(
        'Workspace',
        back_populates='task_categories',
        foreign_keys=[workspace_id]
    )
    tasks: Mapped[list['Task']] = relationship(
        'Task',
        back_populates='category'
    )