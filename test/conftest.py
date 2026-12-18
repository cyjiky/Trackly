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
from core.models import User, db_helper
from main import app
from utils import utc_now

AUTH_URL = f"{settings.api.prefix}{settings.api.auth}"
USERS_URL = f"{settings.api.prefix}{settings.api.users}/"


class _ScalarResult:
    """Minimal stand-in for SQLAlchemy ScalarResult returned by session.scalars()."""

    def __init__(self, items: list[User]) -> None:
        self._items = items

    def all(self) -> list[User]:
        return list(self._items)


class MockAsyncSession:
    """Minimal in-memory replacement for SQLAlchemy AsyncSession.

    Allows real CRUD functions, dependencies, JWT auth, Pydantic DTOs, and error
    handlers to execute end-to-end through a single dependency override.
    """

    def __init__(self) -> None:
        self._users: dict[int, User] = {}
        self._pending_add: list[User] = []
        self._pending_delete: list[User] = []
        self._next_id = 1
        self.commit_count = 0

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
        now = utc_now()
        user = User(
            id=self._next_id,
            name=name,
            nickname=nickname,
            phone_number=phone_number,
            email=email,
            timezone=timezone,
            password_hash=hash_password(password),
            created_at=now,
            updated_at=now,
        )
        self._users[user.id] = user
        self._next_id += 1
        return user

    def _raise_unique_violation(self, constraint_name: str) -> None:
        pg_err = Exception(constraint_name)
        pg_err.constraint_name = constraint_name
        orig = Exception(
            f"duplicate key value violates unique constraint {constraint_name}"
        )
        orig.sqlstate = "23505"
        orig.__cause__ = pg_err
        raise IntegrityError("INSERT INTO users ...", {}, orig)

    def _check_unique_constraints(self, candidate: User) -> None:
        for existing in self._users.values():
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

    def add(self, instance: User) -> None:
        self._pending_add.append(instance)

    async def get(self, model: type[User], ident: int) -> User | None:
        assert model is User
        return self._users.get(ident)

    async def scalar(self, stmt: Any) -> User | None:
        params = stmt.compile().params
        email_val = next((v for k, v in params.items() if k.startswith("email")), None)
        nickname_val = next(
            (v for k, v in params.items() if k.startswith("nickname")), None
        )

        for user in self._users.values():
            if email_val is not None and user.email == email_val:
                return user
            if nickname_val is not None and user.nickname == nickname_val:
                return user
        return None

    async def scalars(self, stmt: Any) -> _ScalarResult:
        return _ScalarResult([self._users[uid] for uid in sorted(self._users)])

    async def delete(self, instance: User) -> None:
        self._pending_delete.append(instance)

    async def commit(self) -> None:
        now = utc_now()
        try:
            for user in self._pending_add:
                self._check_unique_constraints(user)
            for user in self._users.values():
                self._check_unique_constraints(user)

            for user in self._pending_add:
                if getattr(user, "id", None) is None:
                    user.id = self._next_id
                    self._next_id += 1
                if getattr(user, "created_at", None) is None:
                    user.created_at = now
                user.updated_at = now
                self._users[user.id] = user

            for user in self._pending_delete:
                self._users.pop(user.id, None)

            self.commit_count += 1
        finally:
            self._pending_add.clear()
            self._pending_delete.clear()

    async def refresh(self, instance: User) -> None:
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
