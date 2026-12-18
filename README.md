# Trackly

Асинхронний REST API бекенд для трекінгу звичок, управління завданнями та командної роботи у спільних просторах (Workspaces)

## Основні можливості

- Управління завданнями та категоріями - створення, фільтрація, пагінація, пріоритети, дедлайни, soft/hard delete, перевірка прав власника
- Трекінг звичок - звички, категорії та історія виконань
- Спільні простори (Workspaces) - командна робота, ролі та учасники
- Авторизація - OAuth2 Password Flow, JWT (RS256) та хешування паролів через bcrypt
- Аналітика (OLAP) - звіти по виконаннях звичок і навантаженню учасників
- Обробка помилок і логування - єдиний JSON-формат помилок і UTC-логи

## Технологічний стек

- Python 3.12+ (Docker-образ `python:3.13-slim`)
- FastAPI, Uvicorn
- PostgreSQL 16, SQLAlchemy 2 (async), asyncpg
- Alembic
- Pydantic v2, pydantic-settings
- PyJWT (RS256), bcrypt, python-multipart
- pytest, pytest-asyncio, httpx
- Poetry, Docker, Docker Compose, pgAdmin 4

## Налаштування

### 1. Клонування та встановлення залежностей

```bash
git clone https://github.com/cyjiky/Trackly.git
cd Trackly
pip install poetry
poetry install
```

### 2. Змінні середовища

Скопіюйте [.env.example](.env.example) у `.env` та вкажіть свої дані:

```bash
# Linux / macOS
cp .env.example .env

# Windows (PowerShell)
Copy-Item .env.example .env
```

Приклад основних змінних:

```env
POSTGRES_DB=trackly
POSTGRES_USER=postgres
POSTGRES_PASSWORD=postgres
POSTGRES_PORT=5432
TEMP_HOST=localhost

APP_CONFIG__DB__URL="postgresql+asyncpg://${POSTGRES_USER}:${POSTGRES_PASSWORD}@${TEMP_HOST}:${POSTGRES_PORT}/${POSTGRES_DB}"
APP_CONFIG__DB__ECHO=1
APP_CONFIG__AUTH_JWT__TTL_MINUTES=15
```

### 3. Генерація RSA-ключів для JWT

Папка `certs/` додана у `.gitignore`, тому ключі потрібно створити локально (детальніше у [auth/README.md](auth/README.md)):

```bash
mkdir certs
openssl genrsa -out certs/private.pem 2048
openssl rsa -in certs/private.pem -outform PEM -pubout -out certs/public.pem
```

### 4. База даних і міграції

```bash
docker compose up -d pg
poetry run alembic upgrade head
```

## Запуск додатку

Локально:

```bash
poetry run uvicorn main:app --reload
```

Через Docker:

```bash
docker compose up --build
```

Адреси після запуску:

- API: http://127.0.0.1:8000
- Swagger UI: http://127.0.0.1:8000/docs
- ReDoc: http://127.0.0.1:8000/redoc
- pgAdmin (Docker): http://127.0.0.1:5050

Для входу у Swagger UI створіть користувача через `POST /api/users/`, натисніть `Authorize` і введіть `username` (`email` або `nickname`) та `password`. Поля `client_id` і `client_secret` залишайте порожніми.

## Запуск тестів

Налаштування `pytest` знаходяться у [pyproject.toml](pyproject.toml). Юніт-тести працюють без запущеного PostgreSQL.

```bash
# Усі тести
poetry run pytest -v

# Лише unit-тести
poetry run pytest test/unit -v

# Окремі модулі
poetry run pytest test/unit/user -v
poetry run pytest test/unit/tasks -v
poetry run pytest test/unit/test_auth.py -v
```

## Структура проєкту

```shell
Trackly/
├── alembic/                    # міграції БД
├── api/
│   ├── crud/                   # запити до БД (users, tasks, habits, workspaces, olap)
│   ├── dtos/                   # Pydantic-схеми
│   ├── routes/                 # FastAPI-роутери
│   ├── dependencies.py         # залежності (сесія БД, OAuth2/JWT, пошук сутностей)
│   ├── exception_handling.py   # обробники помилок
│   ├── pagination.py           # пагінація
│   └── path_params.py          # валідатори path/query параметрів
├── auth/
│   ├── utils/                  # утиліти JWT (RS256) і bcrypt
│   ├── token_dto.py            # схема TokenInfo
│   └── README.md               # документація авторизації
├── core/
│   ├── models/                 # SQLAlchemy ORM-моделі та db_helper
│   ├── config.py               # конфігурація проєкту
│   └── exceptions.py           # кастомні винятки
├── docs/
│   ├── scenarios/              # Gherkin-сценарії
│   ├── CONTRIBUTIONS.md        # внесок команди
│   ├── diagram.mmd             # ER-діаграма БД
│   └── README-DEV.md           # довідник розробника
├── test/
│   ├── unit/                   # unit-тести
│   ├── integration/            # інтеграційні тести
│   ├── conftest.py             # спільні фікстури
│   └── test_app.py             # тести запуску та OpenAPI
├── utils/                      # допоміжні функції
├── alembic.ini                 # конфігурація Alembic
├── Containerfile               # Docker-образ
├── docker-compose.yml          # app, PostgreSQL, pgAdmin
├── main.py                     # точка входу FastAPI
└── pyproject.toml              # залежності Poetry і конфіг pytest
```

Додаткова документація:

- [README-DEV.md](docs/README-DEV.md) - довідник розробника
- [README.md](auth/README.md) - налаштування авторизації та JWT
- [diagram.mmd](docs/diagram.mmd) - схема БД
- [scenarios/README.md](docs/scenarios/README.md) - Gherkin-сценарії
- [CONTRIBUTIONS.md](docs/CONTRIBUTIONS.md) - внесок команди та PR
