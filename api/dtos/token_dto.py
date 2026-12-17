from pydantic import BaseModel, EmailStr

from auth.token_dto import TokenInfo

class LoginDTO(BaseModel):
    email: EmailStr
    password: str

__all__ = (
    "TokenInfo",
    'LoginDTO'
)
