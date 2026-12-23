import pytest

from app.core.config import Settings
from app.services.abuse_controls import consume_rate_limit as consume_rate_limit_real


class PgReportProtection:
    __slots__ = ("settings", "calls")

    def __init__(self, settings, calls):
        self.settings = settings
        self.calls = calls

    def __repr__(self):
        return "<PgReportProtection settings=<redacted> calls=<redacted>>"


@pytest.fixture
def pg_report_protection(monkeypatch):
    settings = Settings(
        _env_file=None,
        rate_limit_hash_secret="lecortar-local-postgres-test-only-secret",
        lead_rate_limit_requests=1000,
    )
    assert settings.rate_limit_hash_secret is not None
    calls = []

    def consume_rate_limit(session, configured, scope, ip):
        calls.append((scope, ip))
        return consume_rate_limit_real(session, configured, scope, ip)

    monkeypatch.setattr("app.api.v1.reports.get_settings", lambda: settings)
    monkeypatch.setattr("app.api.v1.reports.consume_rate_limit", consume_rate_limit)
    return PgReportProtection(settings, calls)
