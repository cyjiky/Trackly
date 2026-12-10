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

### Docs

- [Poetry](https://python-poetry.org/docs/)
- [pyproject.toml](https://python-poetry.org/docs/pyproject/)
- [FastAPI](https://fastapi.tiangolo.com/)
- [PostgreSQL](https://www.postgresql.org/docs/)
- [PostgreSQL + FastAPI](https://fastapi.tiangolo.com/tutorial/sql-databases/)
- [SQLAlchemy](https://docs.sqlalchemy.org/en/20/)
- [SQLAlchemy ORM](https://docs.sqlalchemy.org/en/20/orm/quickstart.html)
