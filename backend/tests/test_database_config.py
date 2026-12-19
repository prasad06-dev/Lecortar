import pytest

from app.core.config import get_settings
from app.db.session import _database_url


def test_missing_database_url_fails_explicitly(monkeypatch) -> None:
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
