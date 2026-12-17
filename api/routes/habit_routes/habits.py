from typing import Annotated

from fastapi import APIRouter, Query, status

from api.crud import HabitCRUD as crud
from api.dependencies import CurrentUserId, SessionDependency
from api.dtos import (
    HabitCreateDTO,
    HabitResponseDTO,
    HabitStatus,
    HabitUpdateDTO,
)
from api.pagination import PaginationDependency
from api.path_params import IdPath

router = APIRouter()


@router.get("/", response_model=list[HabitResponseDTO])
async def get_habits(
    session: SessionDependency,
    user_id: CurrentUserId,
    pagination: PaginationDependency,
    habit_status: Annotated[HabitStatus | None, Query(alias="status")] = None,
    category_id: Annotated[int | None, Query(ge=1)] = None,
):
    return await crud.get_habits(
        session, user_id, pagination, habit_status, category_id
    )


@router.get("/{habit_id}", response_model=HabitResponseDTO)
async def get_habit(
    session: SessionDependency,
    user_id: CurrentUserId,
    habit_id: IdPath,
):
    return await crud.get_habit_or_404(session, habit_id, user_id)


@router.post(
    "/",
    response_model=HabitResponseDTO,
    status_code=status.HTTP_201_CREATED,
)
async def create_habit(
    session: SessionDependency,
    user_id: CurrentUserId,
    habit: HabitCreateDTO,
):
    return await crud.create_habit(session, user_id, habit)


@router.patch("/{habit_id}", response_model=HabitResponseDTO)
async def update_habit(
    session: SessionDependency,
    user_id: CurrentUserId,
    habit_id: IdPath,
    habit: HabitUpdateDTO,
):
    return await crud.update_habit(session, user_id, habit_id, habit)


@router.delete("/{habit_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_habit(
    session: SessionDependency,
    user_id: CurrentUserId,
    habit_id: IdPath,
):
    await crud.delete_habit(session, user_id, habit_id)
