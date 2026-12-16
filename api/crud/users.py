from typing import Sequence, Union
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.models import User
from api.dtos import (
    UserCreateDTO,
    UserUpdateDTO
)


async def get_all_users(
    session: AsyncSession
) -> Sequence[User]:
    stmt = select(User).order_by(User.id)
    res = await session.scalars(stmt)
    return res.all()

async def get_user(
    session: AsyncSession,
    user_id: int
) -> Union[User, None]:
    return await session.get(User, user_id)

async def create_user(
    session: AsyncSession,
    user_in: UserCreateDTO,
) -> User:
    user = User(**user_in.model_dump())
    session.add(user)
    await session.commit()
    await session.refresh(user)
    return user

# TODO -> update
async def update_user( 
    session: AsyncSession,
    user: User,
    user_update: UserUpdateDTO,
    partial: bool = False,
) -> User:
    for n, val in user_update.model_dump(
        exclude_unset=partial
    ).items():
        setattr(user, n, val)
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
    'get_all_users', 
    'get_user',
    'create_user', 
    'update_user', 
    'delete_user'
)