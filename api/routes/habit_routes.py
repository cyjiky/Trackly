from datetime import date
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from api.dependencies import CurrentUserId, SessionDependency
from api.dtos import (
    HabitCategoryCreateDTO,
    HabitCategoryResponseDTO,
    HabitCategoryUpdateDTO,
    HabitCompletionCreateDTO,
    HabitCompletionResponseDTO,
    HabitCompletionStatus,
    HabitCreateDTO,
    HabitResponseDTO,
    HabitStatus,
    HabitUpdateDTO,
)
from api.pagination import PaginationDependency
from api.path_params import IdPath
from core.models import HabitCompletions, Habits, HabitsCategories
from utils import utc_now

habit_router = APIRouter()


# ---------- Helpers ----------

async def get_category_or_404(
    session: AsyncSession, category_id: int, user_id: int
) -> HabitsCategories:
    category = await session.scalar(
        select(HabitsCategories).where(
            HabitsCategories.id == category_id,
            HabitsCategories.user_id == user_id,
            HabitsCategories.deleted_at.is_(None),
        )
    )
    if category is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Category not found")
    return category


async def get_habit_or_404(
    session: AsyncSession, habit_id: int, user_id: int
) -> Habits:
    habit = await session.scalar(
        select(Habits)
        .options(selectinload(Habits.category))
        .where(
            Habits.id == habit_id,
            Habits.creator_id == user_id,
            Habits.deleted_at.is_(None),
        )
    )
    if habit is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Habit not found")
    return habit


# ---------- Categories ----------

@habit_router.get("/category", response_model=list[HabitCategoryResponseDTO])
async def get_categories(
    session: SessionDependency,
    user_id: CurrentUserId,
    pagination: PaginationDependency,
):
    result = await session.scalars(
        select(HabitsCategories)
        .where(
            HabitsCategories.user_id == user_id,
            HabitsCategories.deleted_at.is_(None),
        )
        .order_by(HabitsCategories.id)
        .offset(pagination.offset)
        .limit(pagination.limit)
    )
    return result.all()


@habit_router.post(
    "/category",
    response_model=HabitCategoryResponseDTO,
    status_code=status.HTTP_201_CREATED,
)
async def create_category(
    session: SessionDependency,
    user_id: CurrentUserId,
    category: HabitCategoryCreateDTO,
):
    db_category = HabitsCategories(**category.model_dump(), user_id=user_id)
    session.add(db_category)
    await session.commit()
    return db_category


@habit_router.patch("/category/{category_id}", response_model=HabitCategoryResponseDTO)
async def update_category(
    session: SessionDependency,
    user_id: CurrentUserId,
    category_id: IdPath,
    category: HabitCategoryUpdateDTO,
):
    db_category = await get_category_or_404(session, category_id, user_id)
    for field, value in category.model_dump(exclude_unset=True).items():
        setattr(db_category, field, value)
    db_category.updated_at = utc_now()
    await session.commit()
    return db_category


@habit_router.delete("/category/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_category(
    session: SessionDependency,
    user_id: CurrentUserId,
    category_id: IdPath,
):
    """Soft delete the category and detach it from its habits."""
    db_category = await get_category_or_404(session, category_id, user_id)
    db_category.deleted_at = utc_now()
    await session.execute(
        update(Habits)
        .where(Habits.category_id == category_id)
        .values(category_id=None)
    )
    await session.commit()


# ---------- Habits ----------

@habit_router.get("/", response_model=list[HabitResponseDTO])
async def get_habits(
    session: SessionDependency,
    user_id: CurrentUserId,
    pagination: PaginationDependency,
    habit_status: Annotated[HabitStatus | None, Query(alias="status")] = None,
    category_id: Annotated[int | None, Query(ge=1)] = None,
):
    stmt = (
        select(Habits)
        .options(selectinload(Habits.category))
        .where(Habits.creator_id == user_id, Habits.deleted_at.is_(None))
    )
    if habit_status is not None:
        stmt = stmt.where(Habits.status == habit_status)
    if category_id is not None:
        stmt = stmt.where(Habits.category_id == category_id)

    result = await session.scalars(
        stmt.order_by(Habits.id).offset(pagination.offset).limit(pagination.limit)
    )
    return result.all()


