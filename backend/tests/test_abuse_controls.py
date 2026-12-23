import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
from starlette.requests import Request

from app.core.config import Settings
from app.db.base import Base
from app.llm.config import OpenRouterConfig
from app.models import LlmDailyBudget, LlmReservation, RateLimitWindow
from app.services import intake as intake_service
from app.services.abuse_controls import (
    cleanup_rate_limit_windows,
    client_ip,
    consume_rate_limit,
    reconcile_llm_budget,
    release_llm_reservation,
    reserve_llm_budget,
)


@pytest.fixture
def abuse_sessions():
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    Base.metadata.create_all(engine)
    try:
        yield engine
    finally:
        Base.metadata.drop_all(engine)
        engine.dispose()


def test_budget_settlement_duplicate_release_and_utc_reset(abuse_sessions):
    now = datetime(2026, 12, 22, 23, 59, tzinfo=UTC)
    with Session(abuse_sessions) as session:
        reservation = reserve_llm_budget(session, Decimal("3.000000"), now=now)
        reconcile_llm_budget(session, reservation, Decimal("1.250000"))
        reconcile_llm_budget(session, reservation, Decimal("1.25"))
        with pytest.raises(HTTPException):
            reconcile_llm_budget(session, reservation, Decimal("1.50"))
        released = reserve_llm_budget(session, Decimal("2.000000"), now=now)
        release_llm_reservation(session, released)
        day2 = reserve_llm_budget(session, Decimal("5.000000"), now=now + timedelta(minutes=2))
        assert session.get(LlmReservation, day2).day_utc == "2026-12-23"
        old = session.get(LlmDailyBudget, "2026-12-22")
        assert old.spent_usd == Decimal("1.250000")
        assert old.reserved_usd == Decimal("0.000000")


def test_budget_reservation_rollback_does_not_poison_next_reservation(abuse_sessions):
    with Session(abuse_sessions) as session:
        with pytest.raises(HTTPException):
            reserve_llm_budget(session, Decimal("5.000001"))
        reservation = reserve_llm_budget(session, Decimal("1.000000"))
        assert session.get(LlmReservation, reservation).status == "reserved"


def test_rate_window_cleanup_is_bounded_and_keeps_active_rows(abuse_sessions):
    now = datetime(2026, 12, 22, tzinfo=UTC)
    with Session(abuse_sessions) as session:
        for i in range(4):
            session.add(
                RateLimitWindow(
                    key_hash=f"old-{i}", window_start=now - timedelta(days=8), request_count=1
                )
            )
        session.add(RateLimitWindow(key_hash="active", window_start=now, request_count=1))
        session.commit()
        assert cleanup_rate_limit_windows(session, now=now, batch_size=2) == 2
        assert cleanup_rate_limit_windows(session, now=now, batch_size=2) == 2
        assert cleanup_rate_limit_windows(session, now=now, batch_size=2) == 0
        keys = set(session.scalars(select(RateLimitWindow.key_hash)))
        assert keys == {"active"}


def test_rate_limit_returns_429_at_limit(abuse_sessions):
    settings = Settings(
        _env_file=None, rate_limit_hash_secret="test-secret", llm_rate_limit_requests=2
    )
    with Session(abuse_sessions) as session:
        consume_rate_limit(session, settings, "intake", "192.0.2.10")
        consume_rate_limit(session, settings, "intake", "192.0.2.10")
        with pytest.raises(HTTPException) as exc:
            consume_rate_limit(session, settings, "intake", "192.0.2.10")
        assert exc.value.status_code == 429


def test_rate_limit_scopes_have_independent_configured_counters(abuse_sessions):
    settings = Settings(
        _env_file=None,
        rate_limit_hash_secret="test-secret",
        llm_rate_limit_requests=4,
        auth_rate_limit_requests=2,
        lead_rate_limit_requests=3,
    )
    with Session(abuse_sessions) as session:
        for _ in range(2):
            consume_rate_limit(session, settings, "auth", "192.0.2.11")
        for _ in range(3):
            consume_rate_limit(session, settings, "lead", "192.0.2.11")
        for _ in range(4):
            consume_rate_limit(session, settings, "intake", "192.0.2.11")

        for scope in ("auth", "lead", "intake"):
            with pytest.raises(HTTPException) as exc:
                consume_rate_limit(session, settings, scope, "192.0.2.11")
            assert exc.value.status_code == 429


