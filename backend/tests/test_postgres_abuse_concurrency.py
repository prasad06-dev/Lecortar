"""PostgreSQL-only concurrency guarantees; run with the dedicated local test URL."""

import os
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from decimal import Decimal
from threading import Barrier
from uuid import uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from app.core.config import Settings
from app.models import LlmDailyBudget, LlmReservation
from app.services.abuse_controls import consume_rate_limit, reserve_llm_budget

pytestmark = pytest.mark.postgres


@pytest.fixture
def pg_sessions():
    url = os.getenv("LECORTAR_TEST_DATABASE_URL")
    if not url:
        pytest.skip("Run from configured PowerShell with LECORTAR_TEST_DATABASE_URL")
    parsed = make_url(url)
    if parsed.database != "lecortar_test" or parsed.host not in {"localhost", "127.0.0.1", "::1"}:
        pytest.fail("Only local lecortar_test is permitted")
    engine = create_engine(
        parsed.set(drivername="postgresql+psycopg"), pool_size=12, max_overflow=0
    )
    yield sessionmaker(engine, expire_on_commit=False)
    engine.dispose()


def _parallel(factory, count, operation):
    barrier = Barrier(count)

    def run(index):
        with factory() as session:
            barrier.wait()
            return operation(session, index)

    with ThreadPoolExecutor(max_workers=count) as pool:
        return list(pool.map(run, range(count)))


def test_postgres_concurrent_first_use_rate_limit_exact_limit(pg_sessions):
    # A full-width IPv6 test address avoids collisions with persisted test windows.
    ip = f"2001:db8::{uuid4()}"
    settings = Settings(
        _env_file=None, rate_limit_hash_secret="pg-test-only-secret", llm_rate_limit_requests=4
    )
    results = _parallel(
        pg_sessions,
        12,
        lambda session, _: _consume(session, settings, ip),
    )
    assert results.count("accepted") == 4
    assert results.count("limited") == 8


def _consume(session, settings, ip):
    try:
        consume_rate_limit(session, settings, "intake", ip)
    except HTTPException as exc:
        assert exc.status_code == 429
        return "limited"
    return "accepted"


def test_postgres_concurrent_existing_rate_limit_window_is_exact(pg_sessions):
    # Seed and concurrent phase share this unique address, isolated from prior runs.
    ip = f"2001:db8::{uuid4()}"
    settings = Settings(
        _env_file=None, rate_limit_hash_secret="pg-test-only-secret", llm_rate_limit_requests=4
    )
    with pg_sessions() as session:
        consume_rate_limit(session, settings, "intake", ip)
        consume_rate_limit(session, settings, "intake", ip)
    results = _parallel(pg_sessions, 8, lambda session, _: _consume(session, settings, ip))
    assert results.count("accepted") == 2
    assert results.count("limited") == 6


def test_postgres_concurrent_budget_reservations_never_exceed_five(pg_sessions):
    day = datetime(2098, 1, 1, tzinfo=UTC)
    results = _parallel(
        pg_sessions,
        12,
        lambda session, _: _reserve(session, Decimal("1.250000"), day),
    )
    assert results.count("accepted") == 4
    assert results.count("limited") == 8
    with pg_sessions() as session:
        budget = session.get(LlmDailyBudget, "2098-01-01")
        assert budget is not None
        assert budget.reserved_usd + budget.spent_usd <= Decimal("5.000000")
        ids = session.scalars(
            select(LlmReservation.id).where(LlmReservation.day_utc == "2098-01-01")
        ).all()
        assert len(ids) == 4
        session.query(LlmReservation).filter(LlmReservation.day_utc == "2098-01-01").delete()
        session.delete(budget)
        session.commit()


def _reserve(session, amount, day):
    try:
        reserve_llm_budget(session, amount, now=day)
    except HTTPException as exc:
        assert exc.status_code == 429
        return "limited"
    return "accepted"
