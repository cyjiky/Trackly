from typing import Sequence

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from api.dtos import (
    WorkspaceCreateDTO,
    WorkspaceMembersCreateDTO,
    WorkspaceMembersUpdateDTO,
    WorkspaceUpdateDTO,
)
from api.pagination import PaginationParams
from core.exceptions import ConflictError, ForbiddenError, NotFoundError
from core.models import Task, TaskCategory, User, Workspace, WorkspaceMembers
from utils import utc_now

MANAGER_ROLES = ("OWNER", "ADMIN")


# ---------- Helpers ----------

async def get_membership(
    session: AsyncSession, workspace_id: int, user_id: int
) -> WorkspaceMembers | None:
    return await session.scalar(
        select(WorkspaceMembers).where(
            WorkspaceMembers.workspace_id == workspace_id,
            WorkspaceMembers.user_id == user_id,
        )
    )


async def get_workspace_or_404(
    session: AsyncSession, workspace_id: int, user_id: int
) -> Workspace:
    """Return the workspace if the user is a member of it.

    Non-members get 404, not 403, so they can't tell the workspace exists.
    """
    workspace = await session.scalar(
        select(Workspace)
        .join(WorkspaceMembers, WorkspaceMembers.workspace_id == Workspace.id)
        .where(
            Workspace.id == workspace_id,
            Workspace.deleted_at.is_(None),
            WorkspaceMembers.user_id == user_id,
        )
    )
    if workspace is None:
        raise NotFoundError(resource_id=workspace_id, resource="Workspace")
    return workspace


async def require_role(
    session: AsyncSession,
    workspace_id: int,
    user_id: int,
    roles: tuple[str, ...],
) -> Workspace:
    """404 if the user isn't a member, 403 if their role isn't in `roles`."""
    workspace = await get_workspace_or_404(session, workspace_id, user_id)
    membership = await get_membership(session, workspace_id, user_id)
    if membership is None or membership.role not in roles:
        raise ForbiddenError(reason=f"Requires one of roles: {', '.join(roles)}")
    return workspace


async def get_member_or_404(
    session: AsyncSession, workspace_id: int, member_user_id: int
) -> WorkspaceMembers:
    member = await get_membership(session, workspace_id, member_user_id)
    if member is None:
        raise NotFoundError(resource_id=member_user_id, resource="WorkspaceMember")
    return member


# ---------- Workspaces ----------

async def get_workspaces(
    session: AsyncSession,
    user_id: int,
    pagination: PaginationParams,
    workspace_status: str | None = None,
) -> Sequence[Workspace]:
    """Workspaces the user is a member of, whatever their role."""
    stmt = (
        select(Workspace)
        .join(WorkspaceMembers, WorkspaceMembers.workspace_id == Workspace.id)
        .where(
            WorkspaceMembers.user_id == user_id,
            Workspace.deleted_at.is_(None),
        )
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
    session: AsyncSession, user_id: int, workspace: WorkspaceCreateDTO
) -> Workspace:
    """Create the workspace and make the current user its OWNER."""
    # Lock the user row so concurrent requests can't bypass the limit below.
    await session.scalar(
        select(User.id).where(User.id == user_id).with_for_update()
    )

    owned_active = await session.scalars(
        select(Workspace)
        .join(WorkspaceMembers, WorkspaceMembers.workspace_id == Workspace.id)
        .where(
            WorkspaceMembers.user_id == user_id,
            WorkspaceMembers.role == "OWNER",
            Workspace.deleted_at.is_(None),
            Workspace.status == "ACTIVE",
        )
    )
    if len(owned_active.all()) >= 5:
        raise ConflictError(reason="A user can own at most 5 active workspaces")

    db_workspace = Workspace(**workspace.model_dump())
    session.add(db_workspace)
    await session.flush()

    session.add(
        WorkspaceMembers(
            user_id=user_id,
            workspace_id=db_workspace.id,
            role="OWNER",
            status="ACTIVE",
        )
    )
    await session.flush()
    return db_workspace


async def update_workspace(
    session: AsyncSession,
    user_id: int,
    workspace_id: int,
    workspace: WorkspaceUpdateDTO,
) -> Workspace:
    """OWNER and ADMIN can edit the workspace."""
    db_workspace = await require_role(session, workspace_id, user_id, MANAGER_ROLES)

    for field, value in workspace.model_dump(exclude_unset=True).items():
        setattr(db_workspace, field, value)
    db_workspace.updated_at = utc_now()
    await session.flush()
    return db_workspace


async def delete_workspace(
    session: AsyncSession, user_id: int, workspace_id: int
) -> None:
    """Only the OWNER can delete. Soft delete workspace contents too."""
    db_workspace = await require_role(session, workspace_id, user_id, ("OWNER",))
    now = utc_now()
    db_workspace.deleted_at = now
    db_workspace.updated_at = now

    await session.execute(
        update(Task)
        .where(Task.workspace_id == workspace_id, Task.deleted_at.is_(None))
        .values(deleted_at=now)
    )
    await session.execute(
        update(TaskCategory)
        .where(
            TaskCategory.workspace_id == workspace_id,
            TaskCategory.deleted_at.is_(None),
        )
        .values(deleted_at=now)
    )
    await session.flush()


