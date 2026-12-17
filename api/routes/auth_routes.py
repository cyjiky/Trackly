from fastapi import APIRouter

from api.dependencies import CurrentAuthUser, ValidatedAuthUser
from api.dtos import TokenInfo, UserResponseDTO
from auth import issue_jwt

router = APIRouter(tags=["Auth"])


@router.post('/login', response_model=TokenInfo)
async def login(
    user: ValidatedAuthUser,
) -> TokenInfo:
    return issue_jwt(user_id=user.id, email=user.email)


@router.get('/me', response_model=UserResponseDTO)
async def get_self(
    user: CurrentAuthUser,
) -> UserResponseDTO:
    return user
