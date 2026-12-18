from datetime import date
from typing import Sequence

from sqlalchemy import Date, Select, cast, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload, with_expression

from api.dtos import (
    HabitCategoryCreateDTO,
    HabitCategoryUpdateDTO,
    HabitCompletionCreateDTO,
    HabitCompletionStatus,
    HabitCreateDTO,
    HabitStatus,
    HabitUpdateDTO,
)
from api.pagination import PaginationParams
from core.exceptions import NotFoundError
from core.models import HabitCompletions, Habits, HabitsCategories, HabitWeekday

from utils import utc_now

# ---------- Helpers ----------

# Day of completed_at in the habit's timezone, computed by Postgres.
# habit_completions has no local_timestamp column (3NF): it follows from
# completed_at and habits.timezone.
COMPLETION_LOCAL_DATE = cast(
    func.timezone(Habits.timezone, HabitCompletions.completed_at), Date
)


def _completions_select() -> Select[tuple[HabitCompletions]]:
    """Completions joined to their habit, with local_timestamp filled in."""
    return (
        select(HabitCompletions)
        .join(Habits, Habits.id == HabitCompletions.habit_id)
        .options(with_expression(HabitCompletions.local_timestamp, COMPLETION_LOCAL_DATE))
    )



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
        raise NotFoundError(resource_id=category_id, resource="HabitCategory")
    return category


async def get_habit_or_404(
    session: AsyncSession, habit_id: int, user_id: int
) -> Habits:
    habit = await session.scalar(
        select(Habits)
        .options(selectinload(Habits.category), selectinload(Habits.weekdays))
        .where(
            Habits.id == habit_id,
            Habits.creator_id == user_id,
            Habits.deleted_at.is_(None),
        )
    )
    if habit is None or habit.creator_id != user_id:
        raise NotFoundError(resource_id=habit_id, resource="Habit")
    return habit


async def get_completion_or_404(
    session: AsyncSession, completion_id: int, user_id: int
) -> HabitCompletions:
    completion = await session.scalar(
        select(HabitCompletions)
        .join(Habits)
        .where(
            HabitCompletions.id == completion_id,
            Habits.creator_id == user_id,
            Habits.deleted_at.is_(None),
        )
    )
    if completion is None:
        raise NotFoundError(resource_id=completion_id, resource="HabitCompletion")
    return completion


# ---------- Categories ----------


async def get_categories(
    session: AsyncSession, user_id: int, pagination: PaginationParams
) -> Sequence[HabitsCategories]:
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


async def create_category(
    session: AsyncSession, user_id: int, category: HabitCategoryCreateDTO
) -> HabitsCategories:
    db_category = HabitsCategories(**category.model_dump(), user_id=user_id)
    session.add(db_category)
    await session.flush()
    return db_category


async def update_category(
    session: AsyncSession,
    user_id: int,
    category_id: int,
    category: HabitCategoryUpdateDTO,
) -> HabitsCategories:
    db_category = await get_category_or_404(session, category_id, user_id)
    for field, value in category.model_dump(exclude_unset=True).items():
        setattr(db_category, field, value)
    db_category.updated_at = utc_now()
    await session.flush()
    return db_category


async def delete_category(
    session: AsyncSession, user_id: int, category_id: int
) -> None:
    """Soft delete the category and detach it from its habits."""
    db_category = await get_category_or_404(session, category_id, user_id)
    db_category.deleted_at = utc_now()
    await session.execute(
        update(Habits).where(Habits.category_id == category_id).values(category_id=None)
    )


# ---------- Habits ----------


