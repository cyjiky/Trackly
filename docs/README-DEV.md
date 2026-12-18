# README-DEV

### Create venv enviroment

```shell
# Windows
python -m venv venv
venv\Scripts\activate

# MacOs
python3 -m venv .venv
source .venv/bin/activate
```

### Install environments

```shell
# Install poetry
pip install poetry

# Install dependencies from pyproject.toml
poetry install
```

### How to use FastAPI

```shell
# Run server
poetry run uvicorn main:app --reload
```

Swagger UI: http://127.0.0.1:8000/docs

### Environment variables

Copy [.env.example](../.env.example) to `.env` before running the project

App settings are loaded from `.env` via [core/config.py](../core/config.py):

- Prefix: `APP_CONFIG__`
- Nested delimiter: `__`
- Case insensitive (`case_sensitive=False`)
- Unknown variables are ignored (`extra='ignore'`), so `POSTGRES_*` and `PGADMIN_*` for Docker can stay in the same `.env`

Naming format: `APP_CONFIG__SECTION__FIELD`

```env
# settings.db.url (use localhost locally, pg inside Docker)
APP_CONFIG__DB__URL="postgresql+asyncpg://user:password@localhost:5432/trackly"

# settings.db.echo (1 or 0)
APP_CONFIG__DB__ECHO=1

# settings.run.port
APP_CONFIG__RUN__PORT=8000
```

### DTOs

