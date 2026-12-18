from typing import List 
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from core.models import db_helper
from api.dtos import (
    WorkspaceMembersCreateDTO, 
    WorkspaceMembersUpdateDTO, 
    WorkspaceMembersResponseDTO
)

from typing import Annotated, Literal
from fastapi import Query, status

from api.crud import workspaces as workspaces_crud
from api.dependencies import CurrentUserId
from api.pagination import PaginationDependency
from api.path_params import IdPath

WorkspaceMemberStatus = Literal["ACTIVE", "INVITED", "DEACTIVATED", "ARCHIVED"]
WorkspaceRole = Literal["ADMIN", "OWNER", "MEMBER", "GUEST"]

router = APIRouter()


@router.get(
    "/{workspace_id}/members",
    response_model=List[WorkspaceMembersResponseDTO],
)
async def get_workspace_members(
    user_id: CurrentUserId,
    workspace_id: IdPath,
    pagination: PaginationDependency,
    session: AsyncSession = Depends(db_helper.session_getter),
    role: Annotated[WorkspaceRole | None, Query()] = None,
    member_status: Annotated[
        WorkspaceMemberStatus | None, Query(alias="status")
    ] = None,
):
    return await workspaces_crud.get_workspace_members(
        session=session,
        user_id=user_id,
        workspace_id=workspace_id,
        pagination=pagination,
        role=role,
        member_status=member_status,
    )


@router.get(
    "/{workspace_id}/members/{member_user_id}",
    response_model=WorkspaceMembersResponseDTO,
)
async def get_workspace_member(
    user_id: CurrentUserId,
    workspace_id: IdPath,
    member_user_id: IdPath,
    session: AsyncSession = Depends(db_helper.session_getter),
):
    return await workspaces_crud.get_workspace_member(
        session=session,
        user_id=user_id,
        workspace_id=workspace_id,
        member_user_id=member_user_id,
    )


@router.post(
    "/{workspace_id}/members",
    response_model=WorkspaceMembersResponseDTO,
    status_code=status.HTTP_201_CREATED,
)
async def add_workspace_member(
    user_id: CurrentUserId,
    workspace_id: IdPath,
    member: WorkspaceMembersCreateDTO,
    session: AsyncSession = Depends(db_helper.session_getter),
):
    return await workspaces_crud.add_workspace_member(
        session=session,
        user_id=user_id,
        workspace_id=workspace_id,
        member=member,
    )


@router.patch(
    "/{workspace_id}/members/{member_user_id}",
    response_model=WorkspaceMembersResponseDTO,
)
async def update_workspace_member(
    user_id: CurrentUserId,
    workspace_id: IdPath,
    member_user_id: IdPath,
    member: WorkspaceMembersUpdateDTO,
    session: AsyncSession = Depends(db_helper.session_getter),
):
    return await workspaces_crud.update_workspace_member(
        session=session,
        user_id=user_id,
        workspace_id=workspace_id,
        member_user_id=member_user_id,
        member=member,
    )


@router.delete(
    "/{workspace_id}/members/{member_user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_workspace_member(
    user_id: CurrentUserId,
    workspace_id: IdPath,
    member_user_id: IdPath,
    session: AsyncSession = Depends(db_helper.session_getter),
):
    await workspaces_crud.delete_workspace_member(
        session=session,
        user_id=user_id,
        workspace_id=workspace_id,
        member_user_id=member_user_id,
    )


__all__ = ["router"]
