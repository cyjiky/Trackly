from typing import Any

import httpx
import pytest

from auth import validate_password
from core.models import User
from conftest import USERS_URL, count_commits
from sqlalchemy.ext.asyncio import AsyncSession

# ---------- POST /api/users/ ----------


@pytest.mark.asyncio
async def test_create_user(
    session: AsyncSession,
    client_fastAPI: httpx.AsyncClient,
) -> None:
    payload = {
        "name": "Ivan",
        "nickname": "ivan_dev",
        "phone_number": "+380990001122",
        "email": "ivan@example.com",
        "timezone": "Europe/Kyiv",
        "password": "my_secret_password",
    }

    response = await client_fastAPI.post(USERS_URL, json=payload)

    assert response.status_code == 201
    data = response.json()
    assert data["id"] == 1
    assert data["name"] == "Ivan"
    assert data["nickname"] == "ivan_dev"
    assert data["email"] == "ivan@example.com"
    assert data["timezone"] == "Europe/Kyiv"
    assert "password" not in data
    assert "password_hash" not in data

    saved = await session.get(User, data["id"])
    assert saved is not None
    assert validate_password(payload["password"], saved.password_hash) is True


@pytest.mark.asyncio
async def test_create_user_default_timezone(client_fastAPI: httpx.AsyncClient) -> None:
    response = await client_fastAPI.post(
        USERS_URL,
        json={
            "nickname": "bob_dev",
            "email": "bob@example.com",
            "password": "password1234",
        },
    )

    assert response.status_code == 201
    data = response.json()
    assert data["timezone"] == "Etc/UTC"
    assert data["name"] is None
    assert data["phone_number"] is None


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "override",
    [
        {"email": "alice@example.com", "nickname": "other_nick"},
        {"email": "other@example.com", "nickname": "alice_dev"},
    ],
)
async def test_create_user_duplicate_conflict(
    seeded_user: User,
    client_fastAPI: httpx.AsyncClient,
    override: dict[str, str],
) -> None:
    response = await client_fastAPI.post(
        USERS_URL,
        json={**override, "password": "password1234"},
    )
    assert response.status_code == 409


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "bad_payload",
    [
        {"nickname": "u1", "email": "not-an-email", "password": "password123"},
        {"nickname": "u1", "email": "u1@example.com", "password": "short"},
        {"nickname": "u1", "email": "u1@example.com", "password": "a" * 73},
        {"nickname": "", "email": "u1@example.com", "password": "password123"},
        {"email": "u1@example.com", "password": "password123"},
    ],
)
async def test_create_user_validation_bounds(
    client_fastAPI: httpx.AsyncClient,
    bad_payload: dict[str, Any],
) -> None:
    response = await client_fastAPI.post(USERS_URL, json=bad_payload)
    assert response.status_code == 422


# ---------- GET /api/users/ & GET /api/users/{user_id}/ ----------


@pytest.mark.asyncio
async def test_get_users(
    seeded_user: User,
    other_user: User,
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    response = await client_fastAPI.get(USERS_URL, headers=auth_user_headers)

    assert response.status_code == 200
    users = response.json()
    assert [u["nickname"] for u in users] == [seeded_user.nickname, other_user.nickname]
    assert all("password_hash" not in u for u in users)


@pytest.mark.asyncio
async def test_get_user_by_id(
    seeded_user: User,
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    response = await client_fastAPI.get(
        f"{USERS_URL}{seeded_user.id}/",
        headers=auth_user_headers,
    )
    assert response.status_code == 200
    assert response.json()["email"] == seeded_user.email


@pytest.mark.asyncio
async def test_get_user_by_id_not_found(
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    response = await client_fastAPI.get(f"{USERS_URL}9999/", headers=auth_user_headers)
    assert response.status_code == 404


@pytest.mark.asyncio
@pytest.mark.parametrize("bad_id", [0, -1, "abc"])
async def test_get_user_by_id_invalid_path_param(
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
    bad_id: int | str,
) -> None:
    response = await client_fastAPI.get(
        f"{USERS_URL}{bad_id}/",
        headers=auth_user_headers,
    )
    assert response.status_code == 422


# ---------- PATCH /api/users/ ----------


@pytest.mark.asyncio
async def test_update_user_partial(
    seeded_user: User,
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    with count_commits() as commits:
        response = await client_fastAPI.patch(
            USERS_URL,
            json={"name": "Alice Updated", "timezone": "UTC"},
            headers=auth_user_headers,
        )

    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "Alice Updated"
    assert data["timezone"] == "UTC"
    assert data["email"] == seeded_user.email
    assert commits.count == 1


@pytest.mark.asyncio
async def test_update_user_password_rehashes(
    session: AsyncSession,
    seeded_user: User,
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    old_hash = seeded_user.password_hash

    response = await client_fastAPI.patch(
        USERS_URL,
        json={"password": "new_password_456"},
        headers=auth_user_headers,
    )

    assert response.status_code == 200
    assert "password" not in response.json()
    assert "password_hash" not in response.json()
    # The app changed the row through its own session: reload our copy
    await session.refresh(seeded_user)
    assert seeded_user.password_hash != old_hash
    assert validate_password("new_password_456", seeded_user.password_hash) is True
    assert validate_password("strongpassword123", seeded_user.password_hash) is False


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "bad_update",
    [
        {"email": "bad"},
        {"password": "123"},
        {"nickname": ""},
    ],
)
async def test_update_user_validation_errors(
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
    bad_update: dict[str, str],
) -> None:
    response = await client_fastAPI.patch(
        USERS_URL,
        json=bad_update,
        headers=auth_user_headers,
    )
    assert response.status_code == 422


# ---------- DELETE /api/users/ ----------


@pytest.mark.asyncio
async def test_delete_user(
    session: AsyncSession,
    seeded_user: User,
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    with count_commits() as commits:
        response = await client_fastAPI.delete(USERS_URL, headers=auth_user_headers)

    assert response.status_code == 204
    assert response.content == b""
    assert await session.get(User, seeded_user.id, populate_existing=True) is None
    assert commits.count == 1
