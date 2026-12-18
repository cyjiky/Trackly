from typing import Any

import httpx
import pytest

from core.models import TaskCategory, User, Workspace
from conftest import TASK_CATEGORIES_URL, count_commits, seed_task_category, seed_workspace
from sqlalchemy.ext.asyncio import AsyncSession

# ---------- Auth guard ----------


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("method", "url"),
    [
        ("POST", TASK_CATEGORIES_URL),
        ("GET", TASK_CATEGORIES_URL),
        ("GET", f"{TASK_CATEGORIES_URL}1/"),
        ("PATCH", f"{TASK_CATEGORIES_URL}1/"),
        ("DELETE", f"{TASK_CATEGORIES_URL}1/"),
    ],
)
async def test_task_category_routes_require_auth(
    seeded_category: TaskCategory,
    client_fastAPI: httpx.AsyncClient,
    method: str,
    url: str,
) -> None:
    response = await client_fastAPI.request(method, url)
    assert response.status_code == 401


# ---------- POST /api/tasks/category/ ----------


@pytest.mark.asyncio
async def test_create_task_category_success(
    seeded_user: User,
    seeded_workspace: Workspace,
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    payload = {"name": "Backend", "color": "#2563EB", "workspace_id": seeded_workspace.id}

    response = await client_fastAPI.post(
        TASK_CATEGORIES_URL,
        json=payload,
        headers=auth_user_headers,
    )

    assert response.status_code == 201
    data = response.json()
    assert data["id"] == 1
    assert data["creator_id"] == seeded_user.id
    assert data["name"] == "Backend"
    assert data["color"] == "#2563EB"
    assert data["workspace_id"] == seeded_workspace.id


@pytest.mark.asyncio
async def test_create_task_category_default_color(
    seeded_user: User,
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    response = await client_fastAPI.post(
        TASK_CATEGORIES_URL,
        json={"name": "Personal"},
        headers=auth_user_headers,
    )

    assert response.status_code == 201
    data = response.json()
    assert data["creator_id"] == seeded_user.id
    assert data["color"] == "#f8f8f8"
    assert data["workspace_id"] is None


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "bad_payload",
    [
        {"name": ""},
        {"name": "a" * 101},
        {"name": "Cat", "color": "red"},
        {"name": "Cat", "color": "#12345"},
        {"name": "Cat", "color": "#GGGGGG"},
        {},
    ],
)
async def test_create_task_category_validation_bounds(
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
    bad_payload: dict[str, Any],
) -> None:
    response = await client_fastAPI.post(
        TASK_CATEGORIES_URL,
        json=bad_payload,
        headers=auth_user_headers,
    )
    assert response.status_code == 422


# ---------- GET /api/tasks/category/ & GET /api/tasks/category/{category_id}/ ----------


@pytest.mark.asyncio
async def test_get_task_categories_filters_and_pagination(
    session: AsyncSession,
    seeded_user: User,
    other_user: User,
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    ws1 = await seed_workspace(session, owner_id=seeded_user.id, name="WS 1")
    ws2 = await seed_workspace(session, owner_id=seeded_user.id, name="WS 2")
    await seed_task_category(session, creator_id=seeded_user.id, name="Cat 1", workspace_id=ws1.id)
    await seed_task_category(session, creator_id=other_user.id, name="Cat 2", workspace_id=ws1.id)
    await seed_task_category(session, creator_id=seeded_user.id, name="Cat 3", workspace_id=ws2.id)

    # Also verifies /api/tasks/category/ is not shadowed by /api/tasks/{task_id}/
    all_resp = await client_fastAPI.get(TASK_CATEGORIES_URL, headers=auth_user_headers)
    assert all_resp.status_code == 200
    assert [c["name"] for c in all_resp.json()] == ["Cat 1", "Cat 2", "Cat 3"]

    by_creator = await client_fastAPI.get(
        TASK_CATEGORIES_URL,
        params={"creator_id": seeded_user.id},
        headers=auth_user_headers,
    )
    assert by_creator.status_code == 200
    assert [c["name"] for c in by_creator.json()] == ["Cat 1", "Cat 3"]

    by_workspace = await client_fastAPI.get(
        TASK_CATEGORIES_URL,
        params={"workspace_id": ws1.id},
        headers=auth_user_headers,
    )
    assert by_workspace.status_code == 200
    assert [c["name"] for c in by_workspace.json()] == ["Cat 1", "Cat 2"]

    paged = await client_fastAPI.get(
        TASK_CATEGORIES_URL,
        params={"page": 2, "page_size": 1},
        headers=auth_user_headers,
    )
    assert paged.status_code == 200
    assert [c["name"] for c in paged.json()] == ["Cat 2"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "bad_params",
    [
        {"page": 0},
        {"page_size": 0},
        {"creator_id": 0},
        {"workspace_id": 0},
    ],
)
async def test_get_task_categories_invalid_query_params(
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
    bad_params: dict[str, Any],
) -> None:
    response = await client_fastAPI.get(
        TASK_CATEGORIES_URL,
        params=bad_params,
        headers=auth_user_headers,
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_get_task_category_by_id(
    seeded_category: TaskCategory,
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    response = await client_fastAPI.get(
        f"{TASK_CATEGORIES_URL}{seeded_category.id}/",
        headers=auth_user_headers,
    )
    assert response.status_code == 200
    assert response.json()["id"] == seeded_category.id
    assert response.json()["name"] == seeded_category.name


@pytest.mark.asyncio
async def test_get_task_category_by_id_not_found(
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    response = await client_fastAPI.get(
        f"{TASK_CATEGORIES_URL}9999/",
        headers=auth_user_headers,
    )
    assert response.status_code == 404


@pytest.mark.asyncio
@pytest.mark.parametrize("bad_id", [0, -1, "abc"])
async def test_get_task_category_by_id_invalid_path_param(
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
    bad_id: int | str,
) -> None:
    response = await client_fastAPI.get(
        f"{TASK_CATEGORIES_URL}{bad_id}/",
        headers=auth_user_headers,
    )
    assert response.status_code == 422


# ---------- PATCH /api/tasks/category/{category_id}/ ----------


@pytest.mark.asyncio
async def test_update_task_category_partial(
    seeded_category: TaskCategory,
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    with count_commits() as commits:
        response = await client_fastAPI.patch(
            f"{TASK_CATEGORIES_URL}{seeded_category.id}/",
            json={"name": "Renamed", "color": "#00AA55"},
            headers=auth_user_headers,
        )

    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "Renamed"
    assert data["color"] == "#00AA55"
    assert commits.count == 1


@pytest.mark.asyncio
async def test_update_task_category_forbidden_for_other_user(
    seeded_category: TaskCategory,
    other_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    response = await client_fastAPI.patch(
        f"{TASK_CATEGORIES_URL}{seeded_category.id}/",
        json={"name": "Hijacked"},
        headers=other_user_headers,
    )
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_update_task_category_not_found(
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    response = await client_fastAPI.patch(
        f"{TASK_CATEGORIES_URL}9999/",
        json={"name": "Missing"},
        headers=auth_user_headers,
    )
    assert response.status_code == 404


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "bad_update",
    [
        {"name": ""},
        {"color": "not-a-hex"},
        {"color": "#1234567"},
    ],
)
async def test_update_task_category_validation_errors(
    seeded_category: TaskCategory,
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
    bad_update: dict[str, Any],
) -> None:
    response = await client_fastAPI.patch(
        f"{TASK_CATEGORIES_URL}{seeded_category.id}/",
        json=bad_update,
        headers=auth_user_headers,
    )
    assert response.status_code == 422


# ---------- DELETE /api/tasks/category/{category_id}/ ----------


@pytest.mark.asyncio
async def test_delete_task_category_success(
    session: AsyncSession,
    seeded_category: TaskCategory,
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    response = await client_fastAPI.delete(
        f"{TASK_CATEGORIES_URL}{seeded_category.id}/",
        headers=auth_user_headers,
    )

    assert response.status_code == 204
    assert response.content == b""
    assert (
        await session.get(TaskCategory, seeded_category.id, populate_existing=True)
        is None
    )

    after = await client_fastAPI.get(
        f"{TASK_CATEGORIES_URL}{seeded_category.id}/",
        headers=auth_user_headers,
    )
    assert after.status_code == 404


@pytest.mark.asyncio
async def test_delete_task_category_forbidden_for_other_user(
    session: AsyncSession,
    seeded_category: TaskCategory,
    other_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    response = await client_fastAPI.delete(
        f"{TASK_CATEGORIES_URL}{seeded_category.id}/",
        headers=other_user_headers,
    )
    assert response.status_code == 403
    assert await session.get(TaskCategory, seeded_category.id) is seeded_category


@pytest.mark.asyncio
async def test_delete_task_category_not_found(
    auth_user_headers: dict[str, str],
    client_fastAPI: httpx.AsyncClient,
) -> None:
    response = await client_fastAPI.delete(
        f"{TASK_CATEGORIES_URL}9999/",
        headers=auth_user_headers,
    )
    assert response.status_code == 404
