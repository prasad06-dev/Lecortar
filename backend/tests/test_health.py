import asyncio

from httpx import ASGITransport, AsyncClient

import pytest

from app.core.config import Settings, get_settings
from app.main import app


@pytest.fixture
def settings_without_dotenv(monkeypatch):
    monkeypatch.setitem(Settings.model_config, "env_file", None)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def _get(path: str):
    async def request():
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            return await client.get(path)

    return asyncio.run(request())


def test_health_reports_live_service() -> None:
    response = _get("/api/v1/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["service"] == "lecortar-api"


def test_health_reports_database_configuration(monkeypatch) -> None:
    get_settings.cache_clear()
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@localhost/db")
    response = _get("/api/v1/health")
    assert response.json()["database"] == "configured"
    get_settings.cache_clear()


def test_health_does_not_claim_database_is_configured(
    monkeypatch, settings_without_dotenv
) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    get_settings.cache_clear()
    response = _get("/api/v1/health")
    assert response.json()["database"] == "not_configured"
    get_settings.cache_clear()


def test_openapi_contains_versioned_health_contract() -> None:
    schema = _get("/openapi.json").json()
    assert "/api/v1/health" in schema["paths"]
    assert schema["info"]["title"] == "Lecortar API"