def test_auth_rate_limit_setting_defaults_loads_from_environment_and_validates_bounds(monkeypatch):
    assert Settings(_env_file=None).auth_rate_limit_requests == 10
    monkeypatch.setenv("AUTH_RATE_LIMIT_REQUESTS", "6")
    assert Settings(_env_file=None).auth_rate_limit_requests == 6
    with pytest.raises(ValueError):
        Settings(_env_file=None, auth_rate_limit_requests=0)
    with pytest.raises(ValueError):
        Settings(_env_file=None, auth_rate_limit_requests=10001)


def test_forwarded_client_ip_is_used_only_for_explicitly_trusted_peer():
    headers = [(b"x-forwarded-for", b"198.51.100.8, 10.0.0.2")]

    def request(peer):
        return Request(
            {
                "type": "http",
                "method": "GET",
                "path": "/",
                "headers": headers,
                "client": (peer, 12345),
                "server": ("testserver", 80),
            }
        )

    trusted = Settings(_env_file=None, trusted_proxy_ips="10.0.0.1, 10.0.0.2")
    untrusted = Settings(_env_file=None, trusted_proxy_ips="10.0.0.1")
    assert client_ip(request("10.0.0.2"), trusted) == "198.51.100.8"
    assert client_ip(request("203.0.113.4"), untrusted) == "203.0.113.4"


def _llm_settings():
    return Settings(
        _env_file=None,
        llm_enabled=True,
        openrouter_model="test/provider-model",
        llm_input_usd_per_million_tokens=Decimal("1"),
        llm_output_usd_per_million_tokens=Decimal("2"),
    )


def _configure_llm(monkeypatch):
    settings = _llm_settings()
    config = OpenRouterConfig(
        True, "openrouter", "unit-key", "test/provider-model", "https://openrouter.ai/api/v1", 5
    )
    monkeypatch.setattr(intake_service, "get_settings", lambda: settings)
    monkeypatch.setattr(intake_service, "openrouter_config", lambda _settings: config)


def test_successful_openrouter_usage_settles_actual_cost(abuse_sessions, monkeypatch):
    _configure_llm(monkeypatch)
    extraction = {"evidence": {}}
    monkeypatch.setattr(
        "app.llm.client.httpx.post",
        lambda *_args, **_kwargs: SimpleNamespace(
            status_code=200,
            json=lambda: {
                "usage": {"cost": "0.001250"},
                "choices": [{"message": {"content": json.dumps(extraction)}}],
            },
        ),
    )
    with Session(abuse_sessions) as session:
        intake_service.parse_description_with_llm("brief", session=session)
        budget = session.get(LlmDailyBudget, datetime.now(UTC).date().isoformat())
        assert budget.spent_usd == Decimal("0.001250")
        assert budget.reserved_usd == Decimal("0.000000")


@pytest.mark.parametrize("status", [400, 401, 403, 404, 422, 429])
def test_definite_openrouter_rejection_releases_reservation(abuse_sessions, monkeypatch, status):
    _configure_llm(monkeypatch)
    monkeypatch.setattr(
        "app.llm.client.httpx.post", lambda *_args, **_kwargs: SimpleNamespace(status_code=status)
    )
    with Session(abuse_sessions) as session:
        intake_service.parse_description_with_llm("brief", session=session)
        budget = session.get(LlmDailyBudget, datetime.now(UTC).date().isoformat())
        reservation = session.query(LlmReservation).one()
        assert reservation.status == "released"
        assert budget.reserved_usd == Decimal("0.000000")
        assert budget.spent_usd == Decimal("0.000000")


@pytest.mark.parametrize("failure", ["timeout", "connect", "server"])
def test_ambiguous_openrouter_failure_retains_reservation(abuse_sessions, monkeypatch, failure):
    import httpx

    _configure_llm(monkeypatch)
    if failure == "timeout":
        error = httpx.ReadTimeout("timeout")
    elif failure == "connect":
        error = httpx.ConnectError("connection interrupted")
    else:
        error = None

    if error is not None:

        def post(*_args, **_kwargs):
            raise error
    else:

        def post(*_args, **_kwargs):
            return SimpleNamespace(status_code=500)

    monkeypatch.setattr("app.llm.client.httpx.post", post)
    with Session(abuse_sessions) as session:
        intake_service.parse_description_with_llm("brief", session=session)
        budget = session.get(LlmDailyBudget, datetime.now(UTC).date().isoformat())
        reservation = session.query(LlmReservation).one()
        assert reservation.status == "reserved"
        assert budget.reserved_usd == reservation.reserved_usd > 0
