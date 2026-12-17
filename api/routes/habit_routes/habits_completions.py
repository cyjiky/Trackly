from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query, status

from api.crud import HabitCRUD as crud
from api.dependencies import CurrentUserId, SessionDependency
from api.dtos import (
    HabitCompletionCreateDTO,
    HabitCompletionResponseDTO,
    HabitCompletionStatus,
)
from api.pagination import PaginationDependency
from api.path_params import IdPath

router = APIRouter()


@router.get(
    "/{habit_id}/completion",
    response_model=list[HabitCompletionResponseDTO],
)
async def get_completions(
    session: SessionDependency,
    user_id: CurrentUserId,
    habit_id: IdPath,
    pagination: PaginationDependency,
    date_from: date | None = None,
    date_to: date | None = None,
    completion_status: Annotated[
        HabitCompletionStatus | None, Query(alias="status")
    ] = None,
):
    return await crud.get_completions(
        session,
        user_id,
        habit_id,
        pagination,
        date_from,
        date_to,
        completion_status,
    )


@router.post(
    "/completion",
    response_model=HabitCompletionResponseDTO,
    status_code=status.HTTP_201_CREATED,
)
async def complete_habit(
    session: SessionDependency,
    user_id: CurrentUserId,
    completion: HabitCompletionCreateDTO,
):
    return await crud.create_completion(session, user_id, completion)


@router.delete(
    "/completion/{completion_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def incomplete_habit(
    session: SessionDependency,
    user_id: CurrentUserId,
    completion_id: IdPath,
):
    """Hard delete."""
    await crud.delete_completion(session, user_id, completion_id)
