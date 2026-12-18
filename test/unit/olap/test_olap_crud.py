from datetime import date

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from api.crud import olap as olap_crud
from core.exceptions import NotFoundError
from core.models import Habits, User, Workspace
from conftest import (
    seed_habit,
    seed_habit_completion,
    seed_task,
    seed_task_load_scenario,
    seed_workspace,
    seed_workspace_member,
)

# ---------- habit_completions_status_distribution ----------


@pytest.mark.asyncio
async def test_crud_status_distribution_empty(
    session: AsyncSession,
    seeded_user: User,
) -> None:
    assert await olap_crud.habit_completions_status_distribution(session, seeded_user.id) == []


@pytest.mark.asyncio
async def test_crud_status_distribution_counts_per_status(
    session: AsyncSession,
    seeded_user: User,
    other_user: User,
    seeded_habit: Habits,
) -> None:
    second_habit = await seed_habit(session, creator_id=seeded_user.id, name="Read")
    foreign_habit = await seed_habit(session, creator_id=other_user.id, name="Foreign")

    for day in (1, 2, 3):
        await seed_habit_completion(
            session, habit_id=seeded_habit.id, completed_on=date(2026, 12, day)
        )
    await seed_habit_completion(
        session, habit_id=second_habit.id, completed_on=date(2026, 12, 1)
    )
    await seed_habit_completion(
        session, habit_id=seeded_habit.id, completed_on=date(2026, 12, 4), status="SKIPPED"
    )
    await seed_habit_completion(
        session, habit_id=second_habit.id, completed_on=date(2026, 12, 2), status="MISSED"
    )
    await seed_habit_completion(
        session, habit_id=second_habit.id, completed_on=date(2026, 12, 3), status="MISSED"
    )
    # Another user's completions must not be counted
    await seed_habit_completion(
        session, habit_id=foreign_habit.id, completed_on=date(2026, 12, 1)
    )
    await seed_habit_completion(
        session,
        habit_id=foreign_habit.id,
        completed_on=date(2026, 12, 2),
        status="PARTIALLY_COMPLETED",
    )

    rows = await olap_crud.habit_completions_status_distribution(session, seeded_user.id)

    # Statuses with no completions are absent, not zero
    assert {row.completion_status: row.completions for row in rows} == {
        "COMPLETED": 4,
        "SKIPPED": 1,
        "MISSED": 2,
    }


@pytest.mark.asyncio
async def test_crud_status_distribution_for_other_user(
    session: AsyncSession,
    seeded_habit: Habits,
    other_user: User,
) -> None:
    await seed_habit_completion(session, habit_id=seeded_habit.id)
    assert await olap_crud.habit_completions_status_distribution(session, other_user.id) == []


# ---------- ensure_workspace_member_or_404 ----------


@pytest.mark.asyncio
async def test_ensure_workspace_member_owner_ok(
    session: AsyncSession,
    seeded_user: User,
    seeded_workspace: Workspace,
) -> None:
    # seed_workspace stores the owner as a member with role OWNER; does not raise
    await olap_crud.ensure_workspace_member_or_404(session, seeded_workspace.id, seeded_user.id)


@pytest.mark.asyncio
async def test_ensure_workspace_member_regular_member_ok(
    session: AsyncSession,
    other_user: User,
    seeded_workspace: Workspace,
) -> None:
    await seed_workspace_member(
        session, workspace_id=seeded_workspace.id, user_id=other_user.id
    )
    await olap_crud.ensure_workspace_member_or_404(session, seeded_workspace.id, other_user.id)


@pytest.mark.asyncio
async def test_ensure_workspace_member_archived_member_allowed(
    session: AsyncSession,
    other_user: User,
    seeded_workspace: Workspace,
) -> None:
    await seed_workspace_member(
        session, workspace_id=seeded_workspace.id, user_id=other_user.id, status="ARCHIVED"
    )
    await olap_crud.ensure_workspace_member_or_404(session, seeded_workspace.id, other_user.id)


@pytest.mark.asyncio
async def test_ensure_workspace_member_not_member(
    session: AsyncSession,
    other_user: User,
    seeded_workspace: Workspace,
) -> None:
    with pytest.raises(NotFoundError) as exc_info:
        await olap_crud.ensure_workspace_member_or_404(
            session, seeded_workspace.id, other_user.id
        )
    assert exc_info.value.status_code == 404


@pytest.mark.asyncio
async def test_ensure_workspace_member_missing_workspace(
    session: AsyncSession,
    seeded_user: User,
) -> None:
    with pytest.raises(NotFoundError):
        await olap_crud.ensure_workspace_member_or_404(session, 9999, seeded_user.id)


