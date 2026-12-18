"""Shared fixtures: tests run against a real Postgres test database.

The test database URL is read from ``APP_CONFIG__TEST_DB__URL`` (environment
first, then ``.env``). The database is created if missing, its schema is
rebuilt from the models once per run, and every table is truncated (with
identities restarted) before each test, so ids always start at 1.

The app gets a fresh ``AsyncSession`` per request, exactly like
``db_helper.session_getter`` in production; tests use their own session
(``db_session`` / ``session``) to seed and inspect data.
"""

import asyncio
import os
from collections.abc import AsyncIterator, Iterator
from contextlib import contextmanager
from datetime import UTC, date, datetime, time
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from dotenv import dotenv_values
import httpx
import pytest
import pytest_asyncio
from sqlalchemy import URL, event, make_url, text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import Session
from sqlalchemy.pool import NullPool

BASE_DIR = Path(__file__).resolve().parent.parent
_DOTENV = dotenv_values(BASE_DIR / ".env")
_DEFAULT_TEST_DB_URL = "postgresql+asyncpg://test:test@localhost:5434/trackly-test"


def _env(name: str) -> str | None:
    return os.environ.get(name) or _DOTENV.get(name)


def _resolve_test_db_url() -> URL:
    url = make_url(_env("APP_CONFIG__TEST_DB__URL") or _DEFAULT_TEST_DB_URL)

    # Every table is dropped and truncated during the run: never touch the main DB
    main_url = _env("APP_CONFIG__DB__URL")
    if main_url:
        main = make_url(main_url)
        if (main.host, main.port, main.database) == (url.host, url.port, url.database):
            raise pytest.UsageError(
                "APP_CONFIG__TEST_DB__URL points at the main database "
                f"{url.database!r}; use a separate test database."
            )
    if "test" not in (url.database or "").lower():
        raise pytest.UsageError(
            f"Refusing to run tests on database {url.database!r}: "
            "its name must contain 'test'."
        )
    return url


TEST_DB_URL = _resolve_test_db_url()

# Point the app's own settings at the test DB before they are imported, so
# nothing in the test process can reach the main database by accident.
os.environ["APP_CONFIG__DB__URL"] = TEST_DB_URL.render_as_string(hide_password=False)

from auth import hash_password, issue_jwt  # noqa: E402
from core.config import settings  # noqa: E402
from core.models import (  # noqa: E402
    Base,
    HabitCompletions,
    Habits,
    HabitsCategories,
    HabitWeekday,
    Task,
    TaskCategory,
    User,
    Weekdays,
    Workspace,
    WorkspaceMembers,
    db_helper,
)
from main import app  # noqa: E402

AUTH_URL = f"{settings.api.prefix}{settings.api.auth}"
USERS_URL = f"{settings.api.prefix}{settings.api.users}/"
TASKS_URL = f"{settings.api.prefix}{settings.api.tasks}/"
TASK_CATEGORIES_URL = f"{settings.api.prefix}{settings.api.tasks}/category/"
HABITS_URL = f"{settings.api.prefix}{settings.api.habits}/"
HABIT_CATEGORIES_URL = f"{settings.api.prefix}{settings.api.habits}/category"
HABIT_COMPLETIONS_URL = f"{settings.api.prefix}{settings.api.habits}/completion"
OLAP_URL = f"{settings.api.prefix}{settings.api.olap}"

# Lookup tables are filled once per run (like their migrations do) and kept
_LOOKUP_TABLES = {Weekdays.__tablename__}
_ALL_TABLES = ", ".join(
    f'"{t.name}"' for t in Base.metadata.sorted_tables if t.name not in _LOOKUP_TABLES
)
WEEKDAY_NAMES = (
    "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday",
)


# ---------- Database lifecycle ----------


async def _prepare_test_database() -> None:
    """Create the test database if needed and rebuild its schema from the models."""
    admin_engine = create_async_engine(
        TEST_DB_URL.set(database="postgres"),
        poolclass=NullPool,
        isolation_level="AUTOCOMMIT",
    )
    try:
        async with admin_engine.connect() as conn:
            exists = await conn.scalar(
                text("SELECT 1 FROM pg_database WHERE datname = :name"),
                {"name": TEST_DB_URL.database},
            )
            if not exists:
                quoted = TEST_DB_URL.database.replace('"', '""')
                await conn.execute(text(f'CREATE DATABASE "{quoted}"'))
    finally:
        await admin_engine.dispose()

    engine = create_async_engine(TEST_DB_URL, poolclass=NullPool)
    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
            await conn.run_sync(Base.metadata.create_all)
            # Same rows as the 1NF habits migration inserts
            await conn.execute(
                text("INSERT INTO weekdays (weekday, name) VALUES (:weekday, :name)"),
                [
                    {"weekday": number, "name": name}
                    for number, name in enumerate(WEEKDAY_NAMES, start=1)
                ],
            )
    finally:
        await engine.dispose()


