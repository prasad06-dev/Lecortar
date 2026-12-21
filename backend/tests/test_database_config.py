import pytest

from app.core.config import Settings, get_settings
from app.db.session import _database_url


@pytest.fixture
def settings_without_dotenv(monkeypatch):
    monkeypatch.setitem(Settings.model_config, "env_file", None)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_missing_database_url_fails_explicitly(monkeypatch, settings_without_dotenv) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    get_settings.cache_clear()
    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        _database_url()
    get_settings.cache_clear()


def test_postgres_url_uses_psycopg_driver(monkeypatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@localhost/db")
    get_settings.cache_clear()
    assert _database_url() == "postgresql+psycopg://user:pass@localhost/db"
    get_settings.cache_clear()
