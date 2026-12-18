FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    POETRY_VIRTUALENVS_CREATE=false \
    POETRY_NO_INTERACTION=1

WORKDIR /app

RUN pip install --no-cache-dir "poetry>=2.0.0,<3.0.0"

COPY pyproject.toml poetry.lock README.md ./
RUN poetry install --only main --no-ansi

COPY . .

EXPOSE 8000

CMD ["sh", "-c", "mkdir -p certs && ([ -f certs/private.pem ] || (openssl genrsa -out certs/private.pem 2048 && openssl rsa -in certs/private.pem -outform PEM -pubout -out certs/public.pem)) && alembic upgrade head && uvicorn main:app --host 0.0.0.0 --port 8000 --reload"]
