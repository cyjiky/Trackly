from fastapi import APIRouter, HTTPException, status
from sqlalchemy import func, select, text

from api.dependencies import CurrentUserId, SessionDependency
from api.dtos import HabitStatusDistributionDTO, UserTaskLoadOverWorkspaceDTO
from core.models import HabitCompletions, Habits

olap_router = APIRouter()


@olap_router.get(
    "/habitCompletionsStatusDistribution",
    response_model=list[HabitStatusDistributionDTO],
)
async def habit_completions_status_distribution(
    session: SessionDependency, user_id: CurrentUserId
):
    query = (
        select(
            HabitCompletions.status.label("completion_status"),
            func.count().label("completions"),
        )
        .join(Habits, Habits.id == HabitCompletions.habit_id)
        .where(Habits.creator_id == user_id)
        .group_by(HabitCompletions.status)
    )

    results = (await session.execute(query)).all()
    return [HabitStatusDistributionDTO.model_validate(result) for result in results]


@olap_router.get(
    "/userTaskLoadOverWorkspace",
    response_model=list[UserTaskLoadOverWorkspaceDTO],
)
async def user_task_load_over_workspace(
    session: SessionDependency, workspace_id: int, user_id: CurrentUserId
):
    # WorkspaceMembers ORM model has no columns yet, so the membership check is raw SQL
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

    results = (await session.execute(query, {"workspace_id": workspace_id})).mappings().all()
    return [UserTaskLoadOverWorkspaceDTO.model_validate(result) for result in results]


__all__ = [
    "olap_router",
]
