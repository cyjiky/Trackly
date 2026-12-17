from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from jwt.exceptions import InvalidTokenError
from sqlalchemy.ext.asyncio import AsyncSession

from api.path_params import IdPath
from auth.utils import jwt_utils as auth_utils
from core.config import settings
from core.exceptions import NotFoundError
from core.models import User, Task, TaskCategory, db_helper
from .crud import (
    users as users_crud,
    tasks as tasks_crud,
    tasks_category as tasks_category_crud,
)

oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl=f"{settings.api.prefix}{settings.api.auth}/login",
)

SessionDependency = Annotated[AsyncSession, Depends(db_helper.session_getter)]


def raise_not_found(name: str, obj: int | str) -> None:
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"{name} with id={obj} not found",
    )


def raise_forbidden(detail: str = "Not enough permissions") -> None:
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail=detail,
    )


async def validate_auth_user(
    session: SessionDependency,
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
) -> User:
    user = await users_crud.authenticate_user(
        session=session,
        username=form_data.username,
        password=form_data.password,
    )
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def get_current_token_payload(
    token: Annotated[str, Depends(oauth2_scheme)],
) -> dict:
    try:
        payload = auth_utils.decode_jwt(
            token=token,
            options={"require": ["sub", "iat", "exp"]},
        )
    except InvalidTokenError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": 'Bearer error="invalid_token"'},
        ) from e
    return payload


async def get_current_auth_user(
    session: SessionDependency,
    payload: Annotated[dict, Depends(get_current_token_payload)],
) -> User:
    sub: str | None = payload.get("sub")
    if sub is not None and sub.isdigit():
        if user := await users_crud.get_user(session=session, user_id=int(sub)):
            return user
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Token invalid (user not found)",
        headers={"WWW-Authenticate": 'Bearer error="invalid_token"'},
    )


def get_current_user_id(
    user: Annotated[User, Depends(get_current_auth_user)],
) -> int:
    return user.id


async def user_by_id(
    user_id: IdPath,
    session: SessionDependency,
) -> User:
    user = await users_crud.get_user(session=session, user_id=user_id)
    if user is not None:
        return user
    raise NotFoundError(resource_id=user_id, resource="User")


async def task_by_id(
    task_id: IdPath,
    session: SessionDependency,
) -> Task:
    task = await tasks_crud.get_task(session=session, task_id=task_id)
    if task is not None:
        return task
    raise NotFoundError(resource_id=task_id, resource="Task")


async def task_category_by_id(
    category_id: IdPath,
    session: SessionDependency,
) -> TaskCategory:
    category = await tasks_category_crud.get_task_category(
        session=session,
        task_category_id=category_id,
    )
    if category is not None:
        return category
    raise NotFoundError(resource_id=category_id, resource="TaskCategory")


ValidatedAuthUser = Annotated[User, Depends(validate_auth_user)]
CurrentTokenPayload = Annotated[dict, Depends(get_current_token_payload)]
CurrentAuthUser = Annotated[User, Depends(get_current_auth_user)]
CurrentUserId = Annotated[int, Depends(get_current_user_id)]
UserById = Annotated[User, Depends(user_by_id)]
TaskById = Annotated[Task, Depends(task_by_id)]
TaskCategoryById = Annotated[TaskCategory, Depends(task_category_by_id)]

__all__ = (
    "oauth2_scheme",
    "SessionDependency",
    "ValidatedAuthUser",
    "CurrentTokenPayload",
    "CurrentAuthUser",
    "CurrentUserId",
    "UserById",
    "validate_auth_user",
    "get_current_token_payload",
    "get_current_auth_user",
    "get_current_user_id",
    "user_by_id",
    "TaskById",
    "task_by_id",
    "raise_not_found",
    "raise_forbidden",
    "task_category_by_id",
    "TaskCategoryById",
)
