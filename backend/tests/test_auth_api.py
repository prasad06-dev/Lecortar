import hashlib
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.deps import require_account
from app.core.config import Settings
from app.db.base import Base
from app.db.session import get_session
from app.main import app
from app.models import AccountChallenge, AccountSession, AccountUser, Organization


@pytest.fixture
def auth_client(monkeypatch):
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine, expire_on_commit=False)

    def session_override():
        with factory() as session:
            yield session

    previous = app.dependency_overrides.get(get_session)
    previous_account = app.dependency_overrides.pop(require_account, None)
    app.dependency_overrides[get_session] = session_override
    sent = []
    settings = Settings(
        _env_file=None,
        public_app_url="https://app.example",
        resend_api_key="test-only-key",
        resend_from_email="auth@example.com",
        rate_limit_hash_secret="auth-tests-rate-secret",
        auth_rate_limit_requests=100,
        lead_rate_limit_requests=100,
    )
    monkeypatch.setattr("app.api.v1.auth.get_settings", lambda: settings)
    monkeypatch.setattr("app.services.auth.get_settings", lambda: settings)

    def fake_send(url, **kwargs):
        sent.append(kwargs["json"])
        return type("Response", (), {"status_code": 200})()

    monkeypatch.setattr("app.services.auth.httpx.post", fake_send)
    with TestClient(app) as client:
        yield client, factory, sent
    if previous is None:
        app.dependency_overrides.pop(get_session, None)
    else:
        app.dependency_overrides[get_session] = previous
    if previous_account is not None:
        app.dependency_overrides[require_account] = previous_account
    Base.metadata.drop_all(engine)
    engine.dispose()


def _register(client, sent, email, account_type="individual", company=None):
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "Long-enough-test-password-42",
            "account_type": account_type,
            "organization_name": company,
        },
    )
    assert response.status_code == 201, response.text
    assert response.json()["message"] == "Account created. You can sign in now."
    assert sent == []
    return response


def test_business_registration_immediate_login_reset_and_logout(auth_client):
    client, factory, sent = auth_client
    _register(client, sent, " Owner@Example.com ", "business", "Acme Systems")
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "owner@example.com", "password": "Long-enough-test-password-42"},
    )
    assert login.status_code == 200
    assert login.json()["account_type"] == "business"
    assert login.json()["organization_name"] == "Acme Systems"
    assert login.json()["organization_role"] == "owner"
    assert login.json()["email_verified"] is False
    cookie = login.cookies.get("lecortar_session")
    assert cookie and "httponly" in login.headers["set-cookie"].lower()
    assert client.get("/api/v1/auth/me").json()["email"] == "owner@example.com"
    with factory() as session:
        user = session.query(AccountUser).filter_by(email="owner@example.com").one()
        organization = session.get(Organization, user.organization_id)
        auth_session = session.query(AccountSession).filter_by(user_id=user.id).one()
        assert organization.name == "Acme Systems"
        assert auth_session.token_hash != cookie
        assert user.password_hash != "Long-enough-test-password-42"

    reset_request = client.post("/api/v1/auth/forgot-password", json={"email": "owner@example.com"})
    assert reset_request.status_code == 200
    reset_link = sent[-1]["text"].rsplit(" ", 1)[-1]
    assert "#token=" in reset_link and "?token=" not in reset_link
    reset_token = reset_link.split("token=", 1)[1]
    assert (
        client.post(
            "/api/v1/auth/reset-password",
            json={"token": reset_token, "new_password": "Replacement-password-73"},
        ).status_code
        == 200
    )
    with factory() as session:
        assert session.query(AccountSession).one().revoked_at is not None
        challenge_row = session.query(AccountChallenge).filter_by(purpose="reset_password").one()
        assert challenge_row.used_at is not None
        assert challenge_row.token_hash != reset_token
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "owner@example.com", "password": "Long-enough-test-password-42"},
        ).status_code
        == 401
    )
    new_login = client.post(
        "/api/v1/auth/login",
        json={"email": "owner@example.com", "password": "Replacement-password-73"},
    )
    assert new_login.status_code == 200
    assert client.post("/api/v1/auth/logout").status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 401


def test_individual_registration_immediately_logs_in_and_keeps_verification_null(auth_client):
    client, factory, sent = auth_client
    payload = {
        "email": "ready@example.com",
        "password": "Long-enough-test-password-42",
        "account_type": "individual",
    }
    registered = client.post("/api/v1/auth/register", json=payload)
    assert registered.status_code == 201, registered.text
    assert registered.json()["message"] == "Account created. You can sign in now."
    assert sent == []
    with factory() as session:
        user = session.query(AccountUser).filter_by(email=payload["email"]).one()
        assert user.email_verified_at is None
    login = client.post(
        "/api/v1/auth/login", json={"email": payload["email"], "password": payload["password"]}
    )
    assert login.status_code == 200, login.text
    assert login.json()["email_verified"] is False
    assert client.get("/api/v1/auth/me").status_code == 200


