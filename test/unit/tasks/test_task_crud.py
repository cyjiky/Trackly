import pytest

from api.crud import tasks as tasks_crud
from api.dependencies import task_by_id
from api.dtos import TaskCreateDTO, TaskUpdateDTO
from core.exceptions import NotFoundError
from core.models import Task, User
from conftest import MockAsyncSession


@pytest.mark.asyncio
async def test_crud_create_and_get_task(
    db_mock: MockAsyncSession,
    seeded_user: User,
) -> None:
    task_in = TaskCreateDTO(name="Build API", description="Implement tasks")
    created = await tasks_crud.create_task(
        session=db_mock,
        user_id=seeded_user.id,
        task_in=task_in,
    )

    assert created.id == 1
    assert created.creator_id == seeded_user.id
    assert created.status == "OPEN"
    assert created.timezone == "Etc/UTC"
    assert created.deleted_at is None
    assert await tasks_crud.get_task(session=db_mock, task_id=created.id) is created
    assert db_mock.commit_count == 1


@pytest.mark.asyncio
async def test_crud_get_task_respects_include_deleted(
    db_mock: MockAsyncSession,
    seeded_task: Task,
) -> None:
    await tasks_crud.delete_task(session=db_mock, task=seeded_task, hard=False)

    assert await tasks_crud.get_task(session=db_mock, task_id=seeded_task.id) is None
    found = await tasks_crud.get_task(
        session=db_mock,
        task_id=seeded_task.id,
        include_deleted=True,
    )
    assert found is seeded_task


@pytest.mark.asyncio
async def test_crud_get_tasks_filter_and_pagination(
    db_mock: MockAsyncSession,
    seeded_user: User,
    other_user: User,
) -> None:
    db_mock.seed_task(creator_id=seeded_user.id, name="T1")
    db_mock.seed_task(creator_id=other_user.id, name="T2")
    db_mock.seed_task(creator_id=seeded_user.id, name="T3")
    db_mock.seed_task(creator_id=seeded_user.id, name="T4")

    alice_tasks = await tasks_crud.get_tasks(session=db_mock, creator_id=seeded_user.id)
    assert [t.name for t in alice_tasks] == ["T1", "T3", "T4"]

    paged = await tasks_crud.get_tasks(
        session=db_mock,
        creator_id=seeded_user.id,
        offset=1,
        limit=1,
    )
    assert [t.name for t in paged] == ["T3"]


@pytest.mark.asyncio
async def test_crud_update_task_partial_and_empty_skips_commit(
    db_mock: MockAsyncSession,
    seeded_task: Task,
) -> None:
    unchanged = await tasks_crud.update_task(
        session=db_mock,
        task=seeded_task,
        task_update=TaskUpdateDTO(),
        partial=True,
    )
    assert unchanged is seeded_task
    assert db_mock.commit_count == 0

    updated = await tasks_crud.update_task(
        session=db_mock,
        task=seeded_task,
        task_update=TaskUpdateDTO(status="IN_PROGRESS", priority=3),
        partial=True,
    )
    assert updated.status == "IN_PROGRESS"
    assert updated.priority == 3
    assert db_mock.commit_count == 1


@pytest.mark.asyncio
async def test_crud_soft_delete_is_idempotent(
    db_mock: MockAsyncSession,
    seeded_task: Task,
) -> None:
    await tasks_crud.delete_task(session=db_mock, task=seeded_task, hard=False)
    first_deleted_at = seeded_task.deleted_at
    assert first_deleted_at is not None
    assert db_mock.commit_count == 1

    await tasks_crud.delete_task(session=db_mock, task=seeded_task, hard=False)
    assert seeded_task.deleted_at == first_deleted_at
    assert db_mock.commit_count == 1


@pytest.mark.asyncio
async def test_crud_hard_delete_removes_task(
    db_mock: MockAsyncSession,
    seeded_task: Task,
) -> None:
    await tasks_crud.delete_task(session=db_mock, task=seeded_task, hard=True)

    assert await db_mock.get(Task, seeded_task.id) is None
    assert db_mock.commit_count == 1


@pytest.mark.asyncio
async def test_task_by_id_not_found_and_soft_deleted(
    db_mock: MockAsyncSession,
    seeded_task: Task,
) -> None:
    with pytest.raises(NotFoundError) as exc_info:
        await task_by_id(task_id=999, session=db_mock)
    assert exc_info.value.status_code == 404

    await tasks_crud.delete_task(session=db_mock, task=seeded_task, hard=False)
    with pytest.raises(NotFoundError) as exc_info:
        await task_by_id(task_id=seeded_task.id, session=db_mock)
    assert exc_info.value.status_code == 404
