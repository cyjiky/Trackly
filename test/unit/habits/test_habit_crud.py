from datetime import date, datetime, timezone

import pytest

from api.crud import habits as habits_crud
from api.dtos import HabitCreateDTO, HabitUpdateDTO
from api.pagination import PaginationParams
from core.exceptions import NotFoundError
from core.models import Habits, HabitsCategories, User
from conftest import count_commits, seed_habit, seed_habit_category
from sqlalchemy.ext.asyncio import AsyncSession

PAGE = PaginationParams(page=1, page_size=10)


@pytest.mark.asyncio
async def test_crud_create_and_get_habit(
    session: AsyncSession,
    seeded_user: User,
    seeded_habit_category: HabitsCategories,
) -> None:
    habit_in = HabitCreateDTO(
        name="Read",
        description="20 pages",
        category_id=seeded_habit_category.id,
        timezone="Europe/Kyiv",
        frequency_days=[1, 3, 5],
        status="DRAFT",
        start_day=date(2026, 12, 1),
        end_day=date(2026, 12, 31),
    )
    with count_commits() as commits:
        created = await habits_crud.create_habit(session, seeded_user.id, habit_in)

    assert created.id == 1
    assert created.creator_id == seeded_user.id
    assert created.name == "Read"
    assert created.description == "20 pages"
    assert created.category_id == seeded_habit_category.id
    assert created.category.id == seeded_habit_category.id
    assert created.timezone == "Europe/Kyiv"
    assert created.frequency_days == [1, 3, 5]
    assert created.status == "DRAFT"
    assert created.start_day == date(2026, 12, 1)
    assert created.end_day == date(2026, 12, 31)
    assert commits.count == 0  # CRUD only flushes

    fetched = await habits_crud.get_habit_or_404(session, created.id, seeded_user.id)
    assert fetched.id == created.id


@pytest.mark.asyncio
async def test_crud_create_habit_defaults(
    session: AsyncSession,
    seeded_user: User,
) -> None:
    created = await habits_crud.create_habit(
        session, seeded_user.id, HabitCreateDTO(name="Meditate")
    )
    assert created.timezone == "Etc/UTC"
    assert created.frequency_days == [1, 2, 3, 4, 5, 6, 7]
    assert created.status == "ACTIVE"
    assert created.category is None


@pytest.mark.asyncio
async def test_crud_create_habit_with_foreign_category_not_found(
    session: AsyncSession,
    seeded_user: User,
    other_user: User,
) -> None:
    foreign = await seed_habit_category(session, user_id=other_user.id)
    with count_commits() as commits, pytest.raises(NotFoundError):
        await habits_crud.create_habit(
            session, seeded_user.id, HabitCreateDTO(name="X", category_id=foreign.id)
        )
    assert commits.count == 0


@pytest.mark.asyncio
async def test_crud_create_habit_with_deleted_category_not_found(
    session: AsyncSession,
    seeded_user: User,
) -> None:
    deleted = await seed_habit_category(
        session, user_id=seeded_user.id, deleted_at=datetime.now(timezone.utc)
    )
    with pytest.raises(NotFoundError):
        await habits_crud.create_habit(
            session, seeded_user.id, HabitCreateDTO(name="X", category_id=deleted.id)
        )


@pytest.mark.asyncio
async def test_crud_get_habits_filters_and_pagination(
    session: AsyncSession,
    seeded_user: User,
    other_user: User,
    seeded_habit_category: HabitsCategories,
) -> None:
    cat = seeded_habit_category.id
    await seed_habit(session, creator_id=seeded_user.id, name="H1", category_id=cat)
    await seed_habit(session, creator_id=other_user.id, name="H2")
    await seed_habit(session, creator_id=seeded_user.id, name="H3", status="PAUSED")
    await seed_habit(
        session, creator_id=seeded_user.id, name="H4 deleted",
        deleted_at=datetime.now(timezone.utc),
    )
    await seed_habit(
        session, creator_id=seeded_user.id, name="H5", status="PAUSED", category_id=cat
    )

    mine = await habits_crud.get_habits(session, seeded_user.id, PAGE)
    assert [h.name for h in mine] == ["H1", "H3", "H5"]

    paused = await habits_crud.get_habits(session, seeded_user.id, PAGE, habit_status="PAUSED")
    assert [h.name for h in paused] == ["H3", "H5"]

    by_cat = await habits_crud.get_habits(session, seeded_user.id, PAGE, category_id=cat)
    assert [h.name for h in by_cat] == ["H1", "H5"]

    combined = await habits_crud.get_habits(
        session, seeded_user.id, PAGE, habit_status="PAUSED", category_id=cat
    )
    assert [h.name for h in combined] == ["H5"]

    paged = await habits_crud.get_habits(
        session, seeded_user.id, PaginationParams(page=2, page_size=2)
    )
    assert [h.name for h in paged] == ["H5"]