@habit_router.get("/{habit_id}", response_model=HabitResponseDTO)
async def get_habit(
    session: SessionDependency,
    user_id: CurrentUserId,
    habit_id: IdPath,
):
    return await get_habit_or_404(session, habit_id, user_id)


@habit_router.post(
    "/",
    response_model=HabitResponseDTO,
    status_code=status.HTTP_201_CREATED,
)
async def create_habit(
    session: SessionDependency,
    user_id: CurrentUserId,
    habit: HabitCreateDTO,
):
    if habit.category_id is not None:
        await get_category_or_404(session, habit.category_id, user_id)

    db_habit = Habits(**habit.model_dump(), creator_id=user_id)
    session.add(db_habit)
    await session.commit()
    await session.refresh(db_habit, ["category"])
    return db_habit


@habit_router.patch("/{habit_id}", response_model=HabitResponseDTO)
async def update_habit(
    session: SessionDependency,
    user_id: CurrentUserId,
    habit_id: IdPath,
    habit: HabitUpdateDTO,
):
    db_habit = await get_habit_or_404(session, habit_id, user_id)
    data = habit.model_dump(exclude_unset=True)
    if data.get("category_id") is not None:
        await get_category_or_404(session, data["category_id"], user_id)

    for field, value in data.items():
        setattr(db_habit, field, value)
    db_habit.updated_at = utc_now()
    await session.commit()
    await session.refresh(db_habit, ["category"])
    return db_habit


@habit_router.delete("/{habit_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_habit(
    session: SessionDependency,
    user_id: CurrentUserId,
    habit_id: IdPath,
):
    db_habit = await get_habit_or_404(session, habit_id, user_id)
    db_habit.deleted_at = utc_now()
    await session.commit()


# ---------- Completions ----------

@habit_router.get(
    "/{habit_id}/completion",
    response_model=list[HabitCompletionResponseDTO],
)
async def get_completions(
    session: SessionDependency,
    user_id: CurrentUserId,
    habit_id: IdPath,
    pagination: PaginationDependency,
    date_from: date | None = None,
    date_to: date | None = None,
    completion_status: Annotated[
        HabitCompletionStatus | None, Query(alias="status")
    ] = None,
):
    await get_habit_or_404(session, habit_id, user_id)

    stmt = select(HabitCompletions).where(HabitCompletions.habit_id == habit_id)
    if date_from is not None:
        stmt = stmt.where(HabitCompletions.local_timestamp >= date_from)
    if date_to is not None:
        stmt = stmt.where(HabitCompletions.local_timestamp <= date_to)
    if completion_status is not None:
        stmt = stmt.where(HabitCompletions.status == completion_status)

    result = await session.scalars(
        stmt.order_by(HabitCompletions.local_timestamp.desc())
        .offset(pagination.offset)
        .limit(pagination.limit)
    )
    return result.all()


@habit_router.post(
    "/completion",
    response_model=HabitCompletionResponseDTO,
    status_code=status.HTTP_201_CREATED,
)
async def complete_habit(
    session: SessionDependency,
    user_id: CurrentUserId,
    completion: HabitCompletionCreateDTO,
):
    await get_habit_or_404(session, completion.habit_id, user_id)

    db_completion = HabitCompletions(**completion.model_dump(exclude_none=True))
    session.add(db_completion)
    await session.commit()
    return db_completion


@habit_router.delete(
    "/completion/{completion_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def incomplete_habit(
    session: SessionDependency,
    user_id: CurrentUserId,
    completion_id: IdPath,
):
    """Hard delete."""
    db_completion = await session.scalar(
        select(HabitCompletions)
        .join(Habits)
        .where(
            HabitCompletions.id == completion_id,
            Habits.creator_id == user_id,
            Habits.deleted_at.is_(None),
        )
    )
    if db_completion is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Completion not found")

    await session.delete(db_completion)
    await session.commit()


__all__ = [
    "habit_router"
]
