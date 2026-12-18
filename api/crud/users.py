from typing import Sequence
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from auth.utils.password import hash_password, validate_password
from core.exceptions import NotFoundError
from core.models import User
from api.dtos import (
    UserCreateDTO,
    UserUpdateDTO,
)


async def create_user(
    session: AsyncSession,
    user_in: UserCreateDTO,
) -> User:
    data = user_in.model_dump()
    password = data.pop("password")
    user = User(**data, password_hash=hash_password(password))
    session.add(user)
    await session.flush()
    await session.refresh(user)
    return user


async def get_user(
    session: AsyncSession,
    user_id: int,
) -> User | None:
    return await session.get(User, user_id)


async def get_user_or_404(
    session: AsyncSession,
    user_id: int,
) -> User:
    user = await get_user(session, user_id)
    if user is None:
        raise NotFoundError(resource_id=user_id, resource="User")
    return user


async def get_user_by_email(
    session: AsyncSession,
    email: str,
) -> User | None:
    stmt = select(User).where(User.email == email)
    return await session.scalar(stmt)


async def get_user_by_nickname(
    session: AsyncSession,
    nickname: str,
) -> User | None:
    stmt = select(User).where(User.nickname == nickname)
    return await session.scalar(stmt)


async def authenticate_user(
    session: AsyncSession,
    username: str,
    password: str,
) -> User | None:
    stmt = select(User).where(
        or_(User.email == username, User.nickname == username)
    )
    user = await session.scalar(stmt)
    if user is None:
        return None
    if not validate_password(password, user.password_hash):
        return None
    return user


async def get_all_users(
    session: AsyncSession,
) -> Sequence[User]:
    stmt = select(User).order_by(User.id)
    res = await session.scalars(stmt)
    return res.all()


async def update_user(
    session: AsyncSession,
    user: User,
    user_update: UserUpdateDTO,
    partial: bool = False,
) -> User:
    update_data = user_update.model_dump(exclude_unset=partial)
    if not update_data:
        return user
    password = update_data.pop("password", None)
    if password is not None:
        user.password_hash = hash_password(password)
    for name, val in update_data.items():
        setattr(user, name, val)
    await session.flush()
    await session.refresh(user)
    return user

async def delete_user(
    session: AsyncSession,
    user: User,
) -> None:
    await session.delete(user)
    await session.flush()


__all__ = (
    'create_user',
    'get_user',
    'get_user_or_404',
    'get_user_by_email',
    'get_user_by_nickname',
    'authenticate_user',
    'get_all_users',
    'update_user',
    'delete_user',
)