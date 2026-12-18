from fastapi import APIRouter, status

from api.dependencies import (
    CurrentUserId,
    SessionDependency,
    TaskCategoryById,
)
from core.exceptions import ForbiddenError
from api.crud import tasks_category as crud
from api.dtos import (
    TaskCategoryCreateDTO,
    TaskCategoryResponseDTO,
    TaskCategoryUpdateDTO,
)
from api.pagination import PaginationDependency
from api.path_params import IdQueryOptional

router = APIRouter()


@router.post(
    '/',
    response_model=TaskCategoryResponseDTO,
    status_code=status.HTTP_201_CREATED,
)
async def create_task_category(
    session: SessionDependency,
    creator_id: CurrentUserId,
    task_category_in: TaskCategoryCreateDTO,
) -> TaskCategoryResponseDTO:
    return await crud.create_task_category(
        session=session,
        creator_id=creator_id,
        task_category_in=task_category_in,
    )


@router.get(
    '/',
    response_model=list[TaskCategoryResponseDTO],
)
async def get_task_categories(
    session: SessionDependency,
    pagination: PaginationDependency,
    _: CurrentUserId,
    creator_id: IdQueryOptional = None,
    workspace_id: IdQueryOptional = None,
) -> list[TaskCategoryResponseDTO]:
    return await crud.get_all_task_categories(
        session=session,
        creator_id=creator_id,
        workspace_id=workspace_id,
        offset=pagination.offset,
        limit=pagination.limit,
    )


@router.get(
    '/{category_id}/',
    response_model=TaskCategoryResponseDTO,
)
async def get_task_category(
    task_category: TaskCategoryById,
    _: CurrentUserId,
) -> TaskCategoryResponseDTO:
    return task_category


@router.patch(
    '/{category_id}/',
    response_model=TaskCategoryResponseDTO,
)
async def update_task_category(
    session: SessionDependency,
    task_category: TaskCategoryById,
    user_id: CurrentUserId,
    task_category_update: TaskCategoryUpdateDTO,
) -> TaskCategoryResponseDTO:
    if task_category.creator_id != user_id:
        raise ForbiddenError(reason="Only the category creator can modify it")
    return await crud.update_task_category(
        session=session,
        user_id=user_id,
        task_category=task_category,
        task_category_update=task_category_update,
        partial=True,
    )


@router.delete(
    '/{category_id}/',
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_task_category(
    session: SessionDependency,
    task_category: TaskCategoryById,
    user_id: CurrentUserId,
) -> None:
    if task_category.creator_id != user_id:
        raise ForbiddenError(reason="Only the category creator can modify it")
    await crud.delete_task_category(
        session=session,
        task_category=task_category,
    )
