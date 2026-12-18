from typing import Annotated, Literal

from fastapi import APIRouter, Query, status

from api.crud import workspaces as workspaces_crud
from api.dependencies import CurrentUserId, SessionDependency
from api.dtos import (
    WorkspaceCreateDTO,
    WorkspaceResponseDTO,
    WorkspaceUpdateDTO,
)
from api.pagination import PaginationDependency
from api.path_params import IdPath

WorkspaceStatus = Literal["ACTIVE", "ARCHIVED", "SUSPENDED"]

router = APIRouter()


@router.get("/", response_model=list[WorkspaceResponseDTO])
async def get_workspaces(
    session: SessionDependency,
    user_id: CurrentUserId,
    pagination: PaginationDependency,
    workspace_status: Annotated[
        WorkspaceStatus | None, Query(alias="status")
    ] = None,
):
    return await workspaces_crud.get_workspaces(
        session=session,
        user_id=user_id,
        pagination=pagination,
        workspace_status=workspace_status,
    )


@router.get("/{workspace_id}", response_model=WorkspaceResponseDTO)
async def get_workspace(
    session: SessionDependency,
    user_id: CurrentUserId,
    workspace_id: IdPath,
):
    return await workspaces_crud.get_workspace_or_404(
        session=session,
        workspace_id=workspace_id,
        user_id=user_id,
    )


@router.post(
    "/",
    response_model=WorkspaceResponseDTO,
    status_code=status.HTTP_201_CREATED,
)
async def create_workspace(
    session: SessionDependency,
    user_id: CurrentUserId,
    workspace: WorkspaceCreateDTO,
):
    return await workspaces_crud.create_workspace(
        session=session,
        user_id=user_id,
        workspace=workspace,
    )


@router.patch("/{workspace_id}", response_model=WorkspaceResponseDTO)
async def update_workspace(
    session: SessionDependency,
    user_id: CurrentUserId,
    workspace_id: IdPath,
    workspace: WorkspaceUpdateDTO,
):
    return await workspaces_crud.update_workspace(
        session=session,
        user_id=user_id,
        workspace_id=workspace_id,
        workspace=workspace,
    )


@router.delete(
    "/{workspace_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_workspace(
    session: SessionDependency,
    user_id: CurrentUserId,
    workspace_id: IdPath,
):
    await workspaces_crud.delete_workspace(
    session=session,
    user_id=user_id,
    workspace_id=workspace_id,
    )

__all__ = ["router"]
