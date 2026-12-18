import pytest

from api.crud import tasks_category as categories_crud
from api.dependencies import task_category_by_id
from api.dtos import TaskCategoryCreateDTO, TaskCategoryUpdateDTO
from core.exceptions import NotFoundError
from core.models import TaskCategory, User, Workspace
from conftest import count_commits, seed_task_category, seed_workspace
from sqlalchemy.ext.asyncio import AsyncSession


@pytest.mark.asyncio
async def test_crud_create_and_get_task_category(
    session: AsyncSession,
    seeded_user: User,
    seeded_workspace: Workspace,
) -> None:
    cat_in = TaskCategoryCreateDTO(
        name="Study", color="#112233", workspace_id=seeded_workspace.id
    )
    with count_commits() as commits:
        created = await categories_crud.create_task_category(
            session=session,
            creator_id=seeded_user.id,
            task_category_in=cat_in,
        )

    assert created.id == 1
    assert created.creator_id == seeded_user.id
    assert created.name == "Study"
    assert created.color == "#112233"
    assert created.workspace_id == seeded_workspace.id
    assert (
        await categories_crud.get_task_category(
            session=session,
            task_category_id=created.id,
        )
        is created
    )
    assert commits.count == 0  # CRUD only flushes


@pytest.mark.asyncio
async def test_crud_get_all_task_categories_filters_and_pagination(
    session: AsyncSession,
    seeded_user: User,
    other_user: User,
) -> None:
    ws1 = await seed_workspace(session, owner_id=seeded_user.id, name="WS 1")
    ws2 = await seed_workspace(session, owner_id=seeded_user.id, name="WS 2")
    await seed_task_category(session, creator_id=seeded_user.id, name="C1", workspace_id=ws1.id)
    await seed_task_category(session, creator_id=other_user.id, name="C2", workspace_id=ws1.id)
    await seed_task_category(session, creator_id=seeded_user.id, name="C3", workspace_id=ws2.id)
    await seed_task_category(session, creator_id=seeded_user.id, name="C4", workspace_id=ws1.id)

    by_creator = await categories_crud.get_all_task_categories(
        session=session,
        creator_id=seeded_user.id,
    )
    assert [c.name for c in by_creator] == ["C1", "C3", "C4"]

    by_workspace = await categories_crud.get_all_task_categories(
        session=session,
        workspace_id=ws1.id,
    )
    assert [c.name for c in by_workspace] == ["C1", "C2", "C4"]

    combined_paged = await categories_crud.get_all_task_categories(
        session=session,
        creator_id=seeded_user.id,
        workspace_id=ws1.id,
        offset=1,
        limit=1,
    )
    assert [c.name for c in combined_paged] == ["C4"]


@pytest.mark.asyncio
async def test_crud_update_task_category_partial(
    session: AsyncSession,
    seeded_category: TaskCategory,
) -> None:
    with count_commits() as commits:
        updated = await categories_crud.update_task_category(
            session=session,
            user_id=seeded_category.creator_id,
            task_category=seeded_category,
            task_category_update=TaskCategoryUpdateDTO(name="Urgent", color="#FF0000"),
            partial=True,
        )

    assert updated.name == "Urgent"
    assert updated.color == "#FF0000"
    assert commits.count == 0  # CRUD only flushes


@pytest.mark.asyncio
async def test_crud_delete_task_category(
    session: AsyncSession,
    seeded_category: TaskCategory,
) -> None:
    with count_commits() as commits:
        await categories_crud.delete_task_category(
            session=session,
            task_category=seeded_category,
        )

    assert await session.get(TaskCategory, seeded_category.id) is None
    assert commits.count == 0  # CRUD only flushes


@pytest.mark.asyncio
async def test_task_category_by_id_not_found(session: AsyncSession) -> None:
    with pytest.raises(NotFoundError) as exc_info:
        await task_category_by_id(category_id=999, session=session)
    assert exc_info.value.status_code == 404
