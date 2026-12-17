from pydantic import BaseModel


class TokenInfo(BaseModel):
    access_token: str
    token_type: str


__all__ = (
    "TokenInfo",
)
