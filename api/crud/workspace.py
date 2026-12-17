from typing import Sequence

from fastapi import HTTPException, status
from sqlalchemy import exists, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from api.dtos.workspace_dtos import (
    WorkspaceCreateDTO,
    WorkspaceStatus,
    WorkspaceUpdateDTO,
)
from api.dtos.workspace_members_dtos import (
    WorkspaceMembersCreateDTO,
    WorkspaceMembersUpdateDTO,
    Workspacerole,
    WorkspaceStatus as WorkspaceMemberStatus,
)
from api.pagination import PaginationParams
from core.models import User, Workspace, WorkspaceMember
from utils import utc_now

ADMIN_ROLES = ("OWNER", "ADMIN")


# ---------- Helpers ----------

async def get_workspace(
    session: AsyncSession, workspace_id: int
) -> Workspace | None:
    return await session.scalar(
        select(Workspace).where(
            Workspace.id == workspace_id,
            Workspace.deleted_at.is_(None),
        )
    )


async def get_workspace_member_raw(
    session: AsyncSession, workspace_id: int, member_user_id: int
) -> WorkspaceMember | None:
    return await session.scalar(
        select(WorkspaceMember).where(
            WorkspaceMember.workspace_id == workspace_id,
            WorkspaceMember.user_id == member_user_id,
        )
    )


async def get_workspace_or_404(
    session: AsyncSession, workspace_id: int, user_id: int
) -> Workspace:
    """Return workspace if it exists and the user is its owner or a member."""
    is_member = exists(
        select(1).where(
            WorkspaceMember.workspace_id == Workspace.id,
            WorkspaceMember.user_id == user_id,
        )
    )
    workspace = await session.scalar(
        select(Workspace).where(
            Workspace.id == workspace_id,
            Workspace.deleted_at.is_(None),
            or_(Workspace.owner_id == user_id, is_member),
        )
    )
    if workspace is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Workspace not found")
    return workspace


async def get_managed_workspace_or_404(
    session: AsyncSession, workspace_id: int, user_id: int
) -> Workspace:
    """Return workspace and verify that the user has OWNER or ADMIN rights."""
    workspace = await get_workspace_or_404(session, workspace_id, user_id)
    if workspace.owner_id == user_id:
        return workspace

    member = await get_workspace_member_raw(session, workspace_id, user_id)
    if (
        member is None
        or member.status != "ACTIVE"
        or member.role not in ADMIN_ROLES
    ):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Insufficient permissions to manage this workspace",
        )
    return workspace


async def get_workspace_member_or_404(
    session: AsyncSession, workspace_id: int, member_user_id: int
) -> WorkspaceMember:
    member = await get_workspace_member_raw(
        session, workspace_id, member_user_id
    )
    if member is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, "Workspace member not found"
        )
    return member


# ---------- Workspaces ----------

async def get_workspaces(
    session: AsyncSession,
    user_id: int,
    pagination: PaginationParams,
    workspace_status: WorkspaceStatus | None = None,
) -> Sequence[Workspace]:
    is_member = exists(
        select(1).where(
            WorkspaceMember.workspace_id == Workspace.id,
            WorkspaceMember.user_id == user_id,
        )
    )
    stmt = select(Workspace).where(
        Workspace.deleted_at.is_(None),
        or_(Workspace.owner_id == user_id, is_member),
    )
    if workspace_status is not None:
        stmt = stmt.where(Workspace.status == workspace_status)

    result = await session.scalars(
        stmt.order_by(Workspace.id)
        .offset(pagination.offset)
        .limit(pagination.limit)
    )
    return result.all()


async def create_workspace(
    session: AsyncSession,
    user_id: int,
    workspace: WorkspaceCreateDTO,
) -> Workspace:
    db_workspace = Workspace(
        **workspace.model_dump(exclude={"owner_id"}),
        owner_id=user_id,
    )
    session.add(db_workspace)
    await session.flush()

    owner_member = WorkspaceMember(
        workspace_id=db_workspace.id,
        user_id=user_id,
        role="OWNER",
        status="ACTIVE",
    )
    session.add(owner_member)
    await session.commit()
    await session.refresh(db_workspace)
    return db_workspace


async def update_workspace(
    session: AsyncSession,
    user_id: int,
    workspace_id: int,
    workspace: WorkspaceUpdateDTO,
) -> Workspace:
    db_workspace = await get_managed_workspace_or_404(
        session, workspace_id, user_id
    )
    for field, value in workspace.model_dump(exclude_unset=True).items():
        setattr(db_workspace, field, value)
    db_workspace.updated_at = utc_now()
    await session.commit()
    await session.refresh(db_workspace)
    return db_workspace


