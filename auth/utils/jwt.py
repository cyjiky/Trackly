from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, TypedDict

import jwt

from core.config import settings
from ..token_dto import TokenInfo

BEARER_SCHEME = "Bearer"


class JWTPayload(TypedDict):
    sub: str  # user id; PyJWT requires "sub" to be a string
    email: str
    iat: int
    exp: int


def encode_jwt(
    payload: dict[str, Any] | JWTPayload,
    private_key: str | None = None,
    algorithm: str | None = None,
) -> str:
    key = private_key or settings.auth_jwt.private_key_path.read_text(encoding="utf-8")
    alg = algorithm or settings.auth_jwt.algorithm
    return jwt.encode(
        payload,
        key,
        algorithm=alg,
    )


def decode_jwt(
    token: str | bytes,
    public_key: str | None = None,
    algorithm: str | None = None,
    options: dict[str, Any] | None = None,
) -> dict[str, Any]:
    key = public_key or settings.auth_jwt.public_key_path.read_text(encoding="utf-8")
    alg = algorithm or settings.auth_jwt.algorithm
    return jwt.decode(
        token,
        key,
        algorithms=[alg],
        options=options,
    )


def issue_jwt(user_id: int, email: str) -> TokenInfo | None:
    now = datetime.now(timezone.utc)
    payload: JWTPayload = {
        "sub": str(user_id),
        "email": str(email),
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=settings.auth_jwt.ttl_minutes)).timestamp()),
    }
    token = encode_jwt(payload)
    return TokenInfo(
        access_token=token,
        token_type=BEARER_SCHEME,
    )


def strip_bearer(authorization: str) -> str:
    """Return the token from an Authorization header value: "Bearer <token>".

    The scheme is matched case-insensitively (RFC 7235).
    Raises ValueError if the header is not a Bearer credential.
    """
    scheme, _, token = authorization.strip().partition(" ")
    token = token.strip()
    if scheme.lower() != BEARER_SCHEME.lower() or not token:
        raise ValueError("JWT: expected 'Bearer <token>' authorization")
    return token


def extract_jwt(token: str) -> JWTPayload:
    """Decode and fully verify a token (signature, expiry, required claims).

    Raises ValueError if the token is invalid or expired.
    """
    try:
        return decode_jwt(
            token,
            options={"require": ["sub", "iat", "exp"]},
        )
    except jwt.ExpiredSignatureError as e:
        raise ValueError("JWT: token has expired") from e
    except jwt.InvalidTokenError as e:
        raise ValueError("JWT: invalid token") from e


def extract_user_id(authorization: str) -> int:
    """Verify a "Bearer <token>" header value and return the token's user id."""
    payload = extract_jwt(strip_bearer(authorization))
    try:
        return int(payload["sub"])
    except ValueError as e:
        raise ValueError("JWT: malformed subject claim") from e


def check_jwt_validity(authorization: str) -> bool:
    """Same check as extract_user_id, as a bool instead of raising."""
    try:
        extract_user_id(authorization)
    except ValueError:
        return False
    return True


__all__ = (
    "BEARER_SCHEME",
    "JWTPayload",
    "encode_jwt",
    "decode_jwt",
    "issue_jwt",
    "strip_bearer",
    "extract_jwt",
    "extract_user_id",
    "check_jwt_validity",
)
