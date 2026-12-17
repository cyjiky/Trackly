from typing import Annotated

from fastapi import Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from api.path_params import IdPath
from core.models import User, Task, TaskCategory, db_helper
from .crud import (
    users as users_crud,
    tasks as tasks_crud,
    tasks_category as tasks_category_crud,
)

SessionDependency = Annotated[AsyncSession, Depends(db_helper.session_getter)]


def raise_not_found(name: str, obj: int | str) -> None:
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"{name} with id={obj} not found",
    )


# TODO: replace with the authenticated user once auth exists
async def get_current_user_id(
    user_id: IdPath, 
    session: SessionDependency,
) -> int:
    user = await users_crud.get_user(session=session, user_id=user_id)
    if user is not None:
        return user.id
    raise_not_found("User", user_id)


async def user_by_id(
    user_id: IdPath,
    session: SessionDependency,
) -> User:
    user = await users_crud.get_user(session=session, user_id=user_id)
    if user is not None:
        return user
    raise_not_found("User", user_id)


async def task_by_id(
    task_id: IdPath,
    session: SessionDependency,
) -> Task:
    task = await tasks_crud.get_task(session=session, task_id=task_id)
    if task is not None:
        return task
    raise_not_found("Task", task_id)


async def task_category_by_id(
    category_id: IdPath,
    session: SessionDependency,
) -> TaskCategory:
    category = await tasks_category_crud.get_task_category(
        session=session,
        task_category_id=category_id,
    )
    if category is not None:
        return category
    raise_not_found("TaskCategory", category_id)


CurrentUserId = Annotated[int, Depends(get_current_user_id)]
UserById = Annotated[User, Depends(user_by_id)]
TaskById = Annotated[Task, Depends(task_by_id)]
TaskCategoryById = Annotated[TaskCategory, Depends(task_category_by_id)]

__all__ = (
    "SessionDependency",
    "CurrentUserId",
    "UserById",
    "get_current_user_id",
    "user_by_id",
    "TaskById",
    "task_by_id",
    "raise_not_found",
    "task_category_by_id",
    "TaskCategoryById"
)
