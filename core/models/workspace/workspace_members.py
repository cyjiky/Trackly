from typing import TYPE_CHECKING, Literal
from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    ForeignKey,
    Integer,
    String,
    TEXT,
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
    from ..tasks import Task, TaskCategory 
    from ..users import User

WorkspaceStatus = Literal["ACTIVE", "INVITED", "DEACTIVATED", "ARCHIVED"]
WorkspaceRole = Literal["ADMIN", "OWNER", "MEMBER", "GUEST"]

class WorkspaceMembers(CreatedAtMixin, UpdatedAtMixin, DeletedAtMixin, Base):
    __table_args__ = (
        CheckConstraint(
            "status IN ('ACTIVE', 'INVITED', 'DEACTIVATED', 'ARCHIVED')",
            name="chk_workspace_members_role",
        ),
                CheckConstraint(
            "status IN ('ACTIVE', 'ARCHIVED', 'SUSPENDED')",
            name="chk_workspace_members_status",
        ),
    )
    user_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey('users.id', ondelete='CASCADE'),
        nullable=False, 
        primary_key=True
    )
    workspace_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey('workspaces.id', ondelete='CASCADE'),
        nullable=False, 
        primary_key=True
    )
    role: Mapped[WorkspaceRole] = mapped_column(
        String(30), 
        default="MEMBER",
        server_default=text("'MEMBER'"),
        nullable=False
    )
    status: Mapped[WorkspaceStatus] = mapped_column(
        String(30), 
        default="ACTIVE",
        server_default=text("'ACTIVE'"),
        nullable=False  
    )

    user: Mapped['User'] = relationship(
        'User',
        foreign_keys=[user_id]
    )
    tasks = relationship(
        'Task', 
        back_populates='workspace'
    )
    task_categories = relationship(
        'TaskCategory', 
        back_populates='workspace'
    )
