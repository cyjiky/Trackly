from typing import Sequence

from fastapi import HTTPException, status
from sqlalchemy import Row, RowMapping, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from core.models import HabitCompletions, Habits


class OlapCRUD:
    # ---------- Helpers ----------

    @staticmethod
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
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="The workspace does not exist",
            )

    # ---------- Queries ----------

    @staticmethod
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

    @staticmethod
    async def user_task_load_over_workspace(
        session: AsyncSession, workspace_id: int, user_id: int
    ) -> Sequence[RowMapping]:
        await OlapCRUD.ensure_workspace_member_or_404(session, workspace_id, user_id)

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
