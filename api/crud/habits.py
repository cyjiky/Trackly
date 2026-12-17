from datetime import date
from typing import Sequence

from fastapi import HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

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
from core.models import HabitCompletions, Habits, HabitsCategories
from utils import utc_now


class HabitCRUD:
    # ---------- Helpers ----------

    @staticmethod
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

    @staticmethod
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

    @staticmethod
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
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Completion not found")
        return completion

    # ---------- Categories ----------

    @staticmethod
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

    @staticmethod
    async def create_category(
        session: AsyncSession, user_id: int, category: HabitCategoryCreateDTO
    ) -> HabitsCategories:
        db_category = HabitsCategories(**category.model_dump(), user_id=user_id)
        session.add(db_category)
        await session.commit()
        return db_category

    @staticmethod
    async def update_category(
        session: AsyncSession,
        user_id: int,
        category_id: int,
        category: HabitCategoryUpdateDTO,
    ) -> HabitsCategories:
        db_category = await HabitCRUD.get_category_or_404(
            session, category_id, user_id
        )
        for field, value in category.model_dump(exclude_unset=True).items():
            setattr(db_category, field, value)
        db_category.updated_at = utc_now()
        await session.commit()
        return db_category

    @staticmethod
    async def delete_category(
        session: AsyncSession, user_id: int, category_id: int
    ) -> None:
        """Soft delete the category and detach it from its habits."""
        db_category = await HabitCRUD.get_category_or_404(
            session, category_id, user_id
        )
        db_category.deleted_at = utc_now()
        await session.execute(
            update(Habits)
            .where(Habits.category_id == category_id)
            .values(category_id=None)
        )
        await session.commit()

    # ---------- Habits ----------

    @staticmethod
    async def get_habits(
        session: AsyncSession,
        user_id: int,
        pagination: PaginationParams,
        habit_status: HabitStatus | None = None,
        category_id: int | None = None,
    ) -> Sequence[Habits]:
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
            stmt.order_by(Habits.id)
            .offset(pagination.offset)
            .limit(pagination.limit)
        )
        return result.all()

    @staticmethod
    async def create_habit(
        session: AsyncSession, user_id: int, habit: HabitCreateDTO
    ) -> Habits:
        if habit.category_id is not None:
            await HabitCRUD.get_category_or_404(
                session, habit.category_id, user_id
            )

        db_habit = Habits(**habit.model_dump(), creator_id=user_id)
        session.add(db_habit)
        await session.commit()
        await session.refresh(db_habit, ["category"])
        return db_habit

    @staticmethod
    async def update_habit(
        session: AsyncSession, user_id: int, habit_id: int, habit: HabitUpdateDTO
    ) -> Habits:
        db_habit = await HabitCRUD.get_habit_or_404(session, habit_id, user_id)
        data = habit.model_dump(exclude_unset=True)
        if data.get("category_id") is not None:
            await HabitCRUD.get_category_or_404(
                session, data["category_id"], user_id
            )

        for field, value in data.items():
            setattr(db_habit, field, value)
        db_habit.updated_at = utc_now()
        await session.commit()
        await session.refresh(db_habit, ["category"])
        return db_habit

    @staticmethod
    async def delete_habit(
        session: AsyncSession, user_id: int, habit_id: int
    ) -> None:
        db_habit = await HabitCRUD.get_habit_or_404(session, habit_id, user_id)
        db_habit.deleted_at = utc_now()
        await session.commit()

    # ---------- Completions ----------

    @staticmethod
    async def get_completions(
        session: AsyncSession,
        user_id: int,
        habit_id: int,
        pagination: PaginationParams,
        date_from: date | None = None,
        date_to: date | None = None,
        completion_status: HabitCompletionStatus | None = None,
    ) -> Sequence[HabitCompletions]:
        await HabitCRUD.get_habit_or_404(session, habit_id, user_id)

        stmt = select(HabitCompletions).where(
            HabitCompletions.habit_id == habit_id
        )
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

    @staticmethod
    async def create_completion(
        session: AsyncSession, user_id: int, completion: HabitCompletionCreateDTO
    ) -> HabitCompletions:
        await HabitCRUD.get_habit_or_404(session, completion.habit_id, user_id)

        db_completion = HabitCompletions(
            **completion.model_dump(exclude_none=True)
        )
        session.add(db_completion)
        await session.commit()
        return db_completion

    @staticmethod
    async def delete_completion(
        session: AsyncSession, user_id: int, completion_id: int
    ) -> None:
        """Hard delete."""
        db_completion = await HabitCRUD.get_completion_or_404(
            session, completion_id, user_id
        )
        await session.delete(db_completion)
        await session.commit()
