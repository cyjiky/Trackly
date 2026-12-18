from datetime import datetime, timezone
from typing import Any

import httpx
import pytest

from core.models import Habits, HabitsCategories, User
from conftest import HABITS_URL, count_commits, seed_habit, seed_habit_category
from sqlalchemy.ext.asyncio import AsyncSession

# ---------- Auth guard ----------


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("method", "url"),
    [
        ("POST", HABITS_URL),
        ("GET", HABITS_URL),
        ("GET", f"{HABITS_URL}1"),
        ("PATCH", f"{HABITS_URL}1"),
        ("DELETE", f"{HABITS_URL}1"),
    ],
)
async def test_habit_routes_require_auth(
    seeded_habit: Habits,
    client_fastAPI: httpx.AsyncClient,
    method: str,
    url: str,
) -> None:
    response = await client_fastAPI.request(method, url)
    assert response.status_code == 401


# ---------- POST /api/habits/ ----------


@pytest.mark.asyncio
async def test_create_habit_success(
    seeded_user: User,
    seeded_habit_category: HabitsCategories,
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    payload = {
        "name": "Read",
        "description": "20 pages",
        "category_id": seeded_habit_category.id,
        "timezone": "Europe/Kyiv",
        "frequency_days": [1, 3, 5],
        "status": "DRAFT",
        "start_day": "2026-12-01",
        "end_day": "2026-12-31",
    }
    with count_commits() as commits:
        response = await client_fastAPI.post(HABITS_URL, json=payload, headers=auth_user_headers)

    assert response.status_code == 201
    data = response.json()
    assert data["id"] == 1
    assert data["creator_id"] == seeded_user.id
    for key, value in payload.items():
        assert data[key] == value
    assert data["category"]["id"] == seeded_habit_category.id
    assert data["category"]["name"] == seeded_habit_category.name
    assert data["deleted_at"] is None
    assert commits.count == 1


@pytest.mark.asyncio
async def test_create_habit_defaults(
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    response = await client_fastAPI.post(
        HABITS_URL, json={"name": "Meditate"}, headers=auth_user_headers
    )

    assert response.status_code == 201
    data = response.json()
    assert data["description"] is None
    assert data["category_id"] is None
    assert data["category"] is None
    assert data["timezone"] == "Etc/UTC"
    assert data["frequency_days"] == [1, 2, 3, 4, 5, 6, 7]
    assert data["status"] == "ACTIVE"
    assert data["start_day"] is None
    assert data["end_day"] is None


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "bad_payload",
    [
        {},
        {"name": ""},
        {"name": "a" * 257},
        {"name": "H", "timezone": ""},
        {"name": "H", "timezone": "a" * 33},
        {"name": "H", "status": "DONE"},
        {"name": "H", "frequency_days": []},
        {"name": "H", "frequency_days": [1, 2, 3, 4, 5, 6, 7, 1]},
        {"name": "H", "frequency_days": [1, 1]},
        {"name": "H", "frequency_days": [0]},
        {"name": "H", "frequency_days": [8]},
        {"name": "H", "start_day": "2026-12-10", "end_day": "2026-12-01"},
        {"name": "H", "start_day": "not-a-date"},
    ],
)
async def test_create_habit_validation_bounds(
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
    bad_payload: dict[str, Any],
) -> None:
    response = await client_fastAPI.post(HABITS_URL, json=bad_payload, headers=auth_user_headers)
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_create_habit_with_foreign_category_not_found(
    session: AsyncSession,
    other_user: User,
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    foreign = await seed_habit_category(session, user_id=other_user.id)
    response = await client_fastAPI.post(
        HABITS_URL,
        json={"name": "H", "category_id": foreign.id},
        headers=auth_user_headers,
    )
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_create_habit_with_missing_category_not_found(
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    response = await client_fastAPI.post(
        HABITS_URL,
        json={"name": "H", "category_id": 9999},
        headers=auth_user_headers,
    )
    assert response.status_code == 404


# ---------- GET /api/habits/ ----------


@pytest.mark.asyncio
async def test_get_habits_filters_and_pagination(
    session: AsyncSession,
    seeded_user: User,
    other_user: User,
    seeded_habit_category: HabitsCategories,
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    cat = seeded_habit_category.id
    await seed_habit(session, creator_id=seeded_user.id, name="H1", category_id=cat)
    await seed_habit(session, creator_id=other_user.id, name="H2")
    await seed_habit(session, creator_id=seeded_user.id, name="H3", status="PAUSED")
    await seed_habit(
        session, creator_id=seeded_user.id, name="H4 deleted",
        deleted_at=datetime.now(timezone.utc),
    )

    all_resp = await client_fastAPI.get(HABITS_URL, headers=auth_user_headers)
    assert all_resp.status_code == 200
    assert [h["name"] for h in all_resp.json()] == ["H1", "H3"]
    assert all_resp.json()[0]["category"]["id"] == cat

    by_status = await client_fastAPI.get(
        HABITS_URL, params={"status": "PAUSED"}, headers=auth_user_headers
    )
    assert [h["name"] for h in by_status.json()] == ["H3"]

    by_category = await client_fastAPI.get(
        HABITS_URL, params={"category_id": cat}, headers=auth_user_headers
    )
    assert [h["name"] for h in by_category.json()] == ["H1"]

    paged = await client_fastAPI.get(
        HABITS_URL, params={"page": 2, "page_size": 1}, headers=auth_user_headers
    )
    assert [h["name"] for h in paged.json()] == ["H3"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "bad_params",
    [{"page": 0}, {"page_size": 0}, {"category_id": 0}, {"status": "DONE"}],
)
async def test_get_habits_invalid_query_params(
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
    bad_params: dict[str, Any],
) -> None:
    response = await client_fastAPI.get(HABITS_URL, params=bad_params, headers=auth_user_headers)
    assert response.status_code == 422


# ---------- GET /api/habits/{habit_id} ----------


@pytest.mark.asyncio
async def test_get_habit_by_id(
    seeded_habit: Habits,
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    response = await client_fastAPI.get(f"{HABITS_URL}{seeded_habit.id}", headers=auth_user_headers)
    assert response.status_code == 200
    assert response.json()["id"] == seeded_habit.id
    assert response.json()["name"] == seeded_habit.name


@pytest.mark.asyncio
async def test_get_habit_by_id_of_other_user_not_found(
    seeded_habit: Habits,
    other_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    response = await client_fastAPI.get(f"{HABITS_URL}{seeded_habit.id}", headers=other_user_headers)
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_get_habit_by_id_soft_deleted_not_found(
    session: AsyncSession,
    seeded_user: User,
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    habit = await seed_habit(
        session, creator_id=seeded_user.id, deleted_at=datetime.now(timezone.utc)
    )
    response = await client_fastAPI.get(f"{HABITS_URL}{habit.id}", headers=auth_user_headers)
    assert response.status_code == 404


@pytest.mark.asyncio
@pytest.mark.parametrize("bad_id", [0, -1, "abc"])
async def test_get_habit_by_id_invalid_path_param(
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
    bad_id: int | str,
) -> None:
    response = await client_fastAPI.get(f"{HABITS_URL}{bad_id}", headers=auth_user_headers)
    assert response.status_code == 422


# ---------- PATCH /api/habits/{habit_id} ----------


@pytest.mark.asyncio
async def test_update_habit_partial(
    seeded_habit: Habits,
    seeded_habit_category: HabitsCategories,
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    with count_commits() as commits:
        response = await client_fastAPI.patch(
            f"{HABITS_URL}{seeded_habit.id}",
            json={
                "status": "PAUSED",
                "frequency_days": [6, 7],
                "category_id": seeded_habit_category.id,
            },
            headers=auth_user_headers,
        )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "PAUSED"
    assert data["frequency_days"] == [6, 7]
    assert data["category"]["id"] == seeded_habit_category.id
    assert data["name"] == seeded_habit.name
    assert data["description"] == seeded_habit.description
    assert commits.count == 1


@pytest.mark.asyncio
async def test_update_habit_detach_category(
    session: AsyncSession,
    seeded_user: User,
    seeded_habit_category: HabitsCategories,
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    habit = await seed_habit(
        session, creator_id=seeded_user.id, category_id=seeded_habit_category.id
    )
    response = await client_fastAPI.patch(
        f"{HABITS_URL}{habit.id}", json={"category_id": None}, headers=auth_user_headers
    )
    assert response.status_code == 200
    assert response.json()["category_id"] is None
    assert response.json()["category"] is None


@pytest.mark.asyncio
async def test_update_habit_with_foreign_category_not_found(
    session: AsyncSession,
    other_user: User,
    seeded_habit: Habits,
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    foreign = await seed_habit_category(session, user_id=other_user.id)
    response = await client_fastAPI.patch(
        f"{HABITS_URL}{seeded_habit.id}",
        json={"category_id": foreign.id},
        headers=auth_user_headers,
    )
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_update_habit_of_other_user_not_found(
    seeded_habit: Habits,
    other_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    response = await client_fastAPI.patch(
        f"{HABITS_URL}{seeded_habit.id}", json={"name": "Hijacked"}, headers=other_user_headers
    )
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_update_habit_not_found(
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    response = await client_fastAPI.patch(
        f"{HABITS_URL}9999", json={"name": "Missing"}, headers=auth_user_headers
    )
    assert response.status_code == 404


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "bad_update",
    [
        {"name": ""},
        {"status": "DONE"},
        {"frequency_days": []},
        {"frequency_days": [2, 2]},
        {"frequency_days": [9]},
        {"timezone": "a" * 33},
        {"start_day": "2026-12-10", "end_day": "2026-12-01"},
    ],
)
async def test_update_habit_validation_errors(
    seeded_habit: Habits,
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
    bad_update: dict[str, Any],
) -> None:
    response = await client_fastAPI.patch(
        f"{HABITS_URL}{seeded_habit.id}", json=bad_update, headers=auth_user_headers
    )
    assert response.status_code == 422


# ---------- DELETE /api/habits/{habit_id} ----------


@pytest.mark.asyncio
async def test_delete_habit_soft(
    session: AsyncSession,
    seeded_habit: Habits,
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    response = await client_fastAPI.delete(f"{HABITS_URL}{seeded_habit.id}", headers=auth_user_headers)

    assert response.status_code == 204
    assert response.content == b""
    stored = await session.get(Habits, seeded_habit.id, populate_existing=True)
    assert stored is not None
    assert stored.deleted_at is not None

    after = await client_fastAPI.get(f"{HABITS_URL}{seeded_habit.id}", headers=auth_user_headers)
    assert after.status_code == 404

    listing = await client_fastAPI.get(HABITS_URL, headers=auth_user_headers)
    assert listing.json() == []


@pytest.mark.asyncio
async def test_delete_habit_of_other_user_not_found(
    session: AsyncSession,
    seeded_habit: Habits,
    other_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    response = await client_fastAPI.delete(
        f"{HABITS_URL}{seeded_habit.id}", headers=other_user_headers
    )
    assert response.status_code == 404
    stored = await session.get(Habits, seeded_habit.id, populate_existing=True)
    assert stored.deleted_at is None


@pytest.mark.asyncio
async def test_delete_habit_not_found(
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    response = await client_fastAPI.delete(f"{HABITS_URL}9999", headers=auth_user_headers)
    assert response.status_code == 404
