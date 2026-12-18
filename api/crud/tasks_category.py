from typing import Sequence
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.exceptions import NotFoundError
from core.models import TaskCategory
from api.dtos import (
    TaskCategoryCreateDTO,
    TaskCategoryUpdateDTO,
)
from . import workspaces as workspaces_crud


async def create_task_category(
    session: AsyncSession,
    creator_id: int,
    task_category_in: TaskCategoryCreateDTO,
) -> TaskCategory:
    if task_category_in.workspace_id is not None:
        await workspaces_crud.get_workspace_or_404(
            session, task_category_in.workspace_id, creator_id
        )

    category = TaskCategory(
        **task_category_in.model_dump(),
        creator_id=creator_id,
    )
    session.add(category)
    await session.flush()
    await session.refresh(category)
    return category


async def get_task_category(
    session: AsyncSession,
    task_category_id: int,
) -> TaskCategory | None:
    return await session.get(
        TaskCategory, task_category_id
    )


async def get_task_category_or_404(
    session: AsyncSession,
    task_category_id: int,
) -> TaskCategory:
    category = await get_task_category(session, task_category_id)
    if category is None:
        raise NotFoundError(resource_id=task_category_id, resource="TaskCategory")
    return category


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
    user_id: int,
    task_category: TaskCategory,
    task_category_update: TaskCategoryUpdateDTO,
    partial: bool = False,
) -> TaskCategory:
    update_data = task_category_update.model_dump(exclude_unset=partial)
    if update_data.get("workspace_id") is not None:
        await workspaces_crud.get_workspace_or_404(
            session, update_data["workspace_id"], user_id
        )
    for name, val in update_data.items():
        setattr(task_category, name, val)
    await session.flush()
    await session.refresh(task_category)
    return task_category


async def delete_task_category(
    session: AsyncSession,
    task_category: TaskCategory,
) -> None:
    await session.delete(task_category)
    await session.flush()


__all__ = (
    'create_task_category',
    'get_task_category',
    'get_task_category_or_404',
    'get_all_task_categories',
    'update_task_category',
    'delete_task_category',
)
