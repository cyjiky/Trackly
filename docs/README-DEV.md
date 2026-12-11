# README-DEV

### Create venv enviroment 

```shell 
# Windows
python -m venv venv
venv\Scripts\activate

# MacOs
python3 -m venv .venv
source venv/bin/activate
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
