import os
from collections.abc import AsyncIterator, Iterator
from pathlib import Path
from typing import Any

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
import httpx
import pytest
import pytest_asyncio
from sqlalchemy.exc import IntegrityError

# Fallback DB URL when running tests without a local .env file
if not Path(".env").exists():
    os.environ.setdefault(
        "APP_CONFIG__DB__URL", "postgresql+asyncpg://test:test@localhost:5432/test"
    )

from auth import hash_password, issue_jwt
from core.config import settings
from core.models import Task, TaskCategory, User, db_helper
from main import app
from utils import utc_now

AUTH_URL = f"{settings.api.prefix}{settings.api.auth}"
USERS_URL = f"{settings.api.prefix}{settings.api.users}/"
TASKS_URL = f"{settings.api.prefix}{settings.api.tasks}/"
TASK_CATEGORIES_URL = f"{settings.api.prefix}{settings.api.tasks}/category/"


class _ScalarResult:
    """Minimal stand-in for SQLAlchemy ScalarResult returned by session.scalars()."""

    def __init__(self, items: list[Any]) -> None:
        self._items = items

    def all(self) -> list[Any]:
        return list(self._items)


class MockAsyncSession:
    """Minimal in-memory replacement for SQLAlchemy AsyncSession.

    Allows real CRUD functions, dependencies, JWT auth, Pydantic DTOs, and error
    handlers to execute end-to-end through a single dependency override.
    """

    def __init__(self) -> None:
        self._tables: dict[type[Any], dict[int, Any]] = {
            User: {},
            Task: {},
            TaskCategory: {},
        }
        self._next_ids: dict[type[Any], int] = {
            User: 1,
            Task: 1,
            TaskCategory: 1,
        }
        self._pending_add: list[Any] = []
        self._pending_delete: list[Any] = []
        self.commit_count = 0

    def _insert(self, instance: Any) -> Any:
        model = type(instance)
        table = self._tables[model]
        now = utc_now()
        if getattr(instance, "id", None) is None:
            instance.id = self._next_ids[model]
            self._next_ids[model] += 1
        if getattr(instance, "created_at", None) is None:
            instance.created_at = now
        if getattr(instance, "updated_at", None) is None:
            instance.updated_at = now
        if hasattr(model, "deleted_at") and not hasattr(instance, "deleted_at"):
            instance.deleted_at = None
        table[instance.id] = instance
        return instance

    def seed_user(
        self,
        *,
        nickname: str = "alice_dev",
        email: str = "alice@example.com",
        password: str = "strongpassword123",
        name: str | None = "Alice",
        phone_number: str | None = "+380991112233",
        timezone: str = "Europe/Kyiv",
    ) -> User:
        user = User(
            name=name,
            nickname=nickname,
            phone_number=phone_number,
            email=email,
            timezone=timezone,
            password_hash=hash_password(password),
        )
        return self._insert(user)

    def seed_task(
        self,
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
        deadline: Any = None,
        deleted_at: Any = None,
    ) -> Task:
        task = Task(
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
        )
        return self._insert(task)

    def seed_task_category(
        self,
        *,
        creator_id: int,
        name: str = "Work",
        color: str = "#f8f8f8",
        workspace_id: int | None = None,
        deleted_at: Any = None,
    ) -> TaskCategory:
        category = TaskCategory(
            creator_id=creator_id,
            workspace_id=workspace_id,
            name=name,
            color=color,
            deleted_at=deleted_at,
        )
        return self._insert(category)

    def _raise_unique_violation(self, constraint_name: str) -> None:
        pg_err = Exception(constraint_name)
        pg_err.constraint_name = constraint_name
        orig = Exception(
            f"duplicate key value violates unique constraint {constraint_name}"
        )
        orig.sqlstate = "23505"
        orig.__cause__ = pg_err
        raise IntegrityError("INSERT INTO users ...", {}, orig)

    def _check_user_unique_constraints(self, candidate: User) -> None:
        for existing in self._tables[User].values():
            if existing.id == candidate.id:
                continue
            if existing.email == candidate.email:
                self._raise_unique_violation("uq_users_email")
            if existing.nickname == candidate.nickname:
                self._raise_unique_violation("uq_users_nickname")
            if (
                candidate.phone_number
                and existing.phone_number == candidate.phone_number
            ):
                self._raise_unique_violation("uq_users_phone_number")

    def _query_rows(self, stmt: Any) -> list[Any]:
        entity = stmt.column_descriptions[0]["entity"]
        compiled = stmt.compile()
        sql = str(compiled)
        params = compiled.params
        rows = [self._tables[entity][oid] for oid in sorted(self._tables[entity])]

        if entity is User:
            email_val = next(
                (v for k, v in params.items() if k.startswith("email")), None
            )
            nickname_val = next(
                (v for k, v in params.items() if k.startswith("nickname")), None
            )
            if email_val is not None or nickname_val is not None:
                rows = [
                    u
                    for u in rows
                    if (email_val is not None and u.email == email_val)
                    or (nickname_val is not None and u.nickname == nickname_val)
                ]
        else:
            id_val = next((v for k, v in params.items() if k.startswith("id")), None)
            creator_val = next(
                (v for k, v in params.items() if k.startswith("creator_id")), None
            )
            workspace_val = next(
                (v for k, v in params.items() if k.startswith("workspace_id")), None
            )
            if id_val is not None:
                rows = [r for r in rows if r.id == id_val]
            if creator_val is not None:
                rows = [r for r in rows if r.creator_id == creator_val]
            if workspace_val is not None:
                rows = [r for r in rows if r.workspace_id == workspace_val]
            if "deleted_at IS NULL" in sql:
                rows = [r for r in rows if r.deleted_at is None]

        offset = getattr(stmt, "_offset", None) or 0
        limit = getattr(stmt, "_limit", None)
        rows = rows[offset:]
        if limit is not None:
            rows = rows[:limit]
        return rows

    def add(self, instance: Any) -> None:
        self._pending_add.append(instance)

    async def get(self, model: type[Any], ident: int) -> Any | None:
        return self._tables[model].get(ident)

    async def scalar(self, stmt: Any) -> Any | None:
        rows = self._query_rows(stmt)
        return rows[0] if rows else None

    async def scalars(self, stmt: Any) -> _ScalarResult:
        return _ScalarResult(self._query_rows(stmt))

    async def delete(self, instance: Any) -> None:
        self._pending_delete.append(instance)

    async def commit(self) -> None:
        now = utc_now()
        try:
            for item in self._pending_add:
                if isinstance(item, User):
                    self._check_user_unique_constraints(item)
            for user in self._tables[User].values():
                self._check_user_unique_constraints(user)

            for item in self._pending_add:
                self._insert(item)
                item.updated_at = now

            for item in self._pending_delete:
                self._tables[type(item)].pop(item.id, None)

            self.commit_count += 1
        finally:
            self._pending_add.clear()
            self._pending_delete.clear()

    async def refresh(self, instance: Any) -> None:
        if getattr(instance, "updated_at", None) is None:
            instance.updated_at = utc_now()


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