Write DTOs following [Pydantic Docs](https://pydantic.dev/docs/validation/latest/get-started/).
Before adding new schemas, check [api/dtos/base.py](../api/dtos/base.py) and reuse `BaseDTO` and mixins where they fit:

```python
class BaseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class IdMixin(BaseModel):
    id: int


class TimestampMixin(BaseModel):
    created_at: datetime
    updated_at: datetime


class DeleteMixin(BaseModel):
    deleted_at: datetime | None = None
```

Structure:

```text
api/dtos/
├── tasks/
│   ├── task_categories_dtos
│   └── task_dtos
├── workspace/
│   ├── workspace_dtos
│   └── workspace_members_dtos
├── base
├── habit_dtos
├── user_dtos
└── workspace_dtos
```

### ORM Models

Important rules:

- Do not define `id` manually when using `IntIdMixin` (it is provided by the mixin)
- Do not define `__tablename__` unless needed - `Base` generates it automatically:

```python
class Base(DeclarativeBase):
    __abstract__ = True

    @declared_attr.directive
    def __tablename__(cls) -> str:
        return camel_case_to_snake_case(cls.__name__)
```

- Reuse mixins from `core/models/mixins/` (`IntIdMixin`, `CreatedAtMixin`, `UpdatedAtMixin`, `DeletedAtMixin`)
- Use `if TYPE_CHECKING:` for cross-model type hints to avoid circular imports
- Export every new model in [core/models/**init**.py](../core/models/__init__.py) so Alembic can detect it

Example:

```python
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..users import User
    from ..workspace import Workspace
    from .tasks import Task

class TaskCategory(IntIdMixin, CreatedAtMixin, UpdatedAtMixin, DeletedAtMixin, Base):
    pass
```

Structure:

```text
core/models/
├── mixins/
│   ├── created_at
│   ├── deleted_at
│   ├── int_id
│   └── updated_at
├── task/
│   ├── task_categories
│   └── tasks
├── workspace/
│   ├── workspace_members
│   └── workspaces
├── base
├── db_helper
├── habits
└── users
```

### Alembic

Database migrations are configured in [alembic.ini](../alembic.ini) and [alembic/env.py](../alembic/env.py)
Make sure new models are imported in [core/models/**init**.py](../core/models/__init__.py) before generating a migration

```shell
# Generate migration from model changes
poetry run alembic revision --autogenerate -m "create all tables"

# Apply migrations
poetry run alembic upgrade head

# Rollback last migration
poetry run alembic downgrade -1
```

### API

The `api/` directory contains `routes/`, `crud/`, `dtos/`, and shared helpers (`dependencies.py`, `pagination.py`, `path_params.py`).

#### Routes

Follow the routing structure in [api/routes/](../api/routes/):

- Keep endpoint handlers thin and move database logic to [api/crud/](../api/crud/)
- Name every router instance `router` (see [api/routes/task_routes/](../api/routes/task_routes/) as a reference)
- Set `tags=[...]` at the package router level (for example, in `task_routes/__init__.py`) and add tags in sub-files only when needed to avoid duplicates
- Register new domain routers in [api/routes/**init**.py](../api/routes/__init__.py) using prefixes from [core/config.py](../core/config.py)

```python
from fastapi import APIRouter

router = APIRouter()
```

Structure:

```text
api/routes/
├── habit_routes/
├── task_routes/
├── workspace_routes/
├── olap_routes.py
├── user_routes.py
└── __init__.py
```

#### CRUD

Database queries and business operations live in [api/crud/](../api/crud/).
Detailed guidelines are still in progress - suggestions are welcome.

#### DTOs

Reuse `BaseDTO` and mixins from [api/dtos/base.py](../api/dtos/base.py) (see the `DTOs` section above for examples).

Structure:

```text
api/dtos/
├── habits/
├── olap/
├── tasks/
├── workspace/
├── base.py
├── user_dtos.py
└── __init__.py
```

### Authorization

Authentication uses OAuth2 Password Flow (`OAuth2PasswordBearer`) with asymmetric `RS256` JWT tokens and `bcrypt` password hashing.

#### Setup

Before using auth endpoints, generate an RSA key pair in `certs/` (see [auth/README.md](../auth/README.md)):

```shell
mkdir certs
openssl genrsa -out certs/private.pem 2048
openssl rsa -in certs/private.pem -outform PEM -pubout -out certs/public.pem
```

`certs/` is gitignored. JWT settings live in `JWTConfig` in [core/config.py](../core/config.py) and can be overridden via `.env` (`APP_CONFIG__AUTH_JWT__*`):

- `private_key_path`: `certs/private.pem` (signs tokens)
- `public_key_path`: `certs/public.pem` (verifies tokens)
- `algorithm`: `RS256`
- `ttl_minutes`: `15` (access token lifetime)

#### Flow and endpoints

- `POST /api/users/` - open registration endpoint (`UserCreateDTO` takes plaintext `password`, 8-72 chars; `create_user` in [api/crud/users.py](../api/crud/users.py) hashes it with `bcrypt` into `User.password_hash`)
- `POST /api/auth/login` - login via `application/x-www-form-urlencoded` form (`username` and `password`); `username` accepts either `email` or `nickname`; returns `TokenInfo` (`access_token`, `token_type: "Bearer"`)
- `GET /api/auth/me` - returns the authenticated user (`UserResponseDTO`)
- Protected routes require the `Authorization: Bearer <access_token>` header

#### Using auth in routes

Reuse the dependencies from [api/dependencies.py](../api/dependencies.py):

- `CurrentUserId` (`int`) - validates the JWT, checks that the user exists in DB, and returns `user.id` (use `_: CurrentUserId` when you only need to require auth)
- `CurrentAuthUser` (`User`) - returns the full `User` ORM object
- `CurrentTokenPayload` (`dict`) - returns the decoded JWT payload (`sub`, `email`, `iat`, `exp`)
- `ValidatedAuthUser` (`User`) - validates login form credentials (used in [api/routes/auth_routes.py](../api/routes/auth_routes.py))
- `raise_forbidden()` - raises `403 Forbidden` when checking resource ownership

Example:

```python
from api.dependencies import CurrentUserId, SessionDependency, TaskById, raise_forbidden


@router.delete('/{task_id}/', status_code=status.HTTP_204_NO_CONTENT)
async def delete_task(
    session: SessionDependency,
    task: TaskById,
    user_id: CurrentUserId,
) -> None:
    if task.creator_id != user_id:
        raise_forbidden()
    await crud.delete_task(session=session, task=task)
```

#### Swagger UI authorization

1. Create a user via `POST /api/users/`:

```json
{
    "name": "Ivan",
    "nickname": "ivan_dev",
    "phone_number": null,
    "email": "ivan@example.com",
    "timezone": "Etc/UTC",
    "password": "my_strong_password"
}
```

2. Open `Authorize` in Swagger UI (`/docs`).
3. Fill only `username` (`email` or `nickname`) and `password`, then click `Authorize` and `Close`.

Notes:

- Leave `client_id`, `client_secret`, and `Client credentials location` untouched - they are part of the standard OAuth2 form in Swagger UI and are not used by Trackly
- Access tokens expire after 15 minutes (`ttl_minutes`); when protected routes return `401`, log out in `Authorize` and sign in again

Structure:

```text
auth/
├── utils/
│   ├── jwt_utils.py
│   └── password.py
├── token_dto.py
├── README.md
└── __init__.py
```

References: 
- [FastAPI OAuth2 + JWT](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/)
- [PyJWT RS256](https://pyjwt.readthedocs.io/en/latest/usage.html#encoding-decoding-tokens-with-rs256-rsa)

### Project structure

```text
Trackly/
├── api/
│   ├── dtos/          # Pydantic schemas
│   └── routes/        # FastAPI routers
├── core/
│   ├── models/        # SQLAlchemy models, base.py, db_helper.py
│   └── config.py      # App and DB settings
├── docs/
│   ├── diagram
│   ├── README-DEV
│   └── README
├── .env.example
├── Containerfile
├── docker-compose.yml
├── main.py
├── poetry.lock
├── pyproject.toml
└── README.md
```

### Docs

- [Poetry](https://python-poetry.org/docs/)
- [pyproject.toml](https://python-poetry.org/docs/pyproject/)
- [FastAPI](https://fastapi.tiangolo.com/)
- [PostgreSQL](https://www.postgresql.org/docs/)
- [PostgreSQL + FastAPI](https://fastapi.tiangolo.com/tutorial/sql-databases/)
- [SQLAlchemy](https://docs.sqlalchemy.org/en/20/)
- [SQLAlchemy ORM](https://docs.sqlalchemy.org/en/20/orm/quickstart.html)
- [Alembic](https://alembic.sqlalchemy.org/en/latest/cookbook.html)
- [Pydantic](https://pydantic.dev/docs/validation/latest/get-started/)
- [PyJWT](https://pyjwt.readthedocs.io/en/latest/usage.html#encoding-decoding-tokens-with-rs256-rsa)
- [FastAPI OAuth2 + JWT](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/)