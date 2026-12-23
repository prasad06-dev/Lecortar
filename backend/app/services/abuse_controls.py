from __future__ import annotations

import hashlib
import hmac
import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from fastapi import HTTPException, Request
from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models import LlmDailyBudget, LlmReservation, RateLimitWindow

DAILY_CAP = Decimal("5.000000")


def client_ip(request: Request, settings: Settings) -> str:
    peer = request.client.host if request.client else "unknown"
    trusted = {part.strip() for part in settings.trusted_proxy_ips.split(",") if part.strip()}
    if peer in trusted:
        forwarded = request.headers.get("x-forwarded-for", "").split(",", 1)[0].strip()
        if forwarded:
            return forwarded
    return peer


def consume_rate_limit(session: Session, settings: Settings, scope: str, ip: str) -> None:
    if not settings.rate_limit_hash_secret:
        raise HTTPException(503, "Request protection is unavailable; try again later.")
    digest = hmac.new(
        settings.rate_limit_hash_secret.get_secret_value().encode(),
        f"{scope}:{ip}".encode(),
        hashlib.sha256,
    ).hexdigest()
    now = datetime.now(UTC)
    width = settings.rate_limit_window_seconds
    start = datetime.fromtimestamp(int(now.timestamp()) // width * width, UTC)
    window_key = hashlib.sha256(f"{digest}:{start.isoformat()}".encode()).hexdigest()
    if scope == "intake":
        limit = settings.llm_rate_limit_requests
    elif scope == "auth":
        limit = settings.auth_rate_limit_requests
    else:
        limit = settings.lead_rate_limit_requests
    try:
        table = RateLimitWindow.__table__
        dialect = session.bind.dialect.name if session.bind else ""
        insert = (
            pg_insert if dialect == "postgresql" else sqlite_insert if dialect == "sqlite" else None
        )
        if insert is None:
            raise RuntimeError("Unsupported database for atomic request limiting")
        statement = (
            insert(table)
            .values(key_hash=window_key, window_start=start, request_count=1)
            .on_conflict_do_update(
                index_elements=[table.c.key_hash],
                set_={"request_count": table.c.request_count + 1},
                where=table.c.request_count < limit,
            )
            .returning(table.c.request_count)
        )
        consumed = session.scalar(statement)
        session.commit()
    except Exception as exc:
        session.rollback()
        raise HTTPException(503, "Request protection is unavailable; try again later.") from exc
    if consumed is None:
        raise HTTPException(429, "Request limit reached. Try again after the current window.")


def reserve_llm_budget(session: Session, amount: Decimal, *, now: datetime | None = None) -> str:
    day = (now or datetime.now(UTC)).astimezone(UTC).date().isoformat()
    reservation_id = str(uuid.uuid4())
    try:
        with session.begin():
            if session.bind and session.bind.dialect.name == "postgresql":
                session.execute(text("SELECT pg_advisory_xact_lock(hashtext(:day))"), {"day": day})
            budget = session.get(LlmDailyBudget, day, with_for_update=True)
            if budget is None:
                budget = LlmDailyBudget(day_utc=day, reserved_usd=Decimal(0), spent_usd=Decimal(0))
                session.add(budget)
                session.flush()
            if budget.reserved_usd + budget.spent_usd + amount > DAILY_CAP:
                raise HTTPException(
                    429, "The daily LLM budget is exhausted. It resets at 00:00 UTC."
                )
            budget.reserved_usd += amount
            session.add(
                LlmReservation(
                    id=reservation_id, day_utc=day, reserved_usd=amount, status="reserved"
                )
            )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            503, "LLM spending protection is unavailable; request was not sent."
        ) from exc
    return reservation_id


def cleanup_rate_limit_windows(
    session: Session, *, now: datetime | None = None, retention_days: int = 7, batch_size: int = 500
) -> int:
    """Delete at most one batch of expired hashed windows; active windows are untouched."""
    if retention_days < 1 or not 1 <= batch_size <= 10_000:
        raise ValueError("retention_days and batch_size are outside supported limits")
    cutoff = (now or datetime.now(UTC)) - timedelta(days=retention_days)
    table = RateLimitWindow.__table__
    try:
        with session.begin():
            expired = (
                select(table.c.key_hash).where(table.c.window_start < cutoff).limit(batch_size)
            )
            if session.bind and session.bind.dialect.name == "postgresql":
                expired = expired.with_for_update(skip_locked=True)
            result = session.execute(table.delete().where(table.c.key_hash.in_(expired)))
            return result.rowcount or 0
    except Exception as exc:
        raise HTTPException(503, "Rate-limit cleanup failed safely.") from exc


def reconcile_llm_budget(session: Session, reservation_id: str, actual: Decimal) -> None:
    try:
        with session.begin():
            reservation = session.scalar(
                select(LlmReservation).where(LlmReservation.id == reservation_id).with_for_update()
            )
            if reservation is None:
                raise RuntimeError("reservation missing or already reconciled")
            cost = max(Decimal(0), actual)
            if reservation.status == "settled" and reservation.actual_usd == cost:
                return
            if reservation.status != "reserved":
                raise RuntimeError("conflicting reservation settlement")
            budget = session.get(LlmDailyBudget, reservation.day_utc, with_for_update=True)
            if budget is None:
                raise RuntimeError("daily budget row missing")
            if budget.spent_usd + cost > DAILY_CAP:
                raise RuntimeError("actual provider usage exceeded the daily budget")
            budget.reserved_usd -= reservation.reserved_usd
            budget.spent_usd += cost
            reservation.actual_usd, reservation.status = cost, "settled"
    except Exception as exc:
        raise HTTPException(503, "LLM spending reconciliation failed; request blocked.") from exc


def release_llm_reservation(session: Session, reservation_id: str) -> None:
    try:
        with session.begin():
            reservation = session.scalar(
                select(LlmReservation).where(LlmReservation.id == reservation_id).with_for_update()
            )
            if reservation is None:
                raise RuntimeError("reservation missing")
            if reservation.status == "released":
                return
            if reservation.status != "reserved":
                return
            budget = session.get(LlmDailyBudget, reservation.day_utc, with_for_update=True)
            if budget is None:
                raise RuntimeError("daily budget row missing")
            budget.reserved_usd -= reservation.reserved_usd
            reservation.status = "released"
    except Exception as exc:
        raise HTTPException(503, "LLM spending reservation could not be released safely.") from exc
