from typing import Annotated
from fastapi import APIRouter, Query, status

from api.dependencies import SessionDependency, CurrentUserId, TaskById
from api.crud import tasks as crud
from api.dtos import (
    TaskCreateDTO,
    TaskResponseDTO,
    TaskUpdateDTO,
)
from api.pagination import PaginationDependency
from api.path_params import IdQueryOptional

router = APIRouter()


@router.post(
    '/',
    response_model=TaskResponseDTO,
    status_code=status.HTTP_201_CREATED,
)
async def create_task(
    session: SessionDependency,
    user_id: CurrentUserId,
    task_in: TaskCreateDTO,
) -> TaskResponseDTO:
    return await crud.create_task(
        session=session,
        user_id=user_id,
        task_in=task_in,
    )


@router.get(
    '/',
    response_model=list[TaskResponseDTO],
)
async def get_tasks(
    session: SessionDependency,
    pagination: PaginationDependency,
    creator_id: IdQueryOptional = None,
) -> list[TaskResponseDTO]:
    return await crud.get_tasks(
        session=session,
        creator_id=creator_id,
        offset=pagination.offset,
        limit=pagination.limit,
    )


@router.get(
    '/{task_id}/',
    response_model=TaskResponseDTO,
)
async def get_task(
    task: TaskById,
) -> TaskResponseDTO:
    return task


@router.patch(
    '/{task_id}/',
    response_model=TaskResponseDTO,
)
async def update_task(
    session: SessionDependency,
    task: TaskById,
    task_update: TaskUpdateDTO,
) -> TaskResponseDTO:
    return await crud.update_task(
        session=session,
        task=task,
        task_update=task_update,
        partial=True,
    )


@router.delete(
    '/{task_id}/',
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_task(
    session: SessionDependency,
    task: TaskById,
    hard: Annotated[bool, Query()] = False,
) -> None:
    await crud.delete_task(
        session=session,
        task=task,
        hard=hard,
    )
