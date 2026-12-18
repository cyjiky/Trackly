from typing import Any

import httpx
import pytest

from core.models import Task, User
from conftest import TASKS_URL, count_commits, seed_task
from sqlalchemy.ext.asyncio import AsyncSession

# ---------- Auth guard ----------


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("method", "url"),
    [
        ("POST", TASKS_URL),
        ("GET", TASKS_URL),
        ("GET", f"{TASKS_URL}1/"),
        ("PATCH", f"{TASKS_URL}1/"),
        ("DELETE", f"{TASKS_URL}1/"),
    ],
)
async def test_task_routes_require_auth(
    seeded_task: Task,
    client_fastAPI: httpx.AsyncClient,
    method: str,
    url: str,
) -> None:
    response = await client_fastAPI.request(method, url)
    assert response.status_code == 401


# ---------- POST /api/tasks/ ----------


@pytest.mark.asyncio
async def test_create_task_success(
    seeded_user: User,
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    payload = {
        "name": "Prepare release",
        "description": "Verify migrations and tests",
        "timezone": "Europe/Kyiv",
        "status": "IN_PROGRESS",
        "priority": 2,
    }

    response = await client_fastAPI.post(
        TASKS_URL,
        json=payload,
        headers=auth_user_headers,
    )

    assert response.status_code == 201
    data = response.json()
    assert data["id"] == 1
    assert data["creator_id"] == seeded_user.id
    assert data["name"] == "Prepare release"
    assert data["description"] == "Verify migrations and tests"
    assert data["timezone"] == "Europe/Kyiv"
    assert data["status"] == "IN_PROGRESS"
    assert data["priority"] == 2
    assert data["deleted_at"] is None


@pytest.mark.asyncio
async def test_create_task_defaults(
    seeded_user: User,
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    response = await client_fastAPI.post(
        TASKS_URL,
        json={"name": "Minimal task"},
        headers=auth_user_headers,
    )

    assert response.status_code == 201
    data = response.json()
    assert data["creator_id"] == seeded_user.id
    assert data["timezone"] == "Etc/UTC"
    assert data["status"] == "OPEN"
    assert data["priority"] is None
    assert data["description"] is None


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "bad_payload",
    [
        {"name": ""},
        {"name": "a" * 256},
        {"name": "Task", "status": "INVALID_STATUS"},
        {"name": "Task", "priority": 0},
        {"name": "Task", "priority": -3},
        {"name": "Task", "timezone": ""},
        {},
    ],
)
async def test_create_task_validation_bounds(
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
    bad_payload: dict[str, Any],
) -> None:
    response = await client_fastAPI.post(
        TASKS_URL,
        json=bad_payload,
        headers=auth_user_headers,
    )
    assert response.status_code == 422


# ---------- GET /api/tasks/ & GET /api/tasks/{task_id}/ ----------


@pytest.mark.asyncio
async def test_get_tasks_filter_and_pagination(
    session: AsyncSession,
    seeded_user: User,
    other_user: User,
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    await seed_task(session, creator_id=seeded_user.id, name="Alice 1")
    await seed_task(session, creator_id=other_user.id, name="Bob 1")
    await seed_task(session, creator_id=seeded_user.id, name="Alice 2")

    all_resp = await client_fastAPI.get(TASKS_URL, headers=auth_user_headers)
    assert all_resp.status_code == 200
    assert [t["name"] for t in all_resp.json()] == ["Alice 1", "Bob 1", "Alice 2"]

    filtered = await client_fastAPI.get(
        TASKS_URL,
        params={"creator_id": seeded_user.id},
        headers=auth_user_headers,
    )
    assert filtered.status_code == 200
    assert [t["name"] for t in filtered.json()] == ["Alice 1", "Alice 2"]

    paged = await client_fastAPI.get(
        TASKS_URL,
        params={"page": 2, "page_size": 1},
        headers=auth_user_headers,
    )
    assert paged.status_code == 200
    assert [t["name"] for t in paged.json()] == ["Bob 1"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "bad_params",
    [
        {"page": 0},
        {"page_size": 0},
        {"creator_id": 0},
        {"creator_id": -1},
    ],
)
async def test_get_tasks_invalid_query_params(
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
    bad_params: dict[str, Any],
) -> None:
    response = await client_fastAPI.get(
        TASKS_URL,
        params=bad_params,
        headers=auth_user_headers,
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_get_task_by_id(
    seeded_task: Task,
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    response = await client_fastAPI.get(
        f"{TASKS_URL}{seeded_task.id}/",
        headers=auth_user_headers,
    )
    assert response.status_code == 200
    assert response.json()["id"] == seeded_task.id
    assert response.json()["name"] == seeded_task.name


@pytest.mark.asyncio
async def test_get_task_by_id_not_found(
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    response = await client_fastAPI.get(f"{TASKS_URL}9999/", headers=auth_user_headers)
    assert response.status_code == 404


@pytest.mark.asyncio
@pytest.mark.parametrize("bad_id", [0, -1, "abc"])
async def test_get_task_by_id_invalid_path_param(
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
    bad_id: int | str,
) -> None:
    response = await client_fastAPI.get(
        f"{TASKS_URL}{bad_id}/",
        headers=auth_user_headers,
    )
    assert response.status_code == 422


# ---------- PATCH /api/tasks/{task_id}/ ----------


@pytest.mark.asyncio
async def test_update_task_partial(
    seeded_task: Task,
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    with count_commits() as commits:
        response = await client_fastAPI.patch(
            f"{TASKS_URL}{seeded_task.id}/",
            json={"name": "Updated task", "status": "DONE", "priority": 5},
            headers=auth_user_headers,
        )

    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "Updated task"
    assert data["status"] == "DONE"
    assert data["priority"] == 5
    assert data["description"] == seeded_task.description
    assert commits.count == 1


@pytest.mark.asyncio
async def test_update_task_forbidden_for_other_user(
    seeded_task: Task,
    other_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    response = await client_fastAPI.patch(
        f"{TASKS_URL}{seeded_task.id}/",
        json={"name": "Hijacked"},
        headers=other_user_headers,
    )
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_update_task_not_found(
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    response = await client_fastAPI.patch(
        f"{TASKS_URL}9999/",
        json={"name": "Missing"},
        headers=auth_user_headers,
    )
    assert response.status_code == 404


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "bad_update",
    [
        {"name": ""},
        {"status": "UNKNOWN"},
        {"priority": 0},
    ],
)
async def test_update_task_validation_errors(
    seeded_task: Task,
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
    bad_update: dict[str, Any],
) -> None:
    response = await client_fastAPI.patch(
        f"{TASKS_URL}{seeded_task.id}/",
        json=bad_update,
        headers=auth_user_headers,
    )
    assert response.status_code == 422


# ---------- DELETE /api/tasks/{task_id}/ ----------


@pytest.mark.asyncio
async def test_delete_task_soft(
    session: AsyncSession,
    seeded_task: Task,
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    response = await client_fastAPI.delete(
        f"{TASKS_URL}{seeded_task.id}/",
        headers=auth_user_headers,
    )

    assert response.status_code == 204
    assert response.content == b""
    # The app changed the row through its own session: reload our copy
    await session.refresh(seeded_task)
    assert seeded_task.deleted_at is not None
    assert await session.get(Task, seeded_task.id) is seeded_task

    after = await client_fastAPI.get(
        f"{TASKS_URL}{seeded_task.id}/",
        headers=auth_user_headers,
    )
    assert after.status_code == 404


@pytest.mark.asyncio
async def test_delete_task_hard(
    session: AsyncSession,
    seeded_task: Task,
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    response = await client_fastAPI.delete(
        f"{TASKS_URL}{seeded_task.id}/",
        params={"hard": True},
        headers=auth_user_headers,
    )

    assert response.status_code == 204
    assert await session.get(Task, seeded_task.id, populate_existing=True) is None


@pytest.mark.asyncio
async def test_delete_task_forbidden_for_other_user(
    seeded_task: Task,
    other_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    response = await client_fastAPI.delete(
        f"{TASKS_URL}{seeded_task.id}/",
        headers=other_user_headers,
    )
    assert response.status_code == 403
    assert seeded_task.deleted_at is None


@pytest.mark.asyncio
async def test_delete_task_not_found(
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    response = await client_fastAPI.delete(
        f"{TASKS_URL}9999/",
        headers=auth_user_headers,
    )
    assert response.status_code == 404
