from fastapi import APIRouter

from api.crud import OlapCRUD as crud
from api.dependencies import CurrentUserId, SessionDependency
from api.dtos import HabitStatusDistributionDTO, UserTaskLoadOverWorkspaceDTO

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


__all__ = [
    "router",
]
