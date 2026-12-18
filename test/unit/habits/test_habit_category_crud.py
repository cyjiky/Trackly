from datetime import datetime, timezone

import pytest

from api.crud import habits as habits_crud
from api.dtos import HabitCategoryCreateDTO, HabitCategoryUpdateDTO
from api.pagination import PaginationParams
from core.exceptions import NotFoundError
from core.models import Habits, HabitsCategories, User
from conftest import count_commits, seed_habit, seed_habit_category
from sqlalchemy.ext.asyncio import AsyncSession


@pytest.mark.asyncio
async def test_crud_create_and_get_habit_category(
    session: AsyncSession,
    seeded_user: User,
) -> None:
    with count_commits() as commits:
        created = await habits_crud.create_category(
            session=session,
            user_id=seeded_user.id,
            category=HabitCategoryCreateDTO(name="Fitness", color="#112233"),
        )

    assert created.id == 1
    assert created.user_id == seeded_user.id
    assert created.name == "Fitness"
    assert created.color == "#112233"
    assert created.deleted_at is None
    assert (
        await habits_crud.get_category_or_404(session, created.id, seeded_user.id)
        is created
    )
    assert commits.count == 0  # CRUD only flushes


@pytest.mark.asyncio
async def test_crud_create_habit_category_default_color(
    session: AsyncSession,
    seeded_user: User,
) -> None:
    created = await habits_crud.create_category(
        session=session,
        user_id=seeded_user.id,
        category=HabitCategoryCreateDTO(name="Mind"),
    )
    assert created.color == "#fff9e2"


@pytest.mark.asyncio
async def test_crud_get_habit_categories_scoped_to_user_and_paginated(
    session: AsyncSession,
    seeded_user: User,
    other_user: User,
) -> None:
    await seed_habit_category(session, user_id=seeded_user.id, name="C1")
    await seed_habit_category(session, user_id=other_user.id, name="C2")
    await seed_habit_category(session, user_id=seeded_user.id, name="C3")
    await seed_habit_category(
        session,
        user_id=seeded_user.id,
        name="C4 deleted",
        deleted_at=datetime.now(timezone.utc),
    )
    await seed_habit_category(session, user_id=seeded_user.id, name="C5")

    mine = await habits_crud.get_categories(
        session, seeded_user.id, PaginationParams(page=1, page_size=10)
    )
    assert [c.name for c in mine] == ["C1", "C3", "C5"]

    paged = await habits_crud.get_categories(
        session, seeded_user.id, PaginationParams(page=2, page_size=2)
    )
    assert [c.name for c in paged] == ["C5"]


@pytest.mark.asyncio
async def test_crud_update_habit_category_partial(
    session: AsyncSession,
    seeded_user: User,
    seeded_habit_category: HabitsCategories,
) -> None:
    before = seeded_habit_category.updated_at

    with count_commits() as commits:
        updated = await habits_crud.update_category(
            session,
            seeded_user.id,
            seeded_habit_category.id,
            HabitCategoryUpdateDTO(name="Sport"),
        )

    assert updated.name == "Sport"
    assert updated.color == "#fff9e2"
    assert updated.updated_at >= before
    assert commits.count == 0  # CRUD only flushes


@pytest.mark.asyncio
async def test_crud_update_habit_category_of_other_user_not_found(
    session: AsyncSession,
    other_user: User,
    seeded_habit_category: HabitsCategories,
) -> None:
    with count_commits() as commits, pytest.raises(NotFoundError) as exc_info:
        await habits_crud.update_category(
            session,
            other_user.id,
            seeded_habit_category.id,
            HabitCategoryUpdateDTO(name="Hijacked"),
        )
    assert exc_info.value.status_code == 404
    assert commits.count == 0


@pytest.mark.asyncio
async def test_crud_delete_habit_category_soft_and_detaches_habits(
    session: AsyncSession,
    seeded_user: User,
    seeded_habit_category: HabitsCategories,
) -> None:
    habit = await seed_habit(
        session, creator_id=seeded_user.id, category_id=seeded_habit_category.id
    )

    with count_commits() as commits:
        await habits_crud.delete_category(
            session, seeded_user.id, seeded_habit_category.id
        )
    # Commit like the request's session dependency does
    await session.commit()

    category = await session.get(
        HabitsCategories, seeded_habit_category.id, populate_existing=True
    )
    assert category is not None
    assert category.deleted_at is not None
    refreshed = await session.get(Habits, habit.id, populate_existing=True)
    assert refreshed.category_id is None
    assert commits.count == 0  # CRUD only flushes

    with pytest.raises(NotFoundError):
        await habits_crud.get_category_or_404(
            session, seeded_habit_category.id, seeded_user.id
        )


@pytest.mark.asyncio
async def test_crud_delete_habit_category_twice_not_found(
    session: AsyncSession,
    seeded_user: User,
    seeded_habit_category: HabitsCategories,
) -> None:
    await habits_crud.delete_category(session, seeded_user.id, seeded_habit_category.id)
    await session.commit()
    with pytest.raises(NotFoundError):
        await habits_crud.delete_category(
            session, seeded_user.id, seeded_habit_category.id
        )


@pytest.mark.asyncio
async def test_get_habit_category_or_404_not_found(
    session: AsyncSession,
    seeded_user: User,
) -> None:
    with pytest.raises(NotFoundError) as exc_info:
        await habits_crud.get_category_or_404(session, 999, seeded_user.id)
    assert exc_info.value.status_code == 404
