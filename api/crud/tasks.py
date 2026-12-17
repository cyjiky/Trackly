from typing import Sequence
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.models import Task
from api.dtos import (
    TaskCreateDTO,
    TaskUpdateDTO,
)
from utils import utc_now


async def create_task(
    session: AsyncSession,
    user_id: int,
    task_in: TaskCreateDTO,
) -> Task:
    task = Task(**task_in.model_dump(), creator_id=user_id)
    session.add(task)
    await session.commit()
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
    task: Task,
    task_update: TaskUpdateDTO,
    partial: bool = False,
) -> Task:
    update_data = task_update.model_dump(exclude_unset=partial)
    if not update_data:
        return task
    for name, val in update_data.items():
        setattr(task, name, val)
    await session.commit()
    await session.refresh(task)
    return task


async def delete_task(
    session: AsyncSession,
    task: Task,
    hard: bool = False,
) -> None:
    if hard:
        await session.delete(task)
    else:
        if task.deleted_at is not None:
            return
        task.deleted_at = utc_now()
    await session.commit()


__all__ = (
    'create_task',
    'get_task',
    'get_tasks',
    'update_task',
    'delete_task',
)