@pytest.mark.asyncio
@pytest.mark.xfail(
    raises=IntegrityError,
    strict=True,
    reason=(
        "WorkspaceMembers has two CHECK constraints on status; together they only "
        "allow ACTIVE and ARCHIVED, so a DEACTIVATED member cannot be stored. "
        "Remove this marker once the model's constraints are fixed."
    ),
)
async def test_ensure_workspace_member_deactivated_not_found(
    session: AsyncSession,
    other_user: User,
    seeded_workspace: Workspace,
) -> None:
    await seed_workspace_member(
        session, workspace_id=seeded_workspace.id, user_id=other_user.id, status="DEACTIVATED"
    )
    with pytest.raises(NotFoundError):
        await olap_crud.ensure_workspace_member_or_404(
            session, seeded_workspace.id, other_user.id
        )


# ---------- user_task_load_over_workspace ----------


@pytest.mark.asyncio
async def test_crud_task_load_over_workspace(
    session: AsyncSession,
    seeded_user: User,
    other_user: User,
) -> None:
    workspace, archived = await seed_task_load_scenario(
        session, owner=seeded_user, member=other_user
    )

    rows = await olap_crud.user_task_load_over_workspace(session, workspace.id, seeded_user.id)
    by_email = {row["email"]: row for row in rows}

    assert set(by_email) == {seeded_user.email, other_user.email, archived.email}

    avg = 4 / 3
    expected = {
        seeded_user.email: (seeded_user.name, 3, 2),
        other_user.email: (other_user.name, 1, 2),
        archived.email: (None, 0, 1),
    }
    for email, (name, assigned, created) in expected.items():
        row = by_email[email]
        assert row["name"] == name
        assert row["assigned_tasks"] == assigned
        assert row["created_tasks"] == created
        assert float(row["average_assigned_tasks"]) == pytest.approx(avg)
        assert float(row["deviation_from_avg_tasks_assigned"]) == pytest.approx(
            abs(assigned - avg)
        )


@pytest.mark.asyncio
async def test_crud_task_load_same_result_for_any_member(
    session: AsyncSession,
    seeded_user: User,
    other_user: User,
) -> None:
    workspace, _ = await seed_task_load_scenario(session, owner=seeded_user, member=other_user)

    as_owner = await olap_crud.user_task_load_over_workspace(
        session, workspace.id, seeded_user.id
    )
    as_member = await olap_crud.user_task_load_over_workspace(
        session, workspace.id, other_user.id
    )

    def normalize(rows) -> list[tuple]:
        return sorted((r["email"], r["assigned_tasks"], r["created_tasks"]) for r in rows)

    assert normalize(as_owner) == normalize(as_member)


@pytest.mark.asyncio
async def test_crud_task_load_members_without_tasks(
    session: AsyncSession,
    seeded_user: User,
    other_user: User,
    seeded_workspace: Workspace,
) -> None:
    # seeded_user is already a member: the owner
    await seed_workspace_member(session, workspace_id=seeded_workspace.id, user_id=other_user.id)

    rows = await olap_crud.user_task_load_over_workspace(
        session, seeded_workspace.id, seeded_user.id
    )

    assert len(rows) == 2
    for row in rows:
        assert row["assigned_tasks"] == 0
        assert row["created_tasks"] == 0
        assert float(row["average_assigned_tasks"]) == 0
        assert float(row["deviation_from_avg_tasks_assigned"]) == 0


@pytest.mark.asyncio
async def test_crud_task_load_ignores_tasks_of_non_members(
    session: AsyncSession,
    seeded_user: User,
    other_user: User,
    seeded_workspace: Workspace,
) -> None:
    # Only the owner (seeded_user) is a member. other_user is not a member: their task in the workspace adds no row
    await seed_task(
        session,
        creator_id=other_user.id,
        assignee_id=other_user.id,
        workspace_id=seeded_workspace.id,
    )
    await seed_task(
        session,
        creator_id=other_user.id,
        assignee_id=seeded_user.id,
        workspace_id=seeded_workspace.id,
    )

    rows = await olap_crud.user_task_load_over_workspace(
        session, seeded_workspace.id, seeded_user.id
    )

    assert len(rows) == 1
    assert rows[0]["email"] == seeded_user.email
    assert rows[0]["assigned_tasks"] == 1
    assert rows[0]["created_tasks"] == 0


@pytest.mark.asyncio
async def test_crud_task_load_not_member_not_found(
    session: AsyncSession,
    seeded_user: User,
    other_user: User,
) -> None:
    await seed_task_load_scenario(session, owner=seeded_user, member=other_user)
    outsider_ws = await seed_workspace(session, owner_id=other_user.id, name="Outsider WS")

    with pytest.raises(NotFoundError):
        await olap_crud.user_task_load_over_workspace(session, outsider_ws.id, seeded_user.id)
    with pytest.raises(NotFoundError):
        await olap_crud.user_task_load_over_workspace(session, 9999, seeded_user.id)
