import pytest

from api.crud import users as users_crud
from api.dependencies import user_by_id
from api.dtos import UserCreateDTO, UserUpdateDTO
from auth import validate_password
from core.exceptions import NotFoundError
from core.models import User
from conftest import MockAsyncSession


@pytest.mark.asyncio
async def test_crud_create_and_get_user(db_mock: MockAsyncSession) -> None:
    user_in = UserCreateDTO(
        nickname="john_doe",
        email="john@example.com",
        password="secret_password",
    )
    created = await users_crud.create_user(session=db_mock, user_in=user_in)

    assert created.id == 1
    assert created.timezone == "Etc/UTC"
    assert created.password_hash != "secret_password"
    assert validate_password("secret_password", created.password_hash) is True
    assert await users_crud.get_user(session=db_mock, user_id=created.id) is created
    assert db_mock.commit_count == 1


@pytest.mark.asyncio
async def test_crud_get_user_by_email_and_nickname(
    db_mock: MockAsyncSession,
    seeded_user: User,
) -> None:
    assert (
        await users_crud.get_user_by_email(session=db_mock, email=seeded_user.email)
        is seeded_user
    )
    assert (
        await users_crud.get_user_by_email(session=db_mock, email="none@example.com")
        is None
    )
    assert (
        await users_crud.get_user_by_nickname(
            session=db_mock,
            nickname=seeded_user.nickname,
        )
        is seeded_user
    )
    assert (
        await users_crud.get_user_by_nickname(session=db_mock, nickname="ghost")
        is None
    )


@pytest.mark.asyncio
async def test_crud_authenticate_user(
    db_mock: MockAsyncSession,
    seeded_user: User,
) -> None:
    assert (
        await users_crud.authenticate_user(
            session=db_mock,
            username=seeded_user.email,
            password="strongpassword123",
        )
        is seeded_user
    )
    assert (
        await users_crud.authenticate_user(
            session=db_mock,
            username=seeded_user.nickname,
            password="strongpassword123",
        )
        is seeded_user
    )
    assert (
        await users_crud.authenticate_user(
            session=db_mock,
            username=seeded_user.email,
            password="wrong_password",
        )
        is None
    )
    assert (
        await users_crud.authenticate_user(
            session=db_mock,
            username="unknown",
            password="strongpassword123",
        )
        is None
    )


@pytest.mark.asyncio
async def test_crud_get_all_users(
    db_mock: MockAsyncSession,
    seeded_user: User,
    other_user: User,
) -> None:
    users = await users_crud.get_all_users(session=db_mock)
    assert [u.id for u in users] == [seeded_user.id, other_user.id]


@pytest.mark.asyncio
async def test_crud_update_user_partial_password_and_empty_skips_commit(
    db_mock: MockAsyncSession,
    seeded_user: User,
) -> None:
    unchanged = await users_crud.update_user(
        session=db_mock,
        user=seeded_user,
        user_update=UserUpdateDTO(),
        partial=True,
    )
    assert unchanged is seeded_user
    assert db_mock.commit_count == 0

    old_hash = seeded_user.password_hash
    updated = await users_crud.update_user(
        session=db_mock,
        user=seeded_user,
        user_update=UserUpdateDTO(name="Alice New", password="new_password_123"),
        partial=True,
    )
    assert updated.name == "Alice New"
    assert updated.password_hash != old_hash
    assert validate_password("new_password_123", updated.password_hash) is True
    assert db_mock.commit_count == 1


@pytest.mark.asyncio
async def test_crud_delete_user(
    db_mock: MockAsyncSession,
    seeded_user: User,
) -> None:
    await users_crud.delete_user(session=db_mock, user=seeded_user)

    assert await db_mock.get(User, seeded_user.id) is None
    assert db_mock.commit_count == 1


@pytest.mark.asyncio
async def test_user_by_id_not_found(db_mock: MockAsyncSession) -> None:
    with pytest.raises(NotFoundError) as exc_info:
        await user_by_id(user_id=999, session=db_mock)
    assert exc_info.value.status_code == 404