async def delete_workspace(
    session: AsyncSession,
    user_id: int,
    workspace_id: int,
) -> None:
    """Soft delete the workspace (owner only)."""
    db_workspace = await get_workspace_or_404(session, workspace_id, user_id)
    if db_workspace.owner_id != user_id:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Only the workspace owner can delete the workspace",
        )
    now = utc_now()
    db_workspace.deleted_at = now
    db_workspace.updated_at = now
    await session.commit()


# ---------- Workspace Members ----------

async def get_workspace_members(
    session: AsyncSession,
    user_id: int,
    workspace_id: int,
    pagination: PaginationParams,
    role: Workspacerole | None = None,
    member_status: WorkspaceMemberStatus | None = None,
) -> Sequence[WorkspaceMember]:
    await get_workspace_or_404(session, workspace_id, user_id)

    stmt = select(WorkspaceMember).where(
        WorkspaceMember.workspace_id == workspace_id
    )
    if role is not None:
        stmt = stmt.where(WorkspaceMember.role == role)
    if member_status is not None:
        stmt = stmt.where(WorkspaceMember.status == member_status)

    result = await session.scalars(
        stmt.order_by(WorkspaceMember.user_id)
        .offset(pagination.offset)
        .limit(pagination.limit)
    )
    return result.all()


async def get_workspace_member(
    session: AsyncSession,
    user_id: int,
    workspace_id: int,
    member_user_id: int,
) -> WorkspaceMember:
    await get_workspace_or_404(session, workspace_id, user_id)
    return await get_workspace_member_or_404(
        session, workspace_id, member_user_id
    )


async def add_workspace_member(
    session: AsyncSession,
    user_id: int,
    workspace_id: int,
    member: WorkspaceMembersCreateDTO,
) -> WorkspaceMember:
    db_workspace = await get_managed_workspace_or_404(
        session, workspace_id, user_id
    )

    if member.user_id is None:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "user_id is required"
        )
    if member.role == "OWNER" and db_workspace.owner_id != user_id:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Only the workspace owner can assign the OWNER role",
        )

    target_user = await session.get(User, member.user_id)
    if target_user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")

    existing = await get_workspace_member_raw(
        session, workspace_id, member.user_id
    )
    if existing is not None:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "User is already a member of this workspace",
        )

    db_member = WorkspaceMember(
        **member.model_dump(exclude={"workspace_id"}),
        workspace_id=workspace_id,
    )
    session.add(db_member)
    await session.commit()
    await session.refresh(db_member)
    return db_member


async def update_workspace_member(
    session: AsyncSession,
    user_id: int,
    workspace_id: int,
    member_user_id: int,
    member: WorkspaceMembersUpdateDTO,
) -> WorkspaceMember:
    db_workspace = await get_managed_workspace_or_404(
        session, workspace_id, user_id
    )
    db_member = await get_workspace_member_or_404(
        session, workspace_id, member_user_id
    )

    data = member.model_dump(exclude_unset=True)
    if db_workspace.owner_id == member_user_id:
        if data.get("role") not in (None, "OWNER") or data.get("status") not in (
            None,
            "ACTIVE",
        ):
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST,
                "Cannot change role or deactivate the workspace owner",
            )
    if data.get("role") == "OWNER" and db_workspace.owner_id != user_id:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Only the workspace owner can assign the OWNER role",
        )

    for field, value in data.items():
        setattr(db_member, field, value)
    await session.commit()
    await session.refresh(db_member)
    return db_member


async def delete_workspace_member(
    session: AsyncSession,
    user_id: int,
    workspace_id: int,
    member_user_id: int,
) -> None:
    """Hard delete a workspace member (admin/owner action or self-leave)."""
    if member_user_id == user_id:
        db_workspace = await get_workspace_or_404(
            session, workspace_id, user_id
        )
    else:
        db_workspace = await get_managed_workspace_or_404(
            session, workspace_id, user_id
        )

    if db_workspace.owner_id == member_user_id:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "Workspace owner cannot be removed",
        )

    db_member = await get_workspace_member_or_404(
        session, workspace_id, member_user_id
    )
    await session.delete(db_member)
    await session.commit()


__all__ = (
    "get_workspace",
    "get_workspace_member_raw",
    "get_workspace_or_404",
    "get_managed_workspace_or_404",
    "get_workspace_member_or_404",
    "get_workspaces",
    "create_workspace",
    "update_workspace",
    "delete_workspace",
    "get_workspace_members",
    "get_workspace_member",
    "add_workspace_member",
    "update_workspace_member",
    "delete_workspace_member",
)