@pytest.fixture
def db_mock() -> Iterator[MockAsyncSession]:
    yield MockAsyncSession()


@pytest_asyncio.fixture
async def client_fastAPI(db_mock: MockAsyncSession) -> AsyncIterator[httpx.AsyncClient]:
    """Async test client whose endpoints receive the mocked AsyncSession."""

    async def _override_session() -> AsyncIterator[MockAsyncSession]:
        yield db_mock

    app.dependency_overrides[db_helper.session_getter] = _override_session
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
    app.dependency_overrides.clear()


@pytest.fixture
def seeded_user(db_mock: MockAsyncSession) -> User:
    return db_mock.seed_user()


@pytest.fixture
def auth_user_headers(seeded_user: User) -> dict[str, str]:
    return auth_headers(seeded_user)


@pytest.fixture
def other_user(db_mock: MockAsyncSession) -> User:
    return db_mock.seed_user(
        nickname="bob_dev",
        email="bob@example.com",
        name="Bob",
        phone_number=None,
    )


@pytest.fixture
def other_user_headers(other_user: User) -> dict[str, str]:
    return auth_headers(other_user)


@pytest.fixture
def seeded_task(db_mock: MockAsyncSession, seeded_user: User) -> Task:
    return db_mock.seed_task(creator_id=seeded_user.id)


@pytest.fixture
def seeded_category(db_mock: MockAsyncSession, seeded_user: User) -> TaskCategory:
    return db_mock.seed_task_category(creator_id=seeded_user.id)
