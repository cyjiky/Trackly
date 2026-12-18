from typing import Sequence
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.exceptions import NotFoundError
from core.models import Task
from api.dtos import (
    TaskCreateDTO,
    TaskUpdateDTO,
)
from utils import utc_now
from . import (
    tasks_category as tasks_category_crud,
    users as users_crud,
    workspaces as workspaces_crud,
)


async def check_task_references(
    session: AsyncSession,
    user_id: int,
    data: dict,
) -> None:
    """404 if an id in the task's data points to nothing.

    The workspace must also be one the current user is a member of.
    """
    if data.get("assignee_id") is not None:
        await users_crud.get_user_or_404(session, data["assignee_id"])
    if data.get("workspace_id") is not None:
        await workspaces_crud.get_workspace_or_404(
            session, data["workspace_id"], user_id
        )
    if data.get("category_id") is not None:
        await tasks_category_crud.get_task_category_or_404(
            session, data["category_id"]
        )


async def create_task(
    session: AsyncSession,
    user_id: int,
    task_in: TaskCreateDTO,
) -> Task:
    data = task_in.model_dump()
    await check_task_references(session, user_id, data)

    task = Task(**data, creator_id=user_id)
    session.add(task)
    await session.flush()
    await session.refresh(task)
    return task


async def get_task(
    session: AsyncSession,
    task_id: int,
    include_deleted: bool = False,
) -> Task | None:
    stmt = select(Task).where(Task.id == task_id)
    if not include_deleted:
        stmt = stmt.where(Task.deleted_at.is_(None))
    return await session.scalar(stmt)


async def get_task_or_404(
    session: AsyncSession,
    task_id: int,
) -> Task:
    task = await get_task(session, task_id)
    if task is None:
        raise NotFoundError(resource_id=task_id, resource="Task")
    return task


async def get_tasks(
    session: AsyncSession,
    creator_id: int | None = None,
    offset: int = 0,
    limit: int | None = None,
) -> Sequence[Task]:
    stmt = select(Task).order_by(Task.id)
    if creator_id is not None:
        stmt = stmt.where(Task.creator_id == creator_id)
    stmt = stmt.offset(offset)
    if limit is not None:
        stmt = stmt.limit(limit)
    res = await session.scalars(stmt)
    return res.all()


async def update_task(
    session: AsyncSession,
    user_id: int,
    task: Task,
    task_update: TaskUpdateDTO,
    partial: bool = False,
) -> Task:
    update_data = task_update.model_dump(exclude_unset=partial)
    if not update_data:
        return task
    await check_task_references(session, user_id, update_data)
    for name, val in update_data.items():
        setattr(task, name, val)
    await session.flush()
    await session.refresh(task)
    return task


async def delete_task(
    session: AsyncSession,
    task: Task,
    hard: bool = False,
) -> None:
    if hard:
        await session.delete(task)
        await session.flush()
    elif task.deleted_at is None:
        task.deleted_at = utc_now()


__all__ = (
    'create_task',
    'get_task',
    'get_task_or_404',
    'get_tasks',
    'update_task',
    'delete_task',
)
