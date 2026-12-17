from datetime import datetime, timedelta, timezone
from typing import TypedDict

import jwt

from core.config import settings

BEARER_SCHEME = "Bearer"


class JWTPayload(TypedDict):
    sub: str  # user id; PyJWT requires "sub" to be a string
    iat: int
    exp: int


def issue_jwt(user_id: int) -> str:
    now = datetime.now(timezone.utc)
    payload: JWTPayload = {
        "sub": str(user_id),
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=settings.jwt.ttl_minutes)).timestamp()),
    }
    return jwt.encode(payload, settings.jwt.secret, algorithm=settings.jwt.algorithm)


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
        return jwt.decode(
            token,
            settings.jwt.secret,
            algorithms=[settings.jwt.algorithm],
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