async def get_habits(
    session: AsyncSession,
    user_id: int,
    pagination: PaginationParams,
    habit_status: HabitStatus | None = None,
    category_id: int | None = None,
) -> Sequence[Habits]:
    stmt = (
        select(Habits)
        .options(selectinload(Habits.category), selectinload(Habits.weekdays))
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


async def create_habit(
    session: AsyncSession, user_id: int, habit: HabitCreateDTO
) -> Habits:
    if habit.category_id is not None:
        await get_category_or_404(session, habit.category_id, user_id)

    habit_dict = habit.model_dump(exclude={"frequency_days"})
    db_habit = Habits(**habit_dict, creator_id=user_id)

    # Attach the days through the relationship: on flush SQLAlchemy inserts
    # the habit first, then the habit_weekdays rows with its new id.
    db_habit.weekdays = [
        HabitWeekday(weekday=weekday) for weekday in sorted(habit.frequency_days)
    ]

    session.add(db_habit)
    await session.flush()
    await session.refresh(db_habit, ["category"])
    return db_habit


async def update_habit(
    session: AsyncSession, user_id: int, habit_id: int, habit: HabitUpdateDTO
) -> Habits:
    db_habit = await get_habit_or_404(session, habit_id, user_id)
    data = habit.model_dump(exclude_unset=True)
    if data.get("category_id") is not None:
        await get_category_or_404(session, data["category_id"], user_id)

    # frequency_days is not a column of habits anymore: it lives in
    # habit_weekdays, so take it out before copying the other fields.
    frequency_days = data.pop("frequency_days", None)

    for field, value in data.items():
        setattr(db_habit, field, value)
    db_habit.updated_at = utc_now()

    if frequency_days is not None:
        # Replace the old schedule: the old rows are deleted, new ones inserted.
        # Relationsips will take care of deleting habit_weekdays that will become unused
        db_habit.weekdays = [
            HabitWeekday(weekday=weekday) for weekday in sorted(frequency_days)
        ]

    await session.flush()
    await session.refresh(db_habit, ["category"])
    return db_habit


async def delete_habit(session: AsyncSession, user_id: int, habit_id: int) -> None:
    db_habit = await get_habit_or_404(session, habit_id, user_id)
    db_habit.deleted_at = utc_now()

    # since we use soft deletion, we don't need to remove habits_weekdays entries


# ---------- Completions ----------


async def get_completions(
    session: AsyncSession,
    user_id: int,
    habit_id: int,
    pagination: PaginationParams,
    date_from: date | None = None,
    date_to: date | None = None,
    completion_status: HabitCompletionStatus | None = None,
) -> Sequence[HabitCompletions]:
    await get_habit_or_404(session, habit_id, user_id)

    stmt = _completions_select().where(HabitCompletions.habit_id == habit_id)
    # Both bounds inclusive, on the day in the habit's timezone
    if date_from is not None:
        stmt = stmt.where(COMPLETION_LOCAL_DATE >= date_from)
    if date_to is not None:
        stmt = stmt.where(COMPLETION_LOCAL_DATE <= date_to)
    if completion_status is not None:
        stmt = stmt.where(HabitCompletions.status == completion_status)

    result = await session.scalars(
        stmt.order_by(
            HabitCompletions.completed_at.desc().nulls_last(),
            HabitCompletions.id.desc(),
        )
        .offset(pagination.offset)
        .limit(pagination.limit)
        .execution_options(populate_existing=True)
    )
    return result.all()


async def create_completion(
    session: AsyncSession, user_id: int, completion: HabitCompletionCreateDTO
) -> HabitCompletions:
    await get_habit_or_404(session, completion.habit_id, user_id)

    db_completion = HabitCompletions(**completion.model_dump(exclude_none=True))
    session.add(db_completion)
    await session.flush()

    # Load it back so Postgres fills in completed_at and local_timestamp
    return await session.scalar(
        _completions_select()
        .where(HabitCompletions.id == db_completion.id)
        .execution_options(populate_existing=True)
    )


async def delete_completion(
    session: AsyncSession, user_id: int, completion_id: int
) -> None:
    """Hard delete."""
    db_completion = await get_completion_or_404(session, completion_id, user_id)
    await session.delete(db_completion)
    await session.flush()


__all__ = (
    "get_category_or_404",
    "get_habit_or_404",
    "get_completion_or_404",
    "get_categories",
    "create_category",
    "update_category",
    "delete_category",
    "get_habits",
    "create_habit",
    "update_habit",
    "delete_habit",
    "get_completions",
    "create_completion",
    "delete_completion",
)
