from datetime import date
from typing import Any

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from core.models import Habits, User, Workspace
from conftest import (
    OLAP_URL,
    seed_habit,
    seed_habit_completion,
    seed_task_load_scenario,
    seed_workspace,
)

STATUS_DISTRIBUTION_URL = f"{OLAP_URL}/habitCompletionsStatusDistribution"
TASK_LOAD_URL = f"{OLAP_URL}/userTaskLoadOverWorkspace"

# ---------- Auth guard ----------


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("url", "params"),
    [
        (STATUS_DISTRIBUTION_URL, {}),
        (TASK_LOAD_URL, {"workspace_id": 1}),
    ],
)
async def test_olap_routes_require_auth(
    client_fastAPI: httpx.AsyncClient,
    url: str,
    params: dict[str, Any],
) -> None:
    response = await client_fastAPI.get(url, params=params)
    assert response.status_code == 401


@pytest.mark.asyncio
@pytest.mark.parametrize("url", [STATUS_DISTRIBUTION_URL, TASK_LOAD_URL])
async def test_olap_routes_reject_invalid_token(
    client_fastAPI: httpx.AsyncClient,
    url: str,
) -> None:
    response = await client_fastAPI.get(
        url,
        params={"workspace_id": 1},
        headers={"Authorization": "Bearer not-a-jwt"},
    )
    assert response.status_code == 401


# ---------- GET /api/olap/habitCompletionsStatusDistribution ----------


@pytest.mark.asyncio
async def test_status_distribution_empty(
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    response = await client_fastAPI.get(STATUS_DISTRIBUTION_URL, headers=auth_user_headers)
    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.asyncio
async def test_status_distribution_counts_own_completions(
    session: AsyncSession,
    seeded_user: User,
    other_user: User,
    seeded_habit: Habits,
    auth_user_headers: dict[str, str],
    other_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    second_habit = await seed_habit(session, creator_id=seeded_user.id, name="Read")
    foreign_habit = await seed_habit(session, creator_id=other_user.id, name="Foreign")

    await seed_habit_completion(session, habit_id=seeded_habit.id, completed_on=date(2026, 12, 1))
    await seed_habit_completion(session, habit_id=seeded_habit.id, completed_on=date(2026, 12, 2))
    await seed_habit_completion(session, habit_id=second_habit.id, completed_on=date(2026, 12, 1))
    await seed_habit_completion(
        session,
        habit_id=second_habit.id,
        completed_on=date(2026, 12, 2),
        status="PARTIALLY_COMPLETED",
    )
    await seed_habit_completion(
        session, habit_id=foreign_habit.id, completed_on=date(2026, 12, 1), status="SKIPPED"
    )

    response = await client_fastAPI.get(STATUS_DISTRIBUTION_URL, headers=auth_user_headers)
    assert response.status_code == 200
    data = response.json()
    assert all(set(item) == {"completion_status", "completions"} for item in data)
    assert {i["completion_status"]: i["completions"] for i in data} == {
        "COMPLETED": 3,
        "PARTIALLY_COMPLETED": 1,
    }

    other = await client_fastAPI.get(STATUS_DISTRIBUTION_URL, headers=other_user_headers)
    assert other.status_code == 200
    assert other.json() == [{"completion_status": "SKIPPED", "completions": 1}]


# ---------- GET /api/olap/userTaskLoadOverWorkspace ----------


@pytest.mark.asyncio
async def test_task_load_success(
    session: AsyncSession,
    seeded_user: User,
    other_user: User,
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    workspace, archived = await seed_task_load_scenario(
        session, owner=seeded_user, member=other_user
    )

    response = await client_fastAPI.get(
        TASK_LOAD_URL, params={"workspace_id": workspace.id}, headers=auth_user_headers
    )

    assert response.status_code == 200
    data = response.json()
    assert all(
        set(item)
        == {
            "name",
            "email",
            "assigned_tasks",
            "created_tasks",
            "average_assigned_tasks",
            "deviation_from_avg_tasks_assigned",
        }
        for item in data
    )
    by_email = {item["email"]: item for item in data}
    assert set(by_email) == {seeded_user.email, other_user.email, archived.email}

    avg = 4 / 3
    expected = {
        seeded_user.email: (seeded_user.name, 3, 2),
        other_user.email: (other_user.name, 1, 2),
        archived.email: (None, 0, 1),
    }
    for email, (name, assigned, created) in expected.items():
        item = by_email[email]
        assert item["name"] == name
        assert item["assigned_tasks"] == assigned
        assert item["created_tasks"] == created
        assert item["average_assigned_tasks"] == pytest.approx(avg)
        assert item["deviation_from_avg_tasks_assigned"] == pytest.approx(abs(assigned - avg))


@pytest.mark.asyncio
async def test_task_load_available_to_regular_member(
    session: AsyncSession,
    seeded_user: User,
    other_user: User,
    other_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    workspace, _ = await seed_task_load_scenario(session, owner=seeded_user, member=other_user)

    response = await client_fastAPI.get(
        TASK_LOAD_URL, params={"workspace_id": workspace.id}, headers=other_user_headers
    )
    assert response.status_code == 200
    assert len(response.json()) == 3


@pytest.mark.asyncio
async def test_task_load_not_member_not_found(
    session: AsyncSession,
    seeded_user: User,
    other_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    # Only the owner (seeded_user) is a member
    workspace = await seed_workspace(session, owner_id=seeded_user.id, name="Private")

    response = await client_fastAPI.get(
        TASK_LOAD_URL, params={"workspace_id": workspace.id}, headers=other_user_headers
    )
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_task_load_owner_only_workspace(
    seeded_user: User,
    seeded_workspace: Workspace,
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    # The owner is stored as a member with role OWNER, so they get their own row
    response = await client_fastAPI.get(
        TASK_LOAD_URL, params={"workspace_id": seeded_workspace.id}, headers=auth_user_headers
    )
    assert response.status_code == 200
    assert response.json() == [
        {
            "name": seeded_user.name,
            "email": seeded_user.email,
            "assigned_tasks": 0,
            "created_tasks": 0,
            "average_assigned_tasks": 0,
            "deviation_from_avg_tasks_assigned": 0,
        }
    ]


@pytest.mark.asyncio
async def test_task_load_missing_workspace_not_found(
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    response = await client_fastAPI.get(
        TASK_LOAD_URL, params={"workspace_id": 9999}, headers=auth_user_headers
    )
    assert response.status_code == 404


@pytest.mark.asyncio
@pytest.mark.parametrize("bad_params", [{}, {"workspace_id": "abc"}, {"workspace_id": 1.5}])
async def test_task_load_invalid_query_params(
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
    bad_params: dict[str, Any],
) -> None:
    response = await client_fastAPI.get(
        TASK_LOAD_URL, params=bad_params, headers=auth_user_headers
    )
    assert response.status_code == 422
