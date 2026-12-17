from typing import Sequence
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from auth.utils.password import hash_password, validate_password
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
    password = data.pop("password_hash")
    user = User(**data, password_hash=hash_password(password))
    session.add(user)
    await session.commit()
    await session.refresh(user)
    return user


async def get_user(
    session: AsyncSession,
    user_id: int,
) -> User | None:
    return await session.get(User, user_id)


async def get_user_by_email(
    session: AsyncSession,
    email: str,
) -> User | None:
    stmt = select(User).where(User.email == email)
    return await session.scalar(stmt)


async def authenticate_user(
    session: AsyncSession,
    email: str,
    password: str,
) -> User | None:
    user = await get_user_by_email(session=session, email=email)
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
    password = update_data.pop("password_hash", None)
    if password is not None:
        user.password_hash = hash_password(password)
    for name, val in update_data.items():
        setattr(user, name, val)
    await session.commit()
    await session.refresh(user)
    return user

async def delete_user(
    session: AsyncSession,
    user: User,
) -> None:
    await session.delete(user)
    await session.commit()


__all__ = (
    'create_user',
    'get_user',
    'get_user_by_email',
    'authenticate_user',
    'get_all_users',
    'update_user',
    'delete_user',
)