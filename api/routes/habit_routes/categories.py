from fastapi import APIRouter, status

from api.crud import HabitCRUD as crud
from api.dependencies import CurrentUserId, SessionDependency
from api.dtos import (
    HabitCategoryCreateDTO,
    HabitCategoryResponseDTO,
    HabitCategoryUpdateDTO,
)
from api.pagination import PaginationDependency
from api.path_params import IdPath

router = APIRouter()


@router.get("", response_model=list[HabitCategoryResponseDTO])
async def get_categories(
    session: SessionDependency,
    user_id: CurrentUserId,
    pagination: PaginationDependency,
):
    return await crud.get_categories(session, user_id, pagination)


@router.post(
    "",
    response_model=HabitCategoryResponseDTO,
    status_code=status.HTTP_201_CREATED,
)
async def create_category(
    session: SessionDependency,
    user_id: CurrentUserId,
    category: HabitCategoryCreateDTO,
):
    return await crud.create_category(session, user_id, category)


@router.patch("/{category_id}", response_model=HabitCategoryResponseDTO)
async def update_category(
    session: SessionDependency,
    user_id: CurrentUserId,
    category_id: IdPath,
    category: HabitCategoryUpdateDTO,
):
    return await crud.update_category(session, user_id, category_id, category)


@router.delete("/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_category(
    session: SessionDependency,
    user_id: CurrentUserId,
    category_id: IdPath,
):
    """Soft delete the category and detach it from its habits."""
    await crud.delete_category(session, user_id, category_id)
