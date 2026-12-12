from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from api.dtos import (
    HabitCategoryCreateDTO,
    HabitCategoryResponseDTO,
    HabitCategoryUpdateDTO,
    HabitCompletionCreateDTO,
    HabitCompletionResponseDTO,
    HabitCompletionStatus,
    HabitCreateDTO,
    HabitResponseDTO,
    HabitStatus,
    HabitUpdateDTO,
)
from api.pagination import PaginationDependency
from core.models import db_helper

habit_router = APIRouter()

SessionDependency = Annotated[AsyncSession, Depends(db_helper.session_getter)]
HabitId = Annotated[int, Path(ge=1)]
CompletionId = Annotated[int, Path(ge=1)]
CategoryId = Annotated[int, Path(ge=1)]


# ---------- Categories ----------

@habit_router.get("/category", response_model=list[HabitCategoryResponseDTO])
async def get_category(
    session: SessionDependency,
    # TODO: replace with the authenticated user once auth exists
    user_id: Annotated[int, Query(ge=1)],
    pagination: PaginationDependency,
    include_deleted: bool = False,
):
    pass


@habit_router.post(
    "/category",
    response_model=HabitCategoryResponseDTO,
    status_code=status.HTTP_201_CREATED,
)
async def create_category(
    session: SessionDependency,
    category: HabitCategoryCreateDTO,
):
    pass


@habit_router.patch("/category/{category_id}", response_model=HabitCategoryResponseDTO)
async def update_category(
    session: SessionDependency,
    category_id: CategoryId,
    category: HabitCategoryUpdateDTO,
):
    pass


@habit_router.delete("/category/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_category(
    session: SessionDependency,
    category_id: CategoryId,
):
    """UPDATE HABITS SUBJECTED BY TARGETED CATEGORY"""
    pass


# ---------- Habits ----------

@habit_router.get("/", response_model=list[HabitResponseDTO])
async def get_habits(
    session: SessionDependency,
    # TODO: replace with the authenticated user once auth exists
    creator_id: Annotated[int, Query(ge=1)],
    pagination: PaginationDependency,
    habit_status: Annotated[HabitStatus | None, Query(alias="status")] = None,
    category_id: Annotated[int | None, Query(ge=1)] = None,
    include_deleted: bool = False,
):
    pass


@habit_router.get("/{habit_id}", response_model=HabitResponseDTO)
async def get_habit(
    session: SessionDependency,
    habit_id: HabitId,
):
    pass


@habit_router.post(
    "/",
    response_model=HabitResponseDTO,
    status_code=status.HTTP_201_CREATED,
)
async def create_habit(
    session: SessionDependency,
    habit: HabitCreateDTO,
):
    pass


@habit_router.patch("/{habit_id}", response_model=HabitResponseDTO)
async def update_habits(
    session: SessionDependency,
    habit_id: HabitId,
    habit: HabitUpdateDTO,
):
    pass


@habit_router.delete("/{habit_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_habits(
    session: SessionDependency,
    habit_id: HabitId,
):
    """SOFT DELETE!"""
    pass


# ---------- Completions ----------

@habit_router.get(
    "/{habit_id}/completion",
    response_model=list[HabitCompletionResponseDTO],
)
async def get_completions(
    session: SessionDependency,
    habit_id: HabitId,
    pagination: PaginationDependency,
    date_from: date | None = None,
    date_to: date | None = None,
    completion_status: Annotated[
        HabitCompletionStatus | None, Query(alias="status")
    ] = None,
):
    pass


@habit_router.post(
    "/completion",
    response_model=HabitCompletionResponseDTO,
    status_code=status.HTTP_201_CREATED,
)
async def complete_habit(
    session: SessionDependency,
    completion: HabitCompletionCreateDTO,
):
    pass


@habit_router.delete(
    "/completion/{completion_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def incomplete_habit(
    session: SessionDependency,
    completion_id: CompletionId,
):
    """HARD DELETE, UPDATE STATUS"""
    pass


__all__ = [
    "habit_router"
]