@pytest.mark.asyncio
async def test_crud_get_habit_or_404_not_found_foreign_and_soft_deleted(
    session: AsyncSession,
    seeded_user: User,
    other_user: User,
) -> None:
    foreign = await seed_habit(session, creator_id=other_user.id)
    deleted = await seed_habit(
        session, creator_id=seeded_user.id, deleted_at=datetime.now(timezone.utc)
    )
    for habit_id in (999, foreign.id, deleted.id):
        with pytest.raises(NotFoundError) as exc_info:
            await habits_crud.get_habit_or_404(session, habit_id, seeded_user.id)
        assert exc_info.value.status_code == 404


@pytest.mark.asyncio
async def test_crud_update_habit_partial(
    session: AsyncSession,
    seeded_user: User,
    seeded_habit: Habits,
    seeded_habit_category: HabitsCategories,
) -> None:
    with count_commits() as commits:
        updated = await habits_crud.update_habit(
            session,
            seeded_user.id,
            seeded_habit.id,
            HabitUpdateDTO(
                status="PAUSED",
                frequency_days=[6, 7],
                category_id=seeded_habit_category.id,
            ),
        )

    assert updated.status == "PAUSED"
    assert updated.frequency_days == [6, 7]
    assert updated.category.id == seeded_habit_category.id
    assert updated.name == "Morning run"
    assert updated.description == "5 km before work"
    assert commits.count == 0  # CRUD only flushes


@pytest.mark.asyncio
async def test_crud_update_habit_detach_category(
    session: AsyncSession,
    seeded_user: User,
    seeded_habit_category: HabitsCategories,
) -> None:
    habit = await seed_habit(
        session, creator_id=seeded_user.id, category_id=seeded_habit_category.id
    )
    updated = await habits_crud.update_habit(
        session, seeded_user.id, habit.id, HabitUpdateDTO(category_id=None)
    )
    assert updated.category_id is None
    assert updated.category is None


@pytest.mark.asyncio
async def test_crud_update_habit_with_foreign_category_not_found(
    session: AsyncSession,
    seeded_user: User,
    other_user: User,
    seeded_habit: Habits,
) -> None:
    foreign = await seed_habit_category(session, user_id=other_user.id)
    with count_commits() as commits, pytest.raises(NotFoundError):
        await habits_crud.update_habit(
            session, seeded_user.id, seeded_habit.id, HabitUpdateDTO(category_id=foreign.id)
        )
    assert commits.count == 0


@pytest.mark.asyncio
async def test_crud_update_habit_of_other_user_not_found(
    session: AsyncSession,
    other_user: User,
    seeded_habit: Habits,
) -> None:
    with pytest.raises(NotFoundError):
        await habits_crud.update_habit(
            session, other_user.id, seeded_habit.id, HabitUpdateDTO(name="Hijacked")
        )


@pytest.mark.asyncio
async def test_crud_delete_habit_soft(
    session: AsyncSession,
    seeded_user: User,
    seeded_habit: Habits,
) -> None:
    with count_commits() as commits:
        await habits_crud.delete_habit(session, seeded_user.id, seeded_habit.id)
    # Commit like the request's session dependency does
    await session.commit()

    stored = await session.get(Habits, seeded_habit.id, populate_existing=True)
    assert stored is not None
    assert stored.deleted_at is not None
    assert commits.count == 0  # CRUD only flushes

    with pytest.raises(NotFoundError):
        await habits_crud.delete_habit(session, seeded_user.id, seeded_habit.id)
