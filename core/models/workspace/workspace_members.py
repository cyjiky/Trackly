from datetime import datetime
from typing import TYPE_CHECKING, Literal
from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    ForeignKey,
    String,
    text,
    func
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..base import Base 
from utils import utc_now

if TYPE_CHECKING: 
    from ..users import User

WorkspaceStatus = Literal["ACTIVE", "INVITED", "DEACTIVATED", "ARCHIVED"]
WorkspaceRole = Literal["ADMIN", "OWNER", "MEMBER", "GUEST"]

class WorkspaceMembers(Base):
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
    joined_at: Mapped[datetime] = mapped_column(
        default=utc_now,
        server_default=func.now(),
        nullable=False,
        onupdate=utc_now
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