# ---------- Members ----------

async def get_workspace_members(
    session: AsyncSession,
    user_id: int,
    workspace_id: int,
    pagination: PaginationParams,
    role: str | None = None,
    member_status: str | None = None,
) -> Sequence[WorkspaceMembers]:
    """Any member can see the member list."""
    await get_workspace_or_404(session, workspace_id, user_id)

    stmt = select(WorkspaceMembers).where(
        WorkspaceMembers.workspace_id == workspace_id
    )
    if role is not None:
        stmt = stmt.where(WorkspaceMembers.role == role)
    if member_status is not None:
        stmt = stmt.where(WorkspaceMembers.status == member_status)

    result = await session.scalars(
        stmt.order_by(WorkspaceMembers.user_id)
        .offset(pagination.offset)
        .limit(pagination.limit)
    )
    return result.all()


async def get_workspace_member(
    session: AsyncSession,
    user_id: int,
    workspace_id: int,
    member_user_id: int,
) -> WorkspaceMembers:
    """Any member can see another member."""
    await get_workspace_or_404(session, workspace_id, user_id)
    return await get_member_or_404(session, workspace_id, member_user_id)


async def add_workspace_member(
    session: AsyncSession,
    user_id: int,
    workspace_id: int,
    member: WorkspaceMembersCreateDTO,
) -> WorkspaceMembers:
    """OWNER and ADMIN can add members."""
    await require_role(session, workspace_id, user_id, MANAGER_ROLES)

    if member.role == "OWNER":
        raise ForbiddenError(reason="A workspace has exactly one OWNER")
    if await session.get(User, member.user_id) is None:
        raise NotFoundError(resource_id=member.user_id, resource="User")
    if await get_membership(session, workspace_id, member.user_id) is not None:
        raise ConflictError(reason="User is already a member of this workspace")

    db_member = WorkspaceMembers(
        user_id=member.user_id,
        workspace_id=workspace_id,
        role=member.role,
        status=member.status,
    )
    session.add(db_member)
    await session.flush()
    return db_member


async def update_workspace_member(
    session: AsyncSession,
    user_id: int,
    workspace_id: int,
    member_user_id: int,
    member: WorkspaceMembersUpdateDTO,
) -> WorkspaceMembers:
    """Managers can update members; invitees can accept their invitation."""
    await get_workspace_or_404(session, workspace_id, user_id)
    actor = await get_membership(session, workspace_id, user_id)
    db_member = await get_member_or_404(session, workspace_id, member_user_id)
    data = member.model_dump(exclude_unset=True)
    if not data:
        return db_member

    is_manager = actor is not None and actor.role in MANAGER_ROLES
    if not is_manager:
        if user_id != member_user_id:
            raise ForbiddenError(reason="Insufficient permissions to manage members")
        if "role" in data and data["role"] != db_member.role:
            raise ForbiddenError(reason="Insufficient permissions to change role")

    requested_role = data.get("role")
    if db_member.role == "OWNER" and requested_role not in (None, "OWNER"):
        raise ForbiddenError(reason="The OWNER's membership can't be changed")

    if requested_role == "OWNER" and db_member.role != "OWNER":
        owner = await session.scalar(
            select(WorkspaceMembers).where(
                WorkspaceMembers.workspace_id == workspace_id,
                WorkspaceMembers.role == "OWNER",
            )
        )
        if owner is None or owner.user_id != user_id:
            raise ForbiddenError(reason="Only the OWNER can transfer ownership")
        owner.role = "ADMIN"
        await session.flush()  # demote first: only one OWNER per workspace
        db_member.role = "OWNER"
    elif requested_role is not None:
        db_member.role = requested_role

    if "status" in data:
        db_member.status = data["status"]
    await session.flush()
    return db_member


async def delete_workspace_member(
    session: AsyncSession,
    user_id: int,
    workspace_id: int,
    member_user_id: int,
) -> None:
    """OWNER and ADMIN can remove members; any member can leave.

    The OWNER can't be removed: delete the workspace instead.
    """
    if member_user_id == user_id:
        await get_workspace_or_404(session, workspace_id, user_id)
    else:
        await require_role(session, workspace_id, user_id, MANAGER_ROLES)

    db_member = await get_member_or_404(session, workspace_id, member_user_id)
    if db_member.role == "OWNER":
        raise ConflictError(reason="The OWNER can't be removed from the workspace")

    await session.delete(db_member)
    await session.execute(
        update(Task)
        .where(
            Task.workspace_id == workspace_id,
            Task.assignee_id == member_user_id,
        )
        .values(assignee_id=None)
    )
    await session.flush()


__all__ = (
    "get_membership",
    "get_workspace_or_404",
    "require_role",
    "get_member_or_404",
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
