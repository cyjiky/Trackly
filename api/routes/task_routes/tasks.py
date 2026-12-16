from typing import List
from fastapi import APIRouter, status

from api.dependencies import SessionDependency, CurrentUserId, TaskById
from api.crud import tasks as crud
from api.dtos import (
    TaskCreateDTO,
    TaskResponseDTO,
    TaskUpdateDTO
)

router = APIRouter()


@router.post(
    '/',
    response_model=TaskResponseDTO,
    status_code=status.HTTP_201_CREATED
)
async def create_task(
    session: SessionDependency,
    user_id: CurrentUserId,
    task_in: TaskCreateDTO
) -> TaskResponseDTO:
    return await crud.create_task(
        session=session,
        user_id=user_id,
        task_in=task_in
    )


@router.get(
    '/{task_id}/',
    response_model=TaskResponseDTO
)
async def get_task(
    task: TaskById
) -> TaskResponseDTO:
    return task


@router.get(
    '/',
    response_model=List[TaskResponseDTO]
)
async def get_tasks(
    session: SessionDependency,
):
    return await crud.get_tasks(session=session)


@router.patch(
    '/{task_id}/',
    response_model=TaskResponseDTO
)
async def update_task(
    task_update: TaskUpdateDTO,
    task: TaskById,
    session: SessionDependency,
) -> TaskResponseDTO:
    return await crud.update_task(
        session=session,
        task=task,
        task_update=task_update,
        partial=True
    )


@router.delete(
    '/{task_id}/',
    status_code=status.HTTP_204_NO_CONTENT
)
async def delete_task(
    session: SessionDependency,
    task: TaskById
) -> None:
    await crud.delete_task(session=session, task=task)
