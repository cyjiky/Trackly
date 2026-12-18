import pytest

from api.crud import tasks_category as categories_crud
from api.dependencies import task_category_by_id
from api.dtos import TaskCategoryCreateDTO, TaskCategoryUpdateDTO
from core.exceptions import NotFoundError
from core.models import TaskCategory, User
from conftest import MockAsyncSession


@pytest.mark.asyncio
async def test_crud_create_and_get_task_category(
    db_mock: MockAsyncSession,
    seeded_user: User,
) -> None:
    cat_in = TaskCategoryCreateDTO(name="Study", color="#112233", workspace_id=5)
    created = await categories_crud.create_task_category(
        session=db_mock,
        creator_id=seeded_user.id,
        task_category_in=cat_in,
    )

    assert created.id == 1
    assert created.creator_id == seeded_user.id
    assert created.name == "Study"
    assert created.color == "#112233"
    assert created.workspace_id == 5
    assert (
        await categories_crud.get_task_category(
            session=db_mock,
            task_category_id=created.id,
        )
        is created
    )
    assert db_mock.commit_count == 1


@pytest.mark.asyncio
async def test_crud_get_all_task_categories_filters_and_pagination(
    db_mock: MockAsyncSession,
    seeded_user: User,
    other_user: User,
) -> None:
    db_mock.seed_task_category(creator_id=seeded_user.id, name="C1", workspace_id=1)
    db_mock.seed_task_category(creator_id=other_user.id, name="C2", workspace_id=1)
    db_mock.seed_task_category(creator_id=seeded_user.id, name="C3", workspace_id=2)
    db_mock.seed_task_category(creator_id=seeded_user.id, name="C4", workspace_id=1)

    by_creator = await categories_crud.get_all_task_categories(
        session=db_mock,
        creator_id=seeded_user.id,
    )
    assert [c.name for c in by_creator] == ["C1", "C3", "C4"]

    by_workspace = await categories_crud.get_all_task_categories(
        session=db_mock,
        workspace_id=1,
    )
    assert [c.name for c in by_workspace] == ["C1", "C2", "C4"]

    combined_paged = await categories_crud.get_all_task_categories(
        session=db_mock,
        creator_id=seeded_user.id,
        workspace_id=1,
        offset=1,
        limit=1,
    )
    assert [c.name for c in combined_paged] == ["C4"]


@pytest.mark.asyncio
async def test_crud_update_task_category_partial(
    db_mock: MockAsyncSession,
    seeded_category: TaskCategory,
) -> None:
    updated = await categories_crud.update_task_category(
        session=db_mock,
        task_category=seeded_category,
        task_category_update=TaskCategoryUpdateDTO(name="Urgent", color="#FF0000"),
        partial=True,
    )

    assert updated.name == "Urgent"
    assert updated.color == "#FF0000"
    assert db_mock.commit_count == 1


@pytest.mark.asyncio
async def test_crud_delete_task_category(
    db_mock: MockAsyncSession,
    seeded_category: TaskCategory,
) -> None:
    await categories_crud.delete_task_category(
        session=db_mock,
        task_category=seeded_category,
    )

    assert await db_mock.get(TaskCategory, seeded_category.id) is None
    assert db_mock.commit_count == 1


@pytest.mark.asyncio
async def test_task_category_by_id_not_found(db_mock: MockAsyncSession) -> None:
    with pytest.raises(NotFoundError) as exc_info:
        await task_category_by_id(category_id=999, session=db_mock)
    assert exc_info.value.status_code == 404
