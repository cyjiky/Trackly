from typing import Sequence
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.models import TaskCategory
from api.dtos import (
    TaskCategoryCreateDTO,
    TaskCategoryUpdateDTO,
)


async def create_task_category(
    session: AsyncSession,
    creator_id: int,
    task_category_in: TaskCategoryCreateDTO,
) -> TaskCategory:
    category = TaskCategory(
        **task_category_in.model_dump(),
        creator_id=creator_id,
    )
    session.add(category)
    await session.commit()
    await session.refresh(category)
    return category


async def get_task_category(
    session: AsyncSession,
    task_category_id: int,
) -> TaskCategory | None:
    return await session.get(
        TaskCategory, task_category_id
    )


async def get_all_task_categories(
    session: AsyncSession,
    creator_id: int | None = None,
    workspace_id: int | None = None,
    offset: int = 0,
    limit: int | None = None,
) -> Sequence[TaskCategory]:
    stmt = select(TaskCategory).order_by(TaskCategory.id)
    if creator_id is not None:
        stmt = stmt.where(TaskCategory.creator_id == creator_id)
    if workspace_id is not None:
        stmt = stmt.where(TaskCategory.workspace_id == workspace_id)
    stmt = stmt.offset(offset)
    if limit is not None:
        stmt = stmt.limit(limit)
    res = await session.scalars(stmt)
    return res.all()


async def update_task_category(
    session: AsyncSession,
    task_category: TaskCategory,
    task_category_update: TaskCategoryUpdateDTO,
    partial: bool = False,
) -> TaskCategory:
    update_data = task_category_update.model_dump(exclude_unset=partial)
    for name, val in update_data.items():
        setattr(task_category, name, val)
    await session.commit()
    await session.refresh(task_category)
    return task_category


async def delete_task_category(
    session: AsyncSession,
    task_category: TaskCategory,
) -> None:
    await session.delete(task_category)
    await session.commit()


__all__ = (
    'create_task_category',
    'get_task_category',
    'get_all_task_categories',
    'update_task_category',
    'delete_task_category',
)
