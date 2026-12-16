from typing import Sequence
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.models import Task
from api.dtos import (
    TaskCreateDTO,
    TaskUpdateDTO
)
from utils import utc_now


async def create_task(
    session: AsyncSession,
    user_id: int,
    task_in: TaskCreateDTO
) -> Task:
    task = Task(**task_in.model_dump(), creator_id=user_id)
    session.add(task)
    await session.commit()
    await session.refresh(task)
    return task


async def get_task(
    session: AsyncSession,
    task_id: int
) -> Task | None:
    stmt = select(Task).where(
        Task.id == task_id,
        Task.deleted_at.is_(None)
    )
    return await session.scalar(stmt)


async def get_tasks(
    session: AsyncSession,
) -> Sequence[Task]:
    stmt = (
        select(Task)
        .where(Task.deleted_at.is_(None))
        .order_by(Task.id)
    )
    res = await session.scalars(stmt)
    return res.all()


async def update_task(
    session: AsyncSession,
    task: Task,
    task_update: TaskUpdateDTO,
    partial: bool = False
) -> Task:
    for name, val in task_update.model_dump(
        exclude_unset=partial
    ).items():
        setattr(task, name, val)
    await session.commit()
    await session.refresh(task)
    return task


async def delete_task(
    session: AsyncSession,
    task: Task
) -> None:
    task.deleted_at = utc_now()
    await session.commit()


__all__ = (
    'create_task',
    'get_task',
    'get_tasks',
    'update_task',
    'delete_task'
)
