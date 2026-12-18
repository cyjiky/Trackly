import pytest

from api.crud import tasks as tasks_crud
from api.dependencies import task_by_id
from api.dtos import TaskCreateDTO, TaskUpdateDTO
from core.exceptions import NotFoundError
from core.models import Task, User
from conftest import count_commits, seed_task
from sqlalchemy.ext.asyncio import AsyncSession


@pytest.mark.asyncio
async def test_crud_create_and_get_task(
    session: AsyncSession,
    seeded_user: User,
) -> None:
    task_in = TaskCreateDTO(name="Build API", description="Implement tasks")
    with count_commits() as commits:
        created = await tasks_crud.create_task(
            session=session,
            user_id=seeded_user.id,
            task_in=task_in,
        )

    assert created.id == 1
    assert created.creator_id == seeded_user.id
    assert created.status == "OPEN"
    assert created.timezone == "Etc/UTC"
    assert created.deleted_at is None
    assert await tasks_crud.get_task(session=session, task_id=created.id) is created
    assert commits.count == 0  # CRUD only flushes


@pytest.mark.asyncio
async def test_crud_get_task_respects_include_deleted(
    session: AsyncSession,
    seeded_task: Task,
) -> None:
    await tasks_crud.delete_task(session=session, task=seeded_task, hard=False)
    # Soft delete does not flush: commit like the request's session dependency does
    await session.commit()

    assert await tasks_crud.get_task(session=session, task_id=seeded_task.id) is None
    found = await tasks_crud.get_task(
        session=session,
        task_id=seeded_task.id,
        include_deleted=True,
    )
    assert found is seeded_task


@pytest.mark.asyncio
async def test_crud_get_tasks_filter_and_pagination(
    session: AsyncSession,
    seeded_user: User,
    other_user: User,
) -> None:
    await seed_task(session, creator_id=seeded_user.id, name="T1")
    await seed_task(session, creator_id=other_user.id, name="T2")
    await seed_task(session, creator_id=seeded_user.id, name="T3")
    await seed_task(session, creator_id=seeded_user.id, name="T4")

    alice_tasks = await tasks_crud.get_tasks(session=session, creator_id=seeded_user.id)
    assert [t.name for t in alice_tasks] == ["T1", "T3", "T4"]

    paged = await tasks_crud.get_tasks(
        session=session,
        creator_id=seeded_user.id,
        offset=1,
        limit=1,
    )
    assert [t.name for t in paged] == ["T3"]


@pytest.mark.asyncio
async def test_crud_update_task_partial_and_empty_is_noop(
    session: AsyncSession,
    seeded_task: Task,
) -> None:
    with count_commits() as commits:
        unchanged = await tasks_crud.update_task(
            session=session,
            user_id=seeded_task.creator_id,
            task=seeded_task,
            task_update=TaskUpdateDTO(),
            partial=True,
        )
        assert unchanged is seeded_task
        assert commits.count == 0

        updated = await tasks_crud.update_task(
            session=session,
            user_id=seeded_task.creator_id,
            task=seeded_task,
            task_update=TaskUpdateDTO(status="IN_PROGRESS", priority=3),
            partial=True,
        )
    assert updated.status == "IN_PROGRESS"
    assert updated.priority == 3
    assert commits.count == 0  # CRUD only flushes


@pytest.mark.asyncio
async def test_crud_soft_delete_is_idempotent(
    session: AsyncSession,
    seeded_task: Task,
) -> None:
    with count_commits() as commits:
        await tasks_crud.delete_task(session=session, task=seeded_task, hard=False)
        first_deleted_at = seeded_task.deleted_at
        assert first_deleted_at is not None
        assert commits.count == 0  # CRUD only flushes

        await tasks_crud.delete_task(session=session, task=seeded_task, hard=False)
    assert seeded_task.deleted_at == first_deleted_at
    assert commits.count == 0  # CRUD only flushes


@pytest.mark.asyncio
async def test_crud_hard_delete_removes_task(
    session: AsyncSession,
    seeded_task: Task,
) -> None:
    with count_commits() as commits:
        await tasks_crud.delete_task(session=session, task=seeded_task, hard=True)

    assert await session.get(Task, seeded_task.id) is None
    assert commits.count == 0  # CRUD only flushes


@pytest.mark.asyncio
async def test_task_by_id_not_found_and_soft_deleted(
    session: AsyncSession,
    seeded_task: Task,
) -> None:
    with pytest.raises(NotFoundError) as exc_info:
        await task_by_id(task_id=999, session=session)
    assert exc_info.value.status_code == 404

    await tasks_crud.delete_task(session=session, task=seeded_task, hard=False)
    await session.commit()
    with pytest.raises(NotFoundError) as exc_info:
        await task_by_id(task_id=seeded_task.id, session=session)
    assert exc_info.value.status_code == 404
