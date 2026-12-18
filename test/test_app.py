import httpx
import pytest

from core.models import db_helper
from main import app, lifespan


@pytest.mark.asyncio
async def test_lifespan_disposes_db_engine(monkeypatch: pytest.MonkeyPatch) -> None:
    disposed = False

    async def _fake_dispose() -> None:
        nonlocal disposed
        disposed = True

    monkeypatch.setattr(db_helper, "dispose", _fake_dispose)
    async with lifespan(app):
        assert not disposed
    assert disposed


@pytest.mark.asyncio
async def test_unknown_route_returns_404_envelope(
    client_fastAPI: httpx.AsyncClient,
) -> None:
    response = await client_fastAPI.get("/api/does-not-exist")
    assert response.status_code == 404
    body = response.json()
    assert "message" in body
    assert "details" in body


def test_openapi_schema_and_routes_registered() -> None:
    schema = app.openapi()
    schemes = schema["components"]["securitySchemes"]
    assert "OAuth2PasswordBearer" in schemes
    assert (
        schemes["OAuth2PasswordBearer"]["flows"]["password"]["tokenUrl"]
        == "/api/auth/login"
    )

    paths = schema["paths"]
    for expected in (
        "/api/auth/login",
        "/api/auth/me",
        "/api/users/",
        "/api/users/{user_id}/",
    ):
        assert expected in paths
