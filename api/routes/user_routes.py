from typing import List 
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from core.models import db_helper
from ..crud import UserCRUD as crud
from api.dtos import (
    UserResponseDTO, 
    UserCreateDTO, 
    UserUpdateDTO
)

router = APIRouter(tags=["Users"])

@router.get('', response_model=List[UserResponseDTO])
async def get_users(
    session: AsyncSession = Depends(db_helper.session_getter),
):
    users = await crud.get_all_users(session=session)
    return users 