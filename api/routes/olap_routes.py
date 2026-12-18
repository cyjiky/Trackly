from fastapi import APIRouter

from api.crud import olap as crud
from api.dependencies import CurrentUserId, SessionDependency
from api.dtos import (
    ActiveWorkspaceMemberWithoutTasksDTO, #
    HabitStatusDistributionDTO, #
    OverdueTasksByAssigneeDTO, #
    UserTaskLoadOverWorkspaceDTO, # 
    WorkspaceMembersAndTasksCountDTO, #
    WorkspaceTaskStatusDistributionDTO,
)

router = APIRouter(tags=["OLAP"])


@router.get(
    "/habitCompletionsStatusDistribution",
    response_model=list[HabitStatusDistributionDTO],
)
async def habit_completions_status_distribution(
    session: SessionDependency, user_id: CurrentUserId
):
    results = await crud.habit_completions_status_distribution(session, user_id)
    return [HabitStatusDistributionDTO.model_validate(result) for result in results]


@router.get(
    "/userTaskLoadOverWorkspace",
    response_model=list[UserTaskLoadOverWorkspaceDTO],
)
async def user_task_load_over_workspace(
    session: SessionDependency, workspace_id: int, user_id: CurrentUserId
):
    results = await crud.user_task_load_over_workspace(session, workspace_id, user_id)
    return [UserTaskLoadOverWorkspaceDTO.model_validate(result) for result in results]


@router.get(
    "/workspaceTaskStatusDistribution",
    response_model=list[WorkspaceTaskStatusDistributionDTO],
)
async def workspace_task_status_distribution(
    session: SessionDependency, workspace_id: int, user_id: CurrentUserId
):
    results = await crud.workspace_task_status_distribution(
        session, workspace_id, user_id
    )
    return [
        WorkspaceTaskStatusDistributionDTO.model_validate(result)
        for result in results
    ]


@router.get(
    "/overdueTasksByAssignee",
    response_model=list[OverdueTasksByAssigneeDTO],
)
async def overdue_tasks_by_assignee(
    session: SessionDependency, workspace_id: int, user_id: CurrentUserId
):
    results = await crud.overdue_tasks_by_assignee(session, workspace_id, user_id)
    return [OverdueTasksByAssigneeDTO.model_validate(result) for result in results]


@router.get(
    "/workspaceMembersAndTasksCount",
    response_model=list[WorkspaceMembersAndTasksCountDTO],
)
async def workspace_members_and_tasks_count(
    session: SessionDependency, _: CurrentUserId
):
    results = await crud.workspace_members_and_tasks_count(session)
    return [
        WorkspaceMembersAndTasksCountDTO.model_validate(result)
        for result in results
    ]


@router.get(
    "/activeWorkspaceMembersWithoutTasks",
    response_model=list[ActiveWorkspaceMemberWithoutTasksDTO],
)
async def active_workspace_members_without_tasks(
    session: SessionDependency, _: CurrentUserId
):
    results = await crud.active_workspace_members_without_tasks(session)
    return [
        ActiveWorkspaceMemberWithoutTasksDTO.model_validate(result)
        for result in results
    ]


__all__ = [
    "router",
]
