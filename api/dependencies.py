from typing import Annotated

from fastapi import Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from core.models import db_helper

SessionDependency = Annotated[AsyncSession, Depends(db_helper.session_getter)]


# TODO: replace with the authenticated user once auth exists
def get_current_user_id(user_id: Annotated[int, Query(ge=1)]) -> int:
    return user_id


CurrentUserId = Annotated[int, Depends(get_current_user_id)]

__all__ = (
    "SessionDependency",
    "CurrentUserId",
    "get_current_user_id",
)
