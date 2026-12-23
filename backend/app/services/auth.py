from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta

import httpx
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.models import (
    AccountChallenge,
    AccountSession,
    AccountUser,
    Organization,
    OrganizationMembership,
)
from app.schemas.auth import RegisterRequest

SESSION_COOKIE = "lecortar_session"
SESSION_LIFETIME = timedelta(hours=12)
RESET_LIFETIME = timedelta(minutes=30)
PASSWORD_ITERATIONS = 600_000


def _digest(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def _as_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def _password_hash(password: str, *, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    derived = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, PASSWORD_ITERATIONS)
    return f"pbkdf2_sha256${PASSWORD_ITERATIONS}${salt.hex()}${derived.hex()}"


def _password_matches(password: str, encoded: str) -> bool:
    try:
        algorithm, iterations, salt_hex, expected = encoded.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False
        actual = hashlib.pbkdf2_hmac(
            "sha256", password.encode(), bytes.fromhex(salt_hex), int(iterations)
        )
        return hmac.compare_digest(actual.hex(), expected)
    except (ValueError, TypeError):
        return False


_DUMMY_PASSWORD_HASH = _password_hash("unavailable-account-dummy-password")


def _account_data(user: AccountUser, session: Session) -> dict:
    organization = session.get(Organization, user.organization_id) if user.organization_id else None
    membership = (
        session.scalar(
            select(OrganizationMembership).where(
                OrganizationMembership.organization_id == user.organization_id,
                OrganizationMembership.user_id == user.id,
            )
        )
        if user.organization_id
        else None
    )
    return {
        "id": user.id,
        "email": user.email,
        "account_type": user.account_type,
        "organization_id": user.organization_id,
        "organization_name": organization.name if organization else None,
        "organization_role": membership.role if membership else None,
        "email_verified": user.email_verified_at is not None,
    }


def _send(settings: Settings, recipient: str, subject: str, url: str) -> bool:
    if not settings.resend_api_key or not settings.resend_from_email:
        return False
    try:
        response = httpx.post(
            "https://api.resend.com/emails",
            headers={
                "Authorization": f"Bearer {settings.resend_api_key.get_secret_value()}",
                "Content-Type": "application/json",
            },
            json={
                "from": settings.resend_from_email,
                "to": [recipient],
                "subject": subject,
                "text": f"Use this link to continue with Lecortar: {url}",
            },
            timeout=10,
        )
    except httpx.HTTPError:
        return False
    return response.status_code in {200, 201, 202}


def _new_password_reset_challenge(session: Session, user: AccountUser) -> str:
    raw = secrets.token_urlsafe(40)
    expires = datetime.now(UTC) + RESET_LIFETIME
    session.add(
        AccountChallenge(
            token_hash=_digest(raw), user_id=user.id, purpose="reset_password", expires_at=expires
        )
    )
    return raw


def register(payload: RegisterRequest, session: Session) -> dict:
    if session.scalar(select(AccountUser.id).where(AccountUser.email == payload.email)) is not None:
        raise HTTPException(409, "An account with this email already exists")
    organization = None
    if payload.account_type == "business":
        organization = Organization(name=payload.organization_name)
        session.add(organization)
        session.flush()
    user = AccountUser(
        email=payload.email,
        password_hash=_password_hash(payload.password),
        account_type=payload.account_type,
        organization_id=organization.id if organization else None,
    )
    session.add(user)
    try:
        session.flush()
        if organization is not None:
            session.add(
                OrganizationMembership(
                    organization_id=organization.id,
                    user_id=user.id,
                    role="owner",
                )
            )
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise HTTPException(409, "An account with this email already exists") from exc
    return {"message": "Account created. You can sign in now."}


def login(email: str, password: str, session: Session) -> tuple[AccountUser, str]:
    user = session.scalar(select(AccountUser).where(AccountUser.email == email.strip().lower()))
    if user is None:
        _password_matches(password, _DUMMY_PASSWORD_HASH)
        raise HTTPException(401, "Email or password is incorrect")
    if not _password_matches(password, user.password_hash):
        raise HTTPException(401, "Email or password is incorrect")
    raw = secrets.token_urlsafe(48)
    session.add(
        AccountSession(
            token_hash=_digest(raw),
            user_id=user.id,
            expires_at=datetime.now(UTC) + SESSION_LIFETIME,
        )
    )
    session.commit()
    return user, raw


def current_user(raw: str | None, session: Session) -> AccountUser:
    if not raw:
        raise HTTPException(401, "Sign in to continue")
    row = session.execute(
        select(AccountSession, AccountUser)
        .join(AccountUser, AccountUser.id == AccountSession.user_id)
        .where(AccountSession.token_hash == _digest(raw), AccountSession.revoked_at.is_(None))
    ).first()
    if row is None:
        raise HTTPException(401, "Session expired; sign in again")
    auth_session, user = row
    expires = auth_session.expires_at
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=UTC)
    if expires <= datetime.now(UTC):
        raise HTTPException(401, "Session expired; sign in again")
    return user


def logout(raw: str | None, session: Session) -> None:
    if raw:
        record = session.get(AccountSession, _digest(raw))
        if record and record.revoked_at is None:
            record.revoked_at = datetime.now(UTC)
            session.commit()


def request_password_reset(email: str, session: Session, settings: Settings | None = None) -> bool:
    user = session.scalar(select(AccountUser).where(AccountUser.email == email.strip().lower()))
    if user is None:
        return False
    token = _new_password_reset_challenge(session, user)
    session.commit()
    settings = settings or get_settings()
    return _send(
        settings,
        user.email,
        "Reset your Lecortar password",
        f"{settings.public_app_url.rstrip('/')}/reset-password#token={token}",
    )


def reset_password(token: str, new_password: str, session: Session) -> None:
    challenge = session.scalar(
        select(AccountChallenge)
        .where(
            AccountChallenge.token_hash == _digest(token),
            AccountChallenge.purpose == "reset_password",
        )
        .with_for_update()
    )
    now = datetime.now(UTC)
    if challenge is None or challenge.used_at is not None or _as_utc(challenge.expires_at) <= now:
        raise HTTPException(400, "Password reset link is invalid or expired")
    user = session.get(AccountUser, challenge.user_id)
    if user is None:
        raise HTTPException(400, "Password reset link is invalid or expired")
    user.password_hash = _password_hash(new_password)
    challenge.used_at = now
    session.query(AccountSession).filter(AccountSession.user_id == user.id).update(
        {AccountSession.revoked_at: now}
    )
    session.commit()


def public_account(user: AccountUser, session: Session) -> dict:
    return _account_data(user, session)
