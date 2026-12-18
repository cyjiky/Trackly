from datetime import UTC, date, datetime
from typing import Any

import httpx
import pytest

from core.models import HabitCompletions, Habits, User
from conftest import (
    HABIT_COMPLETIONS_URL,
    HABITS_URL,
    count_commits,
    seed_habit,
    seed_habit_completion,
)
from sqlalchemy.ext.asyncio import AsyncSession


def completions_url(habit_id: int | str) -> str:
    return f"{HABITS_URL}{habit_id}/completion"


# ---------- Auth guard ----------


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("method", "url"),
    [
        ("GET", completions_url(1)),
        ("POST", HABIT_COMPLETIONS_URL),
        ("DELETE", f"{HABIT_COMPLETIONS_URL}/1"),
    ],
)
async def test_habit_completion_routes_require_auth(
    seeded_completion: HabitCompletions,
    client_fastAPI: httpx.AsyncClient,
    method: str,
    url: str,
) -> None:
    response = await client_fastAPI.request(method, url)
    assert response.status_code == 401


# ---------- POST /api/habits/completion ----------


@pytest.mark.asyncio
async def test_create_completion_success(
    seeded_habit: Habits,
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    payload = {
        "habit_id": seeded_habit.id,
        "completed_at": "2026-12-05T07:30:00Z",
        "actual_value": 30,
        "note": "Felt great",
        "status": "PARTIALLY_COMPLETED",
    }
    with count_commits() as commits:
        response = await client_fastAPI.post(
            HABIT_COMPLETIONS_URL, json=payload, headers=auth_user_headers
        )

    assert response.status_code == 201
    data = response.json()
    assert data["id"] == 1
    assert data["habit_id"] == seeded_habit.id
    assert data["actual_value"] == 30
    assert data["note"] == "Felt great"
    assert data["status"] == "PARTIALLY_COMPLETED"
    assert datetime.fromisoformat(data["completed_at"]) == datetime(
        2026, 12, 5, 7, 30, tzinfo=UTC
    )
    # Not stored: the day of completed_at in the habit's timezone (Etc/UTC)
    assert data["local_timestamp"] == "2026-12-05"
    assert commits.count == 1


@pytest.mark.asyncio
async def test_create_completion_defaults(
    seeded_habit: Habits,
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    response = await client_fastAPI.post(
        HABIT_COMPLETIONS_URL,
        json={"habit_id": seeded_habit.id},
        headers=auth_user_headers,
    )
    assert response.status_code == 201
    data = response.json()
    assert data["status"] == "COMPLETED"
    assert data["actual_value"] is None
    assert data["note"] is None
    # completed_at defaults to now; local_timestamp is its day in UTC
    completed_at = datetime.fromisoformat(data["completed_at"])
    assert data["local_timestamp"] == completed_at.astimezone(UTC).date().isoformat()


@pytest.mark.asyncio
async def test_create_completion_local_timestamp_uses_habit_timezone(
    session: AsyncSession,
    seeded_user: User,
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    # 02:00 UTC on Dec 5 is still Dec 4 in New York (UTC-5)
    habit = await seed_habit(session, creator_id=seeded_user.id, timezone="America/New_York")
    response = await client_fastAPI.post(
        HABIT_COMPLETIONS_URL,
        json={"habit_id": habit.id, "completed_at": "2026-12-05T02:00:00Z"},
        headers=auth_user_headers,
    )
    assert response.status_code == 201
    assert response.json()["local_timestamp"] == "2026-12-04"

    listed = await client_fastAPI.get(
        completions_url(habit.id),
        params={"date_from": "2026-12-04", "date_to": "2026-12-04"},
        headers=auth_user_headers,
    )
    assert listed.status_code == 200
    assert [c["local_timestamp"] for c in listed.json()] == ["2026-12-04"]


@pytest.mark.asyncio
async def test_create_completion_ignores_client_local_timestamp(
    seeded_habit: Habits,
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    # local_timestamp is derived, so a value sent by the client has no effect
    response = await client_fastAPI.post(
        HABIT_COMPLETIONS_URL,
        json={
            "habit_id": seeded_habit.id,
            "completed_at": "2026-12-05T07:30:00Z",
            "local_timestamp": "2020-01-01",
        },
        headers=auth_user_headers,
    )
    assert response.status_code == 201
    assert response.json()["local_timestamp"] == "2026-12-05"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "bad_payload",
    [
        {},
        {"completed_at": "2026-12-05T07:30:00Z"},
        {"habit_id": "abc"},
        {"habit_id": 1, "completed_at": "not-a-date"},
        {"habit_id": 1, "status": "DONE"},
        {"habit_id": 1, "actual_value": -1},
        {"habit_id": 1, "actual_value": 32768},
    ],
)
async def test_create_completion_validation_bounds(
    seeded_habit: Habits,
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
    bad_payload: dict[str, Any],
) -> None:
    response = await client_fastAPI.post(
        HABIT_COMPLETIONS_URL, json=bad_payload, headers=auth_user_headers
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_create_completion_for_other_users_habit_not_found(
    seeded_habit: Habits,
    other_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    response = await client_fastAPI.post(
        HABIT_COMPLETIONS_URL,
        json={"habit_id": seeded_habit.id},
        headers=other_user_headers,
    )
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_create_completion_for_missing_habit_not_found(
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    response = await client_fastAPI.post(
        HABIT_COMPLETIONS_URL,
        json={"habit_id": 9999},
        headers=auth_user_headers,
    )
    assert response.status_code == 404


# ---------- GET /api/habits/{habit_id}/completion ----------


@pytest.mark.asyncio
async def test_get_completions_filters_order_and_pagination(
    session: AsyncSession,
    seeded_user: User,
    seeded_habit: Habits,
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    other_habit = await seed_habit(session, creator_id=seeded_user.id, name="Other")
    for day, status in [(1, "COMPLETED"), (3, "SKIPPED"), (5, "COMPLETED"), (7, "MISSED")]:
        await seed_habit_completion(
            session, habit_id=seeded_habit.id, completed_on=date(2026, 12, day), status=status
        )
    await seed_habit_completion(session, habit_id=other_habit.id, completed_on=date(2026, 12, 2))

    url = completions_url(seeded_habit.id)

    async def get_days(**params: Any) -> list[str]:
        response = await client_fastAPI.get(url, params=params, headers=auth_user_headers)
        assert response.status_code == 200
        return [c["local_timestamp"] for c in response.json()]

    assert await get_days() == ["2026-12-07", "2026-12-05", "2026-12-03", "2026-12-01"]
    assert await get_days(date_from="2026-12-03", date_to="2026-12-05") == [
        "2026-12-05",
        "2026-12-03",
    ]
    assert await get_days(status="COMPLETED") == ["2026-12-05", "2026-12-01"]
    assert await get_days(page=2, page_size=3) == ["2026-12-01"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "bad_params",
    [{"page": 0}, {"page_size": 0}, {"status": "DONE"}, {"date_from": "yesterday"}],
)
async def test_get_completions_invalid_query_params(
    seeded_habit: Habits,
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
    bad_params: dict[str, Any],
) -> None:
    response = await client_fastAPI.get(
        completions_url(seeded_habit.id), params=bad_params, headers=auth_user_headers
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_get_completions_of_other_users_habit_not_found(
    seeded_completion: HabitCompletions,
    seeded_habit: Habits,
    other_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    response = await client_fastAPI.get(
        completions_url(seeded_habit.id), headers=other_user_headers
    )
    assert response.status_code == 404


@pytest.mark.asyncio
@pytest.mark.parametrize("bad_id", [0, -1, "abc"])
async def test_get_completions_invalid_path_param(
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
    bad_id: int | str,
) -> None:
    response = await client_fastAPI.get(completions_url(bad_id), headers=auth_user_headers)
    assert response.status_code == 422


# ---------- DELETE /api/habits/completion/{completion_id} ----------


@pytest.mark.asyncio
async def test_delete_completion_hard(
    session: AsyncSession,
    seeded_habit: Habits,
    seeded_completion: HabitCompletions,
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    response = await client_fastAPI.delete(
        f"{HABIT_COMPLETIONS_URL}/{seeded_completion.id}", headers=auth_user_headers
    )

    assert response.status_code == 204
    assert response.content == b""
    assert (
        await session.get(HabitCompletions, seeded_completion.id, populate_existing=True)
        is None
    )

    listing = await client_fastAPI.get(completions_url(seeded_habit.id), headers=auth_user_headers)
    assert listing.json() == []

    again = await client_fastAPI.delete(
        f"{HABIT_COMPLETIONS_URL}/{seeded_completion.id}", headers=auth_user_headers
    )
    assert again.status_code == 404


@pytest.mark.asyncio
async def test_delete_completion_of_other_user_not_found(
    session: AsyncSession,
    seeded_completion: HabitCompletions,
    other_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    response = await client_fastAPI.delete(
        f"{HABIT_COMPLETIONS_URL}/{seeded_completion.id}", headers=other_user_headers
    )
    assert response.status_code == 404
    assert await session.get(HabitCompletions, seeded_completion.id) is seeded_completion


@pytest.mark.asyncio
@pytest.mark.parametrize("bad_id", [0, -1, "abc"])
async def test_delete_completion_invalid_path_param(
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
    bad_id: int | str,
) -> None:
    response = await client_fastAPI.delete(
        f"{HABIT_COMPLETIONS_URL}/{bad_id}", headers=auth_user_headers
    )
    assert response.status_code == 422
