from typing import Sequence 
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.models import User

class UserCRUD:
    async def get_all_users(session: AsyncSession) -> Sequence[User]:
        stmt = select(User).order_by(User.id)
        res = await session.scalars(stmt)
        return res.all()