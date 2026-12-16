from typing import Annotated

from fastapi import Depends, HTTPException, Path, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from core.models import User, Task, db_helper
from .crud import (
    users as users_crud, 
    tasks as tasks_crud
)

SessionDependency = Annotated[AsyncSession, Depends(db_helper.session_getter)]


def raise_not_found(name: str, obj: int | str) -> None:
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"{name} with id={obj} not found",
    )


# TODO: replace with the authenticated user once auth exists
async def get_current_user_id(
    user_id: Annotated[int, Query(ge=1)],
    session: SessionDependency,
) -> int:
    user = await users_crud.get_user(session=session, user_id=user_id)
    if user is not None:
        return user.id
    raise_not_found("User", user_id)


async def user_by_id(
    user_id: Annotated[int, Path(ge=1)],
    session: SessionDependency,
) -> User:
    user = await users_crud.get_user(session=session, user_id=user_id)
    if user is not None:
        return user
    raise_not_found("User", user_id)

async def task_by_id(
    task_id: Annotated[int, Path(ge=1)],
    session: SessionDependency,
) -> Task:
    task = await tasks_crud.get_task(session=session, task_id=task_id)
    if task is not None:
        return task
    raise_not_found("Task", task_id)


CurrentUserId = Annotated[int, Depends(get_current_user_id)]
UserById = Annotated[User, Depends(user_by_id)]
TaskById = Annotated[Task, Depends(task_by_id)]

__all__ = (
    "SessionDependency",
    "CurrentUserId",
    "UserById",
    "get_current_user_id",
    "user_by_id",
    "TaskById", 
    "task_by_id",
    "raise_not_found",
)
