from fastapi import APIRouter, status

from api.dependencies import (
    CurrentUserId,
    SessionDependency,
    UserById,
)
from api.crud import users as users_crud
from api.dtos import (
    UserCreateDTO,
    UserResponseDTO,
    UserUpdateDTO,
)

router = APIRouter(tags=["Users"])

@router.post(
    '/',
    response_model=UserResponseDTO,
    status_code=status.HTTP_201_CREATED,
)
async def create_user(
    session: SessionDependency,
    user_in: UserCreateDTO,
) -> UserResponseDTO:
    return await users_crud.create_user(session=session, user_in=user_in)


@router.get(
    '/',
    response_model=list[UserResponseDTO],
)
async def get_users(
    session: SessionDependency,
    _: CurrentUserId,
) -> list[UserResponseDTO]:
    return await users_crud.get_all_users(session=session)


@router.get(
    '/{user_id}/',
    response_model=UserResponseDTO,
)
async def get_user(
    user: UserById,
    _: CurrentUserId,
) -> UserResponseDTO:
    return user


@router.patch(
    '/',
    response_model=UserResponseDTO,
)
async def update_user(
    session: SessionDependency,
    current_user_id: CurrentUserId,
    user_update: UserUpdateDTO,
) -> UserResponseDTO:
    user = await users_crud.get_user_or_404(session, user_id=current_user_id)
    return await users_crud.update_user(
        session=session,
        user=user,
        user_update=user_update,
        partial=True,
    )


@router.delete(
    '/',
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_user(
    session: SessionDependency,
    current_user_id: CurrentUserId,
) -> None:
    user = await users_crud.get_user_or_404(session, user_id=current_user_id)
    await users_crud.delete_user(session=session, user=user)
