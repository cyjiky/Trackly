from datetime import date, datetime, timezone

import pytest

from api.crud import habits as habits_crud
from api.dtos import HabitCompletionCreateDTO
from api.pagination import PaginationParams
from core.exceptions import NotFoundError
from core.models import HabitCompletions, Habits, User
from conftest import count_commits, seed_habit, seed_habit_completion
from sqlalchemy.ext.asyncio import AsyncSession

PAGE = PaginationParams(page=1, page_size=10)


@pytest.mark.asyncio
async def test_crud_create_completion(
    session: AsyncSession,
    seeded_user: User,
    seeded_habit: Habits,
) -> None:
    completion_in = HabitCompletionCreateDTO(
        habit_id=seeded_habit.id,
        completed_at=datetime(2026, 12, 5, 7, 30, tzinfo=timezone.utc),
        actual_value=30,
        note="Felt great",
        status="PARTIALLY_COMPLETED",
    )
    with count_commits() as commits:
        created = await habits_crud.create_completion(session, seeded_user.id, completion_in)

    assert created.id == 1
    assert created.habit_id == seeded_habit.id
    assert created.completed_at == datetime(2026, 12, 5, 7, 30, tzinfo=timezone.utc)
    # Not stored: the day of completed_at in the habit's timezone (Etc/UTC)
    assert created.local_timestamp == date(2026, 12, 5)
    assert created.actual_value == 30
    assert created.note == "Felt great"
    assert created.status == "PARTIALLY_COMPLETED"
    assert commits.count == 0  # CRUD only flushes


@pytest.mark.asyncio
async def test_crud_create_completion_defaults(
    session: AsyncSession,
    seeded_user: User,
    seeded_habit: Habits,
) -> None:
    created = await habits_crud.create_completion(
        session,
        seeded_user.id,
        HabitCompletionCreateDTO(habit_id=seeded_habit.id),
    )
    assert created.status == "COMPLETED"
    assert created.actual_value is None
    assert created.note is None
    # completed_at not given: filled in by the model default (now, UTC)
    assert created.completed_at is not None
    assert created.local_timestamp == created.completed_at.astimezone(timezone.utc).date()


@pytest.mark.asyncio
async def test_crud_completion_local_timestamp_uses_habit_timezone(
    session: AsyncSession,
    seeded_user: User,
) -> None:
    # 02:00 UTC on Dec 5 is still Dec 4 in New York (UTC-5)
    habit = await seed_habit(session, creator_id=seeded_user.id, timezone="America/New_York")
    created = await habits_crud.create_completion(
        session,
        seeded_user.id,
        HabitCompletionCreateDTO(
            habit_id=habit.id,
            completed_at=datetime(2026, 12, 5, 2, 0, tzinfo=timezone.utc),
        ),
    )
    assert created.local_timestamp == date(2026, 12, 4)

    on_4th = await habits_crud.get_completions(
        session, seeded_user.id, habit.id, PAGE,
        date_from=date(2026, 12, 4), date_to=date(2026, 12, 4),
    )
    assert [c.id for c in on_4th] == [created.id]
    on_5th = await habits_crud.get_completions(
        session, seeded_user.id, habit.id, PAGE, date_from=date(2026, 12, 5)
    )
    assert on_5th == []


@pytest.mark.asyncio
async def test_crud_create_completion_for_foreign_or_deleted_habit_not_found(
    session: AsyncSession,
    seeded_user: User,
    other_user: User,
) -> None:
    foreign = await seed_habit(session, creator_id=other_user.id)
    deleted = await seed_habit(
        session, creator_id=seeded_user.id, deleted_at=datetime.now(timezone.utc)
    )
    for habit_id in (999, foreign.id, deleted.id):
        with count_commits() as commits, pytest.raises(NotFoundError):
            await habits_crud.create_completion(
                session,
                seeded_user.id,
                HabitCompletionCreateDTO(habit_id=habit_id),
            )
        assert commits.count == 0


@pytest.mark.asyncio
async def test_crud_get_completions_filters_order_and_pagination(
    session: AsyncSession,
    seeded_user: User,
    seeded_habit: Habits,
) -> None:
    other_habit = await seed_habit(session, creator_id=seeded_user.id, name="Other")
    for day, status in [(1, "COMPLETED"), (3, "SKIPPED"), (5, "COMPLETED"), (7, "MISSED")]:
        await seed_habit_completion(
            session, habit_id=seeded_habit.id, completed_on=date(2026, 12, day), status=status
        )
    await seed_habit_completion(session, habit_id=other_habit.id, completed_on=date(2026, 12, 2))

    def days(completions) -> list[int]:
        return [c.local_timestamp.day for c in completions]

    all_ = await habits_crud.get_completions(session, seeded_user.id, seeded_habit.id, PAGE)
    assert days(all_) == [7, 5, 3, 1]  # newest first, only this habit

    ranged = await habits_crud.get_completions(
        session, seeded_user.id, seeded_habit.id, PAGE,
        date_from=date(2026, 12, 3), date_to=date(2026, 12, 5),
    )
    assert days(ranged) == [5, 3]  # both bounds inclusive

    completed = await habits_crud.get_completions(
        session, seeded_user.id, seeded_habit.id, PAGE, completion_status="COMPLETED"
    )
    assert days(completed) == [5, 1]

    paged = await habits_crud.get_completions(
        session, seeded_user.id, seeded_habit.id, PaginationParams(page=2, page_size=3)
    )
    assert days(paged) == [1]


@pytest.mark.asyncio
async def test_crud_get_completions_of_foreign_habit_not_found(
    session: AsyncSession,
    other_user: User,
    seeded_habit: Habits,
) -> None:
    with pytest.raises(NotFoundError):
        await habits_crud.get_completions(session, other_user.id, seeded_habit.id, PAGE)


@pytest.mark.asyncio
async def test_crud_delete_completion_hard(
    session: AsyncSession,
    seeded_user: User,
    seeded_completion: HabitCompletions,
) -> None:
    with count_commits() as commits:
        await habits_crud.delete_completion(session, seeded_user.id, seeded_completion.id)
    await session.commit()

    assert await session.get(HabitCompletions, seeded_completion.id) is None
    assert commits.count == 0  # CRUD only flushes

    with pytest.raises(NotFoundError):
        await habits_crud.delete_completion(session, seeded_user.id, seeded_completion.id)


@pytest.mark.asyncio
async def test_crud_delete_completion_of_other_user_not_found(
    session: AsyncSession,
    other_user: User,
    seeded_completion: HabitCompletions,
) -> None:
    with count_commits() as commits, pytest.raises(NotFoundError):
        await habits_crud.delete_completion(session, other_user.id, seeded_completion.id)
    assert commits.count == 0
    assert await session.get(HabitCompletions, seeded_completion.id) is seeded_completion


@pytest.mark.asyncio
async def test_get_completion_or_404_hidden_when_habit_soft_deleted(
    session: AsyncSession,
    seeded_user: User,
    seeded_habit: Habits,
    seeded_completion: HabitCompletions,
) -> None:
    await habits_crud.delete_habit(session, seeded_user.id, seeded_habit.id)
    await session.commit()
    with pytest.raises(NotFoundError) as exc_info:
        await habits_crud.get_completion_or_404(session, seeded_completion.id, seeded_user.id)
    assert exc_info.value.status_code == 404
