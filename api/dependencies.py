from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from api.path_params import IdPath
from core.exceptions import NotFoundError
from core.models import User, Task, TaskCategory, db_helper
from .crud import (
    users as users_crud,
    tasks as tasks_crud,
    tasks_category as tasks_category_crud,
)

SessionDependency = Annotated[AsyncSession, Depends(db_helper.session_getter)]


# TODO: replace with the authenticated user once auth exists
async def get_current_user_id(
    user_id: IdPath, 
    session: SessionDependency,
) -> int:
    user = await users_crud.get_user(session=session, user_id=user_id)
    if user is not None:
        return user.id
    raise NotFoundError(resource_id=user_id, resource="User")


async def user_by_id(
    user_id: IdPath,
    session: SessionDependency,
) -> User:
    user = await users_crud.get_user(session=session, user_id=user_id)
    if user is not None:
        return user
    raise NotFoundError(resource_id=user_id, resource="User")


async def task_by_id(
    task_id: IdPath,
    session: SessionDependency,
) -> Task:
    task = await tasks_crud.get_task(session=session, task_id=task_id)
    if task is not None:
        return task
    raise NotFoundError(resource_id=task_id, resource="Task")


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
    raise NotFoundError(resource_id=category_id, resource="TaskCategory")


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
    "task_category_by_id",
    "TaskCategoryById"
)
