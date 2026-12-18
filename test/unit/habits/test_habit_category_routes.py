from datetime import datetime, timezone
from typing import Any

import httpx
import pytest

from core.models import Habits, HabitsCategories, User
from conftest import HABIT_CATEGORIES_URL, HABITS_URL, count_commits, seed_habit, seed_habit_category
from sqlalchemy.ext.asyncio import AsyncSession

# ---------- Auth guard ----------


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("method", "url"),
    [
        ("POST", HABIT_CATEGORIES_URL),
        ("GET", HABIT_CATEGORIES_URL),
        ("PATCH", f"{HABIT_CATEGORIES_URL}/1"),
        ("DELETE", f"{HABIT_CATEGORIES_URL}/1"),
    ],
)
async def test_habit_category_routes_require_auth(
    seeded_habit_category: HabitsCategories,
    client_fastAPI: httpx.AsyncClient,
    method: str,
    url: str,
) -> None:
    response = await client_fastAPI.request(method, url)
    assert response.status_code == 401


# ---------- POST /api/habits/category ----------


@pytest.mark.asyncio
async def test_create_habit_category_success(
    seeded_user: User,
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    with count_commits() as commits:
        response = await client_fastAPI.post(
            HABIT_CATEGORIES_URL,
            json={"name": "Health", "color": "#2563EB"},
            headers=auth_user_headers,
        )

    assert response.status_code == 201
    data = response.json()
    assert data["id"] == 1
    assert data["user_id"] == seeded_user.id
    assert data["name"] == "Health"
    assert data["color"] == "#2563EB"
    assert data["deleted_at"] is None
    assert data["created_at"] is not None
    assert data["updated_at"] is not None
    assert commits.count == 1


@pytest.mark.asyncio
async def test_create_habit_category_default_color(
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    response = await client_fastAPI.post(
        HABIT_CATEGORIES_URL,
        json={"name": "Mind"},
        headers=auth_user_headers,
    )
    assert response.status_code == 201
    assert response.json()["color"] == "#fff9e2"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "bad_payload",
    [
        {"name": ""},
        {"name": "a" * 257},
        {"name": "Cat", "color": "red"},
        {"name": "Cat", "color": "#12345"},
        {"name": "Cat", "color": "#GGGGGG"},
        {"name": "Cat", "color": "#1234567"},
        {},
    ],
)
async def test_create_habit_category_validation_bounds(
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
    bad_payload: dict[str, Any],
) -> None:
    response = await client_fastAPI.post(
        HABIT_CATEGORIES_URL,
        json=bad_payload,
        headers=auth_user_headers,
    )
    assert response.status_code == 422


# ---------- GET /api/habits/category ----------


@pytest.mark.asyncio
async def test_get_habit_categories_scoped_to_user_and_paginated(
    session: AsyncSession,
    seeded_user: User,
    other_user: User,
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    await seed_habit_category(session, user_id=seeded_user.id, name="Cat 1")
    await seed_habit_category(session, user_id=other_user.id, name="Cat 2")
    await seed_habit_category(session, user_id=seeded_user.id, name="Cat 3")
    await seed_habit_category(
        session,
        user_id=seeded_user.id,
        name="Cat 4 deleted",
        deleted_at=datetime.now(timezone.utc),
    )

    # Also verifies /api/habits/category is not shadowed by /api/habits/{habit_id}
    all_resp = await client_fastAPI.get(HABIT_CATEGORIES_URL, headers=auth_user_headers)
    assert all_resp.status_code == 200
    assert [c["name"] for c in all_resp.json()] == ["Cat 1", "Cat 3"]

    paged = await client_fastAPI.get(
        HABIT_CATEGORIES_URL,
        params={"page": 2, "page_size": 1},
        headers=auth_user_headers,
    )
    assert paged.status_code == 200
    assert [c["name"] for c in paged.json()] == ["Cat 3"]


@pytest.mark.asyncio
@pytest.mark.parametrize("bad_params", [{"page": 0}, {"page_size": 0}, {"page": "x"}])
async def test_get_habit_categories_invalid_query_params(
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
    bad_params: dict[str, Any],
) -> None:
    response = await client_fastAPI.get(
        HABIT_CATEGORIES_URL,
        params=bad_params,
        headers=auth_user_headers,
    )
    assert response.status_code == 422


# ---------- PATCH /api/habits/category/{category_id} ----------


@pytest.mark.asyncio
async def test_update_habit_category_partial(
    seeded_habit_category: HabitsCategories,
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    with count_commits() as commits:
        response = await client_fastAPI.patch(
            f"{HABIT_CATEGORIES_URL}/{seeded_habit_category.id}",
            json={"color": "#00AA55"},
            headers=auth_user_headers,
        )

    assert response.status_code == 200
    data = response.json()
    assert data["name"] == seeded_habit_category.name
    assert data["color"] == "#00AA55"
    assert commits.count == 1


@pytest.mark.asyncio
async def test_update_habit_category_of_other_user_not_found(
    seeded_habit_category: HabitsCategories,
    other_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    response = await client_fastAPI.patch(
        f"{HABIT_CATEGORIES_URL}/{seeded_habit_category.id}",
        json={"name": "Hijacked"},
        headers=other_user_headers,
    )
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_update_habit_category_not_found(
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    response = await client_fastAPI.patch(
        f"{HABIT_CATEGORIES_URL}/9999",
        json={"name": "Missing"},
        headers=auth_user_headers,
    )
    assert response.status_code == 404


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "bad_update",
    [{"name": ""}, {"name": "a" * 257}, {"color": "not-a-hex"}, {"color": "#1234567"}],
)
async def test_update_habit_category_validation_errors(
    seeded_habit_category: HabitsCategories,
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
    bad_update: dict[str, Any],
) -> None:
    response = await client_fastAPI.patch(
        f"{HABIT_CATEGORIES_URL}/{seeded_habit_category.id}",
        json=bad_update,
        headers=auth_user_headers,
    )
    assert response.status_code == 422


@pytest.mark.asyncio
@pytest.mark.parametrize("bad_id", [0, -1, "abc"])
async def test_update_habit_category_invalid_path_param(
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
    bad_id: int | str,
) -> None:
    response = await client_fastAPI.patch(
        f"{HABIT_CATEGORIES_URL}/{bad_id}",
        json={"name": "X"},
        headers=auth_user_headers,
    )
    assert response.status_code == 422


# ---------- DELETE /api/habits/category/{category_id} ----------


@pytest.mark.asyncio
async def test_delete_habit_category_soft_and_detaches_habits(
    session: AsyncSession,
    seeded_user: User,
    seeded_habit_category: HabitsCategories,
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    habit = await seed_habit(
        session, creator_id=seeded_user.id, category_id=seeded_habit_category.id
    )

    response = await client_fastAPI.delete(
        f"{HABIT_CATEGORIES_URL}/{seeded_habit_category.id}",
        headers=auth_user_headers,
    )

    assert response.status_code == 204
    assert response.content == b""
    category = await session.get(
        HabitsCategories, seeded_habit_category.id, populate_existing=True
    )
    assert category.deleted_at is not None

    habit_resp = await client_fastAPI.get(f"{HABITS_URL}{habit.id}", headers=auth_user_headers)
    assert habit_resp.status_code == 200
    assert habit_resp.json()["category_id"] is None
    assert habit_resp.json()["category"] is None

    listing = await client_fastAPI.get(HABIT_CATEGORIES_URL, headers=auth_user_headers)
    assert listing.json() == []

    again = await client_fastAPI.delete(
        f"{HABIT_CATEGORIES_URL}/{seeded_habit_category.id}",
        headers=auth_user_headers,
    )
    assert again.status_code == 404


@pytest.mark.asyncio
async def test_delete_habit_category_of_other_user_not_found(
    session: AsyncSession,
    seeded_habit_category: HabitsCategories,
    other_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    response = await client_fastAPI.delete(
        f"{HABIT_CATEGORIES_URL}/{seeded_habit_category.id}",
        headers=other_user_headers,
    )
    assert response.status_code == 404
    category = await session.get(
        HabitsCategories, seeded_habit_category.id, populate_existing=True
    )
    assert category.deleted_at is None


@pytest.mark.asyncio
async def test_delete_habit_category_not_found(
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    response = await client_fastAPI.delete(
        f"{HABIT_CATEGORIES_URL}/9999",
        headers=auth_user_headers,
    )
    assert response.status_code == 404
