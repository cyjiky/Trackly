from typing import Sequence

from sqlalchemy import Row, RowMapping, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from core.exceptions import NotFoundError
from core.models import HabitCompletions, Habits, Task, User
from utils import utc_now


# ---------- Helpers ----------

async def ensure_workspace_member_or_404(
    session: AsyncSession, workspace_id: int, user_id: int
) -> None:
    is_member = (await session.execute(
        text("""
        SELECT 1
        FROM workspace_members
        WHERE workspace_id = :workspace_id
            AND user_id = :user_id
            AND status != 'DEACTIVATED'
        """),
        {"workspace_id": workspace_id, "user_id": user_id},
    )).scalar()

    if is_member is None:
        raise NotFoundError(resource_id=workspace_id, resource="Workspace")

# ---------- Queries ----------

async def habit_completions_status_distribution(
    session: AsyncSession, user_id: int
) -> Sequence[Row]:
    query = (
        select(
            HabitCompletions.status.label("completion_status"),
            func.count().label("completions"),
        )
        .join(Habits, Habits.id == HabitCompletions.habit_id)
        .where(Habits.creator_id == user_id)
        .group_by(HabitCompletions.status)
    )
    return (await session.execute(query)).all()

async def user_task_load_over_workspace(
    session: AsyncSession, workspace_id: int, user_id: int
) -> Sequence[RowMapping]:
    await ensure_workspace_member_or_404(session, workspace_id, user_id)

    query = text("""
    SELECT u.name, u.email,
        COUNT(tasks.id) assigned_tasks,
        (
            SELECT COUNT(*)
            FROM tasks created
            WHERE created.workspace_id = :workspace_id
                AND created.creator_id = workspace_members.user_id
                AND created.deleted_at IS NULL
        ) created_tasks,
        AVG(COUNT(tasks.id)) OVER () average_assigned_tasks,
        ABS(COUNT(tasks.id) - AVG(COUNT(tasks.id)) OVER ()) deviation_from_avg_tasks_assigned
    FROM workspace_members
    JOIN users u ON u.id = workspace_members.user_id
    LEFT JOIN tasks ON tasks.assignee_id = workspace_members.user_id
        AND tasks.workspace_id = :workspace_id
        AND tasks.deleted_at IS NULL
    WHERE workspace_members.workspace_id = :workspace_id
        AND workspace_members.status != 'DEACTIVATED'
    GROUP BY u.name, u.email, workspace_members.user_id;
    """)
    return (
        await session.execute(query, {"workspace_id": workspace_id})
    ).mappings().all()


async def workspace_task_status_distribution(
    session: AsyncSession, workspace_id: int, user_id: int
) -> Sequence[RowMapping]:
    await ensure_workspace_member_or_404(session, workspace_id, user_id)

    query = (
        select(
            Task.status.label("status"),
            func.count(Task.id).label("tasks"),
        )
        .where(
            Task.workspace_id == workspace_id,
            Task.deleted_at.is_(None),
        )
        .group_by(Task.status)
        .order_by(Task.status)
    )
    return (await session.execute(query)).mappings().all()


async def overdue_tasks_by_assignee(
    session: AsyncSession, workspace_id: int, user_id: int
) -> Sequence[RowMapping]:
    await ensure_workspace_member_or_404(session, workspace_id, user_id)

    query = (
        select(
            User.name.label("name"),
            User.email.label("email"),
            func.count(Task.id).label("overdue_tasks"),
        )
        .join(Task, Task.assignee_id == User.id)
        .where(
            Task.workspace_id == workspace_id,
            Task.deleted_at.is_(None),
            Task.deadline.is_not(None),
            Task.deadline < utc_now(),
            Task.status != "DONE",
        )
        .group_by(User.id, User.name, User.email)
        .order_by(User.id)
    )
    return (await session.execute(query)).mappings().all()


async def workspace_members_and_tasks_count(
    session: AsyncSession,
) -> Sequence[RowMapping]:
    query = text("""
    SELECT
        w.id,
        w.name,
        COUNT(DISTINCT u.id) AS members_count,
        COUNT(DISTINCT t.id) AS tasks_count
    FROM workspaces AS w
    LEFT JOIN workspace_members AS wm ON w.id = wm.workspace_id
    LEFT JOIN users AS u ON wm.user_id = u.id
    LEFT JOIN tasks AS t ON t.creator_id = u.id
        OR t.assignee_id = u.id
    GROUP BY w.id, w.name
    ORDER BY w.id;
    """)
    return (await session.execute(query)).mappings().all()


async def active_workspace_members_without_tasks(
    session: AsyncSession,
) -> Sequence[RowMapping]:
    query = text("""
    SELECT
        w.name AS workspace_name,
        u.nickname,
        wm.role
    FROM workspaces AS w
    JOIN workspace_members AS wm ON w.id = wm.workspace_id
    JOIN users AS u ON wm.user_id = u.id
    LEFT JOIN tasks AS t ON w.id = t.workspace_id
        AND t.assignee_id = wm.user_id
    WHERE wm.status = 'ACTIVE' AND t.id IS NULL
    ORDER BY w.name, u.nickname;
    """)
    return (await session.execute(query)).mappings().all()


__all__ = (
    'ensure_workspace_member_or_404',
    'habit_completions_status_distribution',
    'user_task_load_over_workspace',
    'workspace_task_status_distribution',
    'overdue_tasks_by_assignee',
    'workspace_members_and_tasks_count',
    'active_workspace_members_without_tasks',
)