@pytest.fixture(scope="session")
def _test_database() -> None:
    """Once per run, and only if some test needs the database."""
    asyncio.run(_prepare_test_database())


@pytest_asyncio.fixture
async def db_engine(_test_database: None) -> AsyncIterator[AsyncEngine]:
    # NullPool: pytest-asyncio gives each test its own event loop, and asyncpg
    # connections cannot be reused across loops.
    engine = create_async_engine(TEST_DB_URL, poolclass=NullPool, hide_parameters=True)
    async with engine.begin() as conn:
        await conn.execute(text(f"TRUNCATE TABLE {_ALL_TABLES} RESTART IDENTITY CASCADE"))
    yield engine
    await engine.dispose()


@pytest.fixture
def session_factory(db_engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    # Same options as db_helper.session_factory
    return async_sessionmaker(bind=db_engine, autoflush=False, expire_on_commit=False)


@pytest_asyncio.fixture
async def db_session(
    session_factory: async_sessionmaker[AsyncSession],
) -> AsyncIterator[AsyncSession]:
    """The test's own session, for seeding data and checking results."""
    async with session_factory() as session:
        yield session


@pytest.fixture
def session(db_session: AsyncSession) -> AsyncSession:
    """Old name of ``db_session``, kept so existing tests keep working."""
    return db_session


@pytest_asyncio.fixture
async def client_fastAPI(
    session_factory: async_sessionmaker[AsyncSession],
) -> AsyncIterator[httpx.AsyncClient]:
    """Async test client; every request gets its own session on the test DB.

    Like ``db_helper.session_getter``: CRUD functions only flush, and the
    request's session commits once at the end, or rolls back on an error.
    """

    async def _override_session() -> AsyncIterator[AsyncSession]:
        async with session_factory() as session:
            try:
                yield session
            except BaseException:
                await session.rollback()
                raise
            else:
                await session.commit()

    app.dependency_overrides[db_helper.session_getter] = _override_session
    transport = httpx.ASGITransport(app=app)
    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            yield client
    finally:
        app.dependency_overrides.clear()


# ---------- Commit counting ----------


class CommitCounter:
    def __init__(self) -> None:
        self.count = 0

    def _on_commit(self, session: Session) -> None:
        self.count += 1


@contextmanager
def count_commits() -> Iterator[CommitCounter]:
    """Count commits made by any session (test or app) inside the block.

    CRUD functions only flush, so a direct CRUD call commits nothing; a
    successful request commits once (in the session dependency).

    with count_commits() as commits:
        await client.patch(...)
    assert commits.count == 1
    """
    counter = CommitCounter()
    event.listen(Session, "after_commit", counter._on_commit)
    try:
        yield counter
    finally:
        event.remove(Session, "after_commit", counter._on_commit)


# ---------- Seeding helpers ----------


async def _save[T](session: AsyncSession, instance: T) -> T:
    session.add(instance)
    await session.commit()
    return instance


async def seed_user(
    session: AsyncSession,
    *,
    nickname: str = "alice_dev",
    email: str = "alice@example.com",
    password: str = "strongpassword123",
    name: str | None = "Alice",
    phone_number: str | None = "+380991112233",
    timezone: str = "Europe/Kyiv",
) -> User:
    return await _save(
        session,
        User(
            name=name,
            nickname=nickname,
            phone_number=phone_number,
            email=email,
            timezone=timezone,
            password_hash=hash_password(password),
        ),
    )


async def seed_workspace(
    session: AsyncSession,
    *,
    owner_id: int,
    name: str = "Team",
    description: str | None = None,
    status: str = "ACTIVE",
) -> Workspace:
    """Workspace plus its owner: a workspace_members row with role OWNER."""
    workspace = Workspace(name=name, description=description, status=status)
    session.add(workspace)
    await session.flush()
    session.add(
        WorkspaceMembers(workspace_id=workspace.id, user_id=owner_id, role="OWNER")
    )
    await session.commit()
    return workspace


async def seed_workspace_member(
    session: AsyncSession,
    *,
    workspace_id: int,
    user_id: int,
    role: str = "MEMBER",
    status: str = "ACTIVE",
) -> WorkspaceMembers:
    return await _save(
        session,
        WorkspaceMembers(
            workspace_id=workspace_id, user_id=user_id, role=role, status=status
        ),
    )


async def seed_task(
    session: AsyncSession,
    *,
    creator_id: int,
    name: str = "Write unit tests",
    description: str | None = "Cover task endpoints",
    assignee_id: int | None = None,
    workspace_id: int | None = None,
    category_id: int | None = None,
    timezone: str = "Etc/UTC",
    status: str = "OPEN",
    priority: int | None = 1,
    deadline: datetime | None = None,
    deleted_at: datetime | None = None,
) -> Task:
    return await _save(
        session,
        Task(
            creator_id=creator_id,
            assignee_id=assignee_id,
            workspace_id=workspace_id,
            category_id=category_id,
            name=name,
            description=description,
            timezone=timezone,
            status=status,
            priority=priority,
            deadline=deadline,
            deleted_at=deleted_at,
        ),
    )


async def seed_task_category(
    session: AsyncSession,
    *,
    creator_id: int,
    name: str = "Work",
    color: str = "#f8f8f8",
    workspace_id: int | None = None,
    deleted_at: datetime | None = None,
) -> TaskCategory:
    return await _save(
        session,
        TaskCategory(
            creator_id=creator_id,
            workspace_id=workspace_id,
            name=name,
            color=color,
            deleted_at=deleted_at,
        ),
    )


async def seed_habit_category(
    session: AsyncSession,
    *,
    user_id: int,
    name: str = "Health",
    color: str = "#fff9e2",
    deleted_at: datetime | None = None,
) -> HabitsCategories:
    return await _save(
        session,
        HabitsCategories(user_id=user_id, name=name, color=color, deleted_at=deleted_at),
    )


async def seed_habit(
    session: AsyncSession,
    *,
    creator_id: int,
    name: str = "Morning run",
    description: str | None = "5 km before work",
    category_id: int | None = None,
    timezone: str = "Etc/UTC",
    frequency_days: list[int] | None = None,
    status: str = "ACTIVE",
    start_day: date | None = None,
    end_day: date | None = None,
    deleted_at: datetime | None = None,
) -> Habits:
    return await _save(
        session,
        Habits(
            creator_id=creator_id,
            name=name,
            description=description,
            category_id=category_id,
            timezone=timezone,
            # frequency_days is read-only now: the days are habit_weekdays rows
            weekdays=[
                HabitWeekday(weekday=day)
                for day in sorted(frequency_days or [1, 2, 3, 4, 5, 6, 7])
            ],
            status=status,
            start_day=start_day,
            end_day=end_day,
            deleted_at=deleted_at,
        ),
    )


async def seed_habit_completion(
    session: AsyncSession,
    *,
    habit_id: int,
    completed_on: date = date(2026, 12, 1),
    status: str = "COMPLETED",
    actual_value: int | None = None,
    note: str | None = None,
) -> HabitCompletions:
    """Completion at 08:00 UTC on ``completed_on``.

    habit_completions has no local_timestamp column anymore: the day comes
    from completed_at.
    """
    return await _save(
        session,
        HabitCompletions(
            habit_id=habit_id,
            completed_at=datetime.combine(completed_on, time(8, 0), tzinfo=UTC),
            status=status,
            actual_value=actual_value,
            note=note,
        ),
    )


async def seed_task_load_scenario(
    session: AsyncSession, *, owner: User, member: User
) -> tuple[Workspace, User]:
    """Workspace for the task-load OLAP query; returns it and a third member.

    Members: owner (OWNER, added by seed_workspace), member (ACTIVE),
    archived (ARCHIVED, no name).
    Expected rows for the workspace:
        owner:    assigned 3, created 2
        member:   assigned 1, created 2
        archived: assigned 0, created 1
    average assigned = 4 / 3
    """
    archived = await seed_user(
        session,
        nickname="carol_dev",
        email="carol@example.com",
        name=None,
        phone_number=None,
    )
    workspace = await seed_workspace(session, owner_id=owner.id, name="Load WS")
    other_workspace = await seed_workspace(session, owner_id=owner.id, name="Other WS")

    await seed_workspace_member(session, workspace_id=workspace.id, user_id=member.id)
    await seed_workspace_member(
        session, workspace_id=workspace.id, user_id=archived.id, status="ARCHIVED"
    )
    await seed_workspace_member(session, workspace_id=other_workspace.id, user_id=member.id)

    ws = workspace.id
    # Assigned to owner: 3 live (2 created by member, 1 by owner) + 1 soft-deleted
    await seed_task(session, creator_id=member.id, assignee_id=owner.id, workspace_id=ws)
    await seed_task(session, creator_id=member.id, assignee_id=owner.id, workspace_id=ws)
    await seed_task(session, creator_id=owner.id, assignee_id=owner.id, workspace_id=ws)
    await seed_task(
        session,
        creator_id=owner.id,
        assignee_id=owner.id,
        workspace_id=ws,
        deleted_at=datetime(2026, 12, 1, tzinfo=UTC),
    )
    # Assigned to member: 1, created by owner
    await seed_task(session, creator_id=owner.id, assignee_id=member.id, workspace_id=ws)
    # Unassigned, created by the archived member
    await seed_task(session, creator_id=archived.id, workspace_id=ws)
    # Other workspace and personal tasks must not count
    await seed_task(
        session, creator_id=member.id, assignee_id=member.id, workspace_id=other_workspace.id
    )
    await seed_task(session, creator_id=owner.id, assignee_id=owner.id)

    return workspace, archived


# ---------- Auth ----------


def auth_headers(user: User) -> dict[str, str]:
    token_info = issue_jwt(user_id=user.id, email=user.email)
    return {"Authorization": f"{token_info.token_type} {token_info.access_token}"}


@pytest.fixture(scope="session", autouse=True)
def jwt_test_keys(tmp_path_factory: pytest.TempPathFactory) -> Iterator[None]:
    """Generate an ephemeral RSA-2048 keypair once per test session."""
    certs_dir = tmp_path_factory.mktemp("certs")
    private_key_path = certs_dir / "private.pem"
    public_key_path = certs_dir / "public.pem"

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    private_key_path.write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.TraditionalOpenSSL,
            serialization.NoEncryption(),
        )
    )
    public_key_path.write_bytes(
        key.public_key().public_bytes(
            serialization.Encoding.PEM,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        )
    )

    orig_private = settings.auth_jwt.private_key_path
    orig_public = settings.auth_jwt.public_key_path
    settings.auth_jwt.private_key_path = private_key_path
    settings.auth_jwt.public_key_path = public_key_path
    try:
        yield
    finally:
        settings.auth_jwt.private_key_path = orig_private
        settings.auth_jwt.public_key_path = orig_public


