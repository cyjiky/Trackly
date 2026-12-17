from fastapi import APIRouter, HTTPException, status

from api.crud import users as users_crud
from api.dependencies import CurrentUserId, SessionDependency, raise_not_found
from api.dtos import UserResponseDTO, TokenInfo, LoginDTO
from auth import issue_jwt

router = APIRouter(tags=["Auth"])


@router.post('/login', response_model=TokenInfo)
async def login(
    session: SessionDependency,
    credentials: LoginDTO,
) -> TokenInfo:
    user = await users_crud.authenticate_user(
        session=session,
        email=credentials.email,
        password=credentials.password,
    )
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return issue_jwt(user_id=user.id, email=user.email)


@router.get('/', response_model=UserResponseDTO)
async def get_self(
    session: SessionDependency,
    user_id: CurrentUserId,
) -> UserResponseDTO:
    user = await users_crud.get_user(session=session, user_id=user_id)
    if user is None:
        raise_not_found("User", user_id)
    return user
