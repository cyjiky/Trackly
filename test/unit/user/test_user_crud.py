import pytest

from api.crud import users as users_crud
from api.dependencies import user_by_id
from api.dtos import UserCreateDTO, UserUpdateDTO
from auth import validate_password
from core.exceptions import NotFoundError
from core.models import User
from conftest import count_commits
from sqlalchemy.ext.asyncio import AsyncSession


@pytest.mark.asyncio
async def test_crud_create_and_get_user(session: AsyncSession) -> None:
    user_in = UserCreateDTO(
        nickname="john_doe",
        email="john@example.com",
        password="secret_password",
    )
    with count_commits() as commits:
        created = await users_crud.create_user(session=session, user_in=user_in)

    assert created.id == 1
    assert created.timezone == "Etc/UTC"
    assert created.password_hash != "secret_password"
    assert validate_password("secret_password", created.password_hash) is True
    assert await users_crud.get_user(session=session, user_id=created.id) is created
    assert commits.count == 0  # CRUD only flushes


@pytest.mark.asyncio
async def test_crud_get_user_by_email_and_nickname(
    session: AsyncSession,
    seeded_user: User,
) -> None:
    assert (
        await users_crud.get_user_by_email(session=session, email=seeded_user.email)
        is seeded_user
    )
    assert (
        await users_crud.get_user_by_email(session=session, email="none@example.com")
        is None
    )
    assert (
        await users_crud.get_user_by_nickname(
            session=session,
            nickname=seeded_user.nickname,
        )
        is seeded_user
    )
    assert (
        await users_crud.get_user_by_nickname(session=session, nickname="ghost") is None
    )


@pytest.mark.asyncio
async def test_crud_authenticate_user(
    session: AsyncSession,
    seeded_user: User,
) -> None:
    assert (
        await users_crud.authenticate_user(
            session=session,
            username=seeded_user.email,
            password="strongpassword123",
        )
        is seeded_user
    )
    assert (
        await users_crud.authenticate_user(
            session=session,
            username=seeded_user.nickname,
            password="strongpassword123",
        )
        is seeded_user
    )
    assert (
        await users_crud.authenticate_user(
            session=session,
            username=seeded_user.email,
            password="wrong_password",
        )
        is None
    )
    assert (
        await users_crud.authenticate_user(
            session=session,
            username="unknown",
            password="strongpassword123",
        )
        is None
    )


@pytest.mark.asyncio
async def test_crud_get_all_users(
    session: AsyncSession,
    seeded_user: User,
    other_user: User,
) -> None:
    users = await users_crud.get_all_users(session=session)
    assert [u.id for u in users] == [seeded_user.id, other_user.id]


@pytest.mark.asyncio
async def test_crud_update_user_partial_password_and_empty_is_noop(
    session: AsyncSession,
    seeded_user: User,
) -> None:
    old_hash = seeded_user.password_hash
    with count_commits() as commits:
        unchanged = await users_crud.update_user(
            session=session,
            user=seeded_user,
            user_update=UserUpdateDTO(),
            partial=True,
        )
        assert unchanged is seeded_user
        assert commits.count == 0

        updated = await users_crud.update_user(
            session=session,
            user=seeded_user,
            user_update=UserUpdateDTO(name="Alice New", password="new_password_123"),
            partial=True,
        )
    assert updated.name == "Alice New"
    assert updated.password_hash != old_hash
    assert validate_password("new_password_123", updated.password_hash) is True
    assert commits.count == 0  # CRUD only flushes


@pytest.mark.asyncio
async def test_crud_delete_user(
    session: AsyncSession,
    seeded_user: User,
) -> None:
    with count_commits() as commits:
        await users_crud.delete_user(session=session, user=seeded_user)

    assert await session.get(User, seeded_user.id) is None
    assert commits.count == 0  # CRUD only flushes


@pytest.mark.asyncio
async def test_user_by_id_not_found(session: AsyncSession) -> None:
    with pytest.raises(NotFoundError) as exc_info:
        await user_by_id(user_id=999, session=session)
    assert exc_info.value.status_code == 404