# ---------- Data fixtures ----------


@pytest_asyncio.fixture
async def seeded_user(db_session: AsyncSession) -> User:
    return await seed_user(db_session)


@pytest.fixture
def auth_user_headers(seeded_user: User) -> dict[str, str]:
    return auth_headers(seeded_user)


@pytest_asyncio.fixture
async def other_user(db_session: AsyncSession) -> User:
    return await seed_user(
        db_session,
        nickname="bob_dev",
        email="bob@example.com",
        name="Bob",
        phone_number=None,
    )


@pytest.fixture
def other_user_headers(other_user: User) -> dict[str, str]:
    return auth_headers(other_user)


@pytest_asyncio.fixture
async def seeded_workspace(db_session: AsyncSession, seeded_user: User) -> Workspace:
    return await seed_workspace(db_session, owner_id=seeded_user.id)


@pytest_asyncio.fixture
async def seeded_task(db_session: AsyncSession, seeded_user: User) -> Task:
    return await seed_task(db_session, creator_id=seeded_user.id)


@pytest_asyncio.fixture
async def seeded_category(db_session: AsyncSession, seeded_user: User) -> TaskCategory:
    return await seed_task_category(db_session, creator_id=seeded_user.id)


@pytest_asyncio.fixture
async def seeded_habit_category(db_session: AsyncSession, seeded_user: User) -> HabitsCategories:
    return await seed_habit_category(db_session, user_id=seeded_user.id)


@pytest_asyncio.fixture
async def seeded_habit(db_session: AsyncSession, seeded_user: User) -> Habits:
    return await seed_habit(db_session, creator_id=seeded_user.id)


@pytest_asyncio.fixture
async def seeded_completion(db_session: AsyncSession, seeded_habit: Habits) -> HabitCompletions:
    return await seed_habit_completion(db_session, habit_id=seeded_habit.id)
