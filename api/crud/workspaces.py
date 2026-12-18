from typing import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from api.dtos import (
    WorkspaceCreateDTO,
    WorkspaceMembersCreateDTO,
    WorkspaceMembersUpdateDTO,
    WorkspaceUpdateDTO,
)
from api.pagination import PaginationParams
from core.exceptions import ConflictError, ForbiddenError, NotFoundError
from core.models import Workspace, WorkspaceMembers
from utils import utc_now
from . import users as users_crud

# The owner is the member with role OWNER (there is no workspaces.owner_id).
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
    if membership.role not in roles:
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
    db_workspace = Workspace(**workspace.model_dump())
    session.add(db_workspace)
    await session.flush()  # gives db_workspace an id

    session.add(
        WorkspaceMembers(
            user_id=user_id,
            workspace_id=db_workspace.id,
            role="OWNER",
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
    """Only the OWNER can delete. Soft delete."""
    db_workspace = await require_role(session, workspace_id, user_id, ("OWNER",))
    db_workspace.deleted_at = utc_now()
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
    """OWNER and ADMIN can add members. Nobody can add a second OWNER."""
    await require_role(session, workspace_id, user_id, MANAGER_ROLES)

    if member.role == "OWNER":
        raise ForbiddenError(reason="A workspace has exactly one OWNER")
    await users_crud.get_user_or_404(session, member.user_id)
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
    """OWNER and ADMIN can change members; the OWNER row itself is protected."""
    await require_role(session, workspace_id, user_id, MANAGER_ROLES)
    db_member = await get_member_or_404(session, workspace_id, member_user_id)

    if db_member.role == "OWNER":
        raise ForbiddenError(reason="The OWNER's membership can't be changed")
    if member.role == "OWNER":
        raise ForbiddenError(reason="A workspace has exactly one OWNER")

    for field, value in member.model_dump(exclude_unset=True).items():
        setattr(db_member, field, value)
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
        raise ForbiddenError(reason="The OWNER can't be removed from the workspace")

    await session.delete(db_member)
    await session.flush()

__all__ = (
    'get_membership',
    'get_workspace_or_404',
    'require_role',
    'get_member_or_404',
    'get_workspaces',
    'create_workspace',
    'update_workspace',
    'delete_workspace',
    'get_workspace_members',
    'get_workspace_member',
    'add_workspace_member',
    'update_workspace_member',
    'delete_workspace_member',
)
