from pydantic import BaseModel, EmailStr, Field

from .base import BaseDTO, IdMixin, TimestampMixin

class UserBase(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=40)
    nickname: str = Field(min_length=1, max_length=256)
    phone_number: str | None = Field(default=None, min_length=1, max_length=20)
    email: EmailStr = Field(max_length=255)
    timezone: str = Field(min_length=1, max_length=32)

class UserCreateDTO(UserBase):
    password_hash: str = Field(min_length=8, max_length=255)
    timezone: str = Field(default="Etc/UTC", min_length=1, max_length=32)

class UserUpdateDTO(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=40)
    nickname: str | None = Field(default=None, min_length=1, max_length=256)
    phone_number: str | None = Field(default=None, min_length=1, max_length=20)
    email: EmailStr | None = Field(default=None, max_length=255)
    timezone: str | None = Field(default=None, min_length=1, max_length=32)
    password_hash: str | None = Field(default=None, min_length=8, max_length=255)

class UserResponseDTO(UserBase, IdMixin, TimestampMixin, BaseDTO):
    pass