def test_existing_unverified_and_verified_accounts_can_sign_in(auth_client):
    client, factory, _sent = auth_client
    from app.services.auth import _password_hash

    with factory() as session:
        session.add_all(
            [
                AccountUser(
                    email="legacy-unverified@example.com",
                    password_hash=_password_hash("Long-enough-test-password-42"),
                    account_type="individual",
                ),
                AccountUser(
                    email="legacy-verified@example.com",
                    password_hash=_password_hash("Long-enough-test-password-42"),
                    account_type="individual",
                    email_verified_at=datetime.now(UTC),
                ),
            ]
        )
        session.commit()
    for email in ("legacy-unverified@example.com", "legacy-verified@example.com"):
        response = client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": "Long-enough-test-password-42"},
        )
        assert response.status_code == 200, response.text


def test_legacy_verification_route_is_non_mutating_and_registration_sends_no_mail(auth_client):
    client, factory, sent = auth_client
    _register(client, sent, "legacy-link@example.com")
    response = client.post("/api/v1/auth/verify-email", json={"token": "x" * 40})
    assert response.status_code == 200
    assert "no longer required" in response.json()["message"]
    assert sent == []
    with factory() as session:
        user = session.query(AccountUser).filter_by(email="legacy-link@example.com").one()
        assert user.email_verified_at is None


def test_production_configuration_allows_immediate_registration_and_login(auth_client, monkeypatch):
    client, _factory, sent = auth_client
    from app.api.v1 import auth as auth_routes

    production_settings = Settings(
        _env_file=None,
        environment="production",
        public_app_url="https://app.example",
        rate_limit_hash_secret="production-auth-tests-rate-secret",
        auth_rate_limit_requests=100,
        lead_rate_limit_requests=100,
    )
    monkeypatch.setattr(auth_routes, "get_settings", lambda: production_settings)
    payload = {
        "email": "production@example.com",
        "password": "Long-enough-test-password-42",
        "account_type": "individual",
    }
    assert client.post("/api/v1/auth/register", json=payload).status_code == 201
    response = client.post(
        "/api/v1/auth/login", json={"email": payload["email"], "password": payload["password"]}
    )
    assert response.status_code == 200
    assert "secure" in response.headers["set-cookie"].lower()
    assert sent == []


def test_duplicate_registration_is_rejected_but_first_account_can_sign_in(auth_client):
    client, _factory, _sent = auth_client
    payload = {
        "email": "pending@example.com",
        "password": "Long-enough-test-password-42",
        "account_type": "individual",
    }
    assert client.post("/api/v1/auth/register", json=payload).status_code == 201
    assert client.post("/api/v1/auth/register", json=payload).status_code == 409
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": payload["email"], "password": payload["password"]},
        ).status_code
        == 200
    )


def test_repeated_authentication_attempts_are_limited(auth_client, monkeypatch):
    client, _factory, _sent = auth_client
    from app.api.v1 import auth as auth_routes

    settings = Settings(
        _env_file=None,
        rate_limit_hash_secret="auth-attempt-test-secret",
        auth_rate_limit_requests=2,
    )
    monkeypatch.setattr(auth_routes, "get_settings", lambda: settings)
    payload = {"email": "unknown@example.com", "password": "Wrong-password-42"}

    assert client.post("/api/v1/auth/login", json=payload).status_code == 401
    assert client.post("/api/v1/auth/login", json=payload).status_code == 401
    limited = client.post("/api/v1/auth/login", json=payload)
    assert limited.status_code == 429
    assert "Request limit reached" in limited.json()["detail"]


def test_account_owned_workloads_are_isolated_between_individual_and_business(auth_client):
    client, _factory, sent = auth_client
    _register(client, sent, "one@example.com")
    one = client.post(
        "/api/v1/auth/login",
        json={"email": "one@example.com", "password": "Long-enough-test-password-42"},
    )
    assert one.status_code == 200
    first = client.post(
        "/api/v1/workloads",
        json={
            "name": "Private workload",
            "provider_id": "openai",
            "model_id": "gpt-6-luna",
            "monthly_requests": 100,
            "avg_input_tokens": 100,
            "avg_output_tokens": 20,
        },
    )
    assert first.status_code == 201, first.text
    workload_id = first.json()["id"]
    client.post("/api/v1/auth/logout")
    _register(client, sent, "two@example.com", "business", "Other Org")
    two = client.post(
        "/api/v1/auth/login",
        json={"email": "two@example.com", "password": "Long-enough-test-password-42"},
    )
    assert two.status_code == 200
    assert client.get("/api/v1/workloads").json() == []
    assert client.get(f"/api/v1/workloads/{workload_id}").status_code == 404


def test_expired_database_session_is_rejected(auth_client):
    client, factory, _sent = auth_client
    with factory() as session:
        user = AccountUser(
            email="expired@example.com",
            password_hash="test-only",
            account_type="individual",
            email_verified_at=datetime.now(UTC),
        )
        session.add(user)
        session.flush()
        session.add(
            AccountSession(
                token_hash=hashlib.sha256(b"expired-session").hexdigest(),
                user_id=user.id,
                expires_at=datetime.now(UTC) - timedelta(seconds=1),
            )
        )
        session.commit()
    client.cookies.set("lecortar_session", "expired-session")
    assert client.get("/api/v1/auth/me").status_code == 401
