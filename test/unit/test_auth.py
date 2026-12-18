from datetime import datetime, timedelta, timezone

import httpx
from jwt.exceptions import InvalidTokenError
import pytest

from api.dependencies import get_current_token_payload
from auth import (
    TokenInfo,
    check_jwt_validity,
    decode_jwt,
    encode_jwt,
    extract_user_id,
    hash_password,
    issue_jwt,
    validate_password,
)
from core.exceptions import UnauthorizedError
from core.models import User
from conftest import AUTH_URL, USERS_URL, auth_headers
from sqlalchemy.ext.asyncio import AsyncSession

# ---------- Password hashing ----------


def test_hash_and_validate_password() -> None:
    hashed = hash_password("super_secret_123")
    assert hashed != "super_secret_123"
    assert validate_password("super_secret_123", hashed) is True
    assert validate_password("wrong_password", hashed) is False


# ---------- JWT utils ----------


def test_issue_and_decode_jwt() -> None:
    token_info = issue_jwt(user_id=42, email="user42@example.com")
    assert isinstance(token_info, TokenInfo)
    assert token_info.token_type == "Bearer"

    payload = decode_jwt(
        token_info.access_token, options={"require": ["sub", "iat", "exp"]}
    )
    assert payload["sub"] == "42"
    assert payload["email"] == "user42@example.com"
    assert payload["exp"] > payload["iat"]


def test_tampered_and_expired_jwt_rejected() -> None:
    token_info = issue_jwt(user_id=1, email="a@example.com")
    tampered = token_info.access_token + "tampered"

    with pytest.raises(InvalidTokenError):
        decode_jwt(tampered)
    with pytest.raises(UnauthorizedError) as exc_info:
        get_current_token_payload(tampered)
    assert exc_info.value.status_code == 401

    past = datetime.now(timezone.utc) - timedelta(minutes=5)
    expired = encode_jwt(
        {
            "sub": "1",
            "email": "a@example.com",
            "iat": int((past - timedelta(minutes=15)).timestamp()),
            "exp": int(past.timestamp()),
        }
    )
    with pytest.raises(UnauthorizedError) as exc_info:
        get_current_token_payload(expired)
    assert exc_info.value.status_code == 401


def test_extract_user_id_and_check_jwt_validity() -> None:
    token_info = issue_jwt(user_id=7, email="u7@example.com")
    header = f"Bearer {token_info.access_token}"

    assert extract_user_id(header) == 7
    assert check_jwt_validity(header) is True
    assert check_jwt_validity("Bearer invalid.token") is False
    assert check_jwt_validity("Basic dXNlcjpwYXNz") is False


# ---------- Auth endpoints (/api/auth/*) ----------


@pytest.mark.asyncio
@pytest.mark.parametrize("identifier_attr", ["email", "nickname"])
async def test_login_with_email_or_nickname(
    seeded_user: User,
    client_fastAPI: httpx.AsyncClient,
    identifier_attr: str,
) -> None:
    response = await client_fastAPI.post(
        f"{AUTH_URL}/login",
        data={
            "username": getattr(seeded_user, identifier_attr),
            "password": "strongpassword123",
        },
    )

    assert response.status_code == 200
    token_data = response.json()
    assert token_data["token_type"] == "Bearer"

    me = await client_fastAPI.get(
        f"{AUTH_URL}/me",
        headers={"Authorization": f"Bearer {token_data['access_token']}"},
    )
    assert me.status_code == 200
    assert me.json()["id"] == seeded_user.id


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "credentials",
    [
        {"username": "alice@example.com", "password": "wrong_password"},
        {"username": "unknown@example.com", "password": "strongpassword123"},
    ],
)
async def test_login_invalid_credentials(
    seeded_user: User,
    client_fastAPI: httpx.AsyncClient,
    credentials: dict[str, str],
) -> None:
    response = await client_fastAPI.post(f"{AUTH_URL}/login", data=credentials)
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_login_missing_form_fields(client_fastAPI: httpx.AsyncClient) -> None:
    response = await client_fastAPI.post(
        f"{AUTH_URL}/login", data={"username": "alice"}
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_get_me(
    seeded_user: User,
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    response = await client_fastAPI.get(f"{AUTH_URL}/me", headers=auth_user_headers)

    assert response.status_code == 200
    data = response.json()
    assert data["id"] == seeded_user.id
    assert data["email"] == seeded_user.email
    assert "password_hash" not in data


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("method", "url"),
    [
        ("GET", f"{AUTH_URL}/me"),
        ("GET", USERS_URL),
        ("GET", f"{USERS_URL}1/"),
        ("PATCH", USERS_URL),
        ("DELETE", USERS_URL),
    ],
)
async def test_protected_endpoints_require_valid_token(
    seeded_user: User,
    client_fastAPI: httpx.AsyncClient,
    method: str,
    url: str,
) -> None:
    assert (await client_fastAPI.request(method, url)).status_code == 401
    assert (
        await client_fastAPI.request(
            method,
            url,
            headers={"Authorization": "Bearer invalid.jwt.token"},
        )
    ).status_code == 401


@pytest.mark.asyncio
async def test_token_for_deleted_user_rejected(
    session: AsyncSession,
    seeded_user: User,
    client_fastAPI: httpx.AsyncClient,
) -> None:
    headers = auth_headers(seeded_user)
    await session.delete(seeded_user)
    await session.commit()

    response = await client_fastAPI.get(f"{AUTH_URL}/me", headers=headers)
    assert response.status_code == 401
