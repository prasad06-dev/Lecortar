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
from app.models import (
    AccountSession,
    AccountUser,
    Organization,
    OrganizationInvitation,
    OrganizationMembership,
)


@pytest.fixture
def organization_clients(monkeypatch):
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)

    def session_override():
        with factory() as session:
            yield session

    previous_session = app.dependency_overrides.get(get_session)
    previous_account = app.dependency_overrides.pop(require_account, None)
    app.dependency_overrides[get_session] = session_override
    settings = Settings(
        _env_file=None,
        public_app_url="https://app.example",
        rate_limit_hash_secret="organizations-tests-secret",
        lead_rate_limit_requests=100,
    )
    monkeypatch.setattr("app.api.v1.organizations.get_settings", lambda: settings)
    monkeypatch.setattr("app.services.organizations.get_settings", lambda: settings)
    email_payloads = []
    delivery = {"enabled": True}

    def send(_settings, recipient, subject, link):
        email_payloads.append((recipient, subject, link))
        return delivery["enabled"]

    monkeypatch.setattr("app.services.organizations._send", send)
    with factory() as session:
        organization = Organization(name="Workspace Alpha")
        other_organization = Organization(name="Workspace Beta")
        session.add_all([organization, other_organization])
        session.flush()
        owner = AccountUser(
            email="owner@example.com",
            password_hash="test-only",
            account_type="business",
            organization_id=organization.id,
            email_verified_at=datetime.now(UTC),
        )
        other_owner = AccountUser(
            email="other-owner@example.com",
            password_hash="test-only",
            account_type="business",
            organization_id=other_organization.id,
            email_verified_at=datetime.now(UTC),
        )
        session.add_all([owner, other_owner])
        session.flush()
        session.add_all(
            [
                OrganizationMembership(
                    organization_id=organization.id, user_id=owner.id, role="owner"
                ),
                OrganizationMembership(
                    organization_id=other_organization.id, user_id=other_owner.id, role="owner"
                ),
            ]
        )
        for user, raw in ((owner, "owner-session"), (other_owner, "other-owner-session")):
            session.add(
                AccountSession(
                    token_hash=hashlib.sha256(raw.encode()).hexdigest(),
                    user_id=user.id,
                    expires_at=datetime.now(UTC) + timedelta(hours=2),
                )
            )
        ids = {
            "owner": owner.id,
            "organization": organization.id,
            "other_owner": other_owner.id,
        }
        session.commit()

    owner_client = TestClient(app)
    owner_client.cookies.set("lecortar_session", "owner-session")
    other_client = TestClient(app)
    other_client.cookies.set("lecortar_session", "other-owner-session")
    yield owner_client, other_client, factory, email_payloads, ids, delivery
    owner_client.close()
    other_client.close()
    if previous_session is None:
        app.dependency_overrides.pop(get_session, None)
    else:
        app.dependency_overrides[get_session] = previous_session
    if previous_account is not None:
        app.dependency_overrides[require_account] = previous_account
    Base.metadata.drop_all(engine)
    engine.dispose()


def _create_invitation(client, email="member@example.com", role="member"):
    response = client.post("/api/v1/organizations/invitations", json={"email": email, "role": role})
    assert response.status_code == 201, response.text
    return response.json()


def test_invitation_acceptance_roles_and_organization_isolation(organization_clients):
    owner, other, factory, emails, ids, _delivery = organization_clients
    invitation = _create_invitation(owner, role="member")
    assert invitation["email_delivery_configured"] is True
    assert other.delete(f"/api/v1/organizations/invitations/{invitation['id']}").status_code == 404
    owned = owner.post(
        "/api/v1/workloads",
        json={
            "name": "Alpha private-to-organization workload",
            "provider_id": "openai",
            "model_id": "gpt-6-luna",
            "monthly_requests": 100,
            "avg_input_tokens": 200,
            "avg_output_tokens": 50,
        },
    )
    assert owned.status_code == 201, owned.text
    assert other.get("/api/v1/workloads").json() == []
    assert other.get(f"/api/v1/workloads/{owned.json()['id']}").status_code == 404
    recipient, _subject, link = emails[-1]
    assert recipient == "member@example.com"
    assert "#token=" in link
    token = link.split("#token=", 1)[1]
    with factory() as session:
        member = AccountUser(
            email="member@example.com",
            password_hash="test-only",
            account_type="individual",
            email_verified_at=None,
        )
        session.add(member)
        session.flush()
        member_id = member.id
        session.add(
            AccountSession(
                token_hash=hashlib.sha256(b"member-session").hexdigest(),
                user_id=member.id,
                expires_at=datetime.now(UTC) + timedelta(hours=2),
            )
        )
        session.commit()
    member_client = TestClient(app)
    member_client.cookies.set("lecortar_session", "member-session")
    try:
        accepted = member_client.post(
            "/api/v1/organizations/invitations/accept", json={"token": token}
        )
        assert accepted.status_code == 200, accepted.text
        workspace = member_client.get("/api/v1/organizations/workspace")
        assert workspace.status_code == 200
        assert workspace.json()["current_role"] == "member"
        assert {item["email"] for item in workspace.json()["members"]} == {
            "owner@example.com",
            "member@example.com",
        }
        assert (
            member_client.post(
                "/api/v1/organizations/invitations",
                json={"email": "another@example.com", "role": "member"},
            ).status_code
            == 403
        )
        assert (
            other.get("/api/v1/organizations/workspace").json()["organization_id"]
            != ids["organization"]
        )
        assert (
            owner.patch(
                f"/api/v1/organizations/members/{member_id}", json={"role": "admin"}
            ).status_code
            == 200
        )
        assert (
            member_client.get("/api/v1/organizations/workspace").json()["current_role"] == "admin"
        )
        assert (
            member_client.post(
                "/api/v1/organizations/invitations",
                json={"email": "new-member@example.com", "role": "member"},
            ).status_code
            == 201
        )
        assert (
            member_client.delete(f"/api/v1/organizations/members/{ids['owner']}").status_code == 403
        )
        assert owner.delete(f"/api/v1/organizations/members/{member_id}").status_code == 204
        assert member_client.get("/api/v1/organizations/workspace").status_code == 403
    finally:
        member_client.close()


def test_duplicate_revoked_rejected_and_expired_invitations(organization_clients):
    owner, _other, factory, emails, _ids, _delivery = organization_clients
    first = _create_invitation(owner)
    assert (
        owner.post(
            "/api/v1/organizations/invitations",
            json={"email": "member@example.com", "role": "admin"},
        ).status_code
        == 409
    )
    assert owner.delete(f"/api/v1/organizations/invitations/{first['id']}").status_code == 204
    token = emails[-1][2].split("#token=", 1)[1]
    with factory() as session:
        invitee = AccountUser(
            email="member@example.com",
            password_hash="test-only",
            account_type="individual",
            email_verified_at=datetime.now(UTC),
        )
        session.add(invitee)
        session.flush()
        session.add(
            AccountSession(
                token_hash=hashlib.sha256(b"invitee-session").hexdigest(),
                user_id=invitee.id,
                expires_at=datetime.now(UTC) + timedelta(hours=2),
            )
        )
        session.commit()
    invitee_client = TestClient(app)
    invitee_client.cookies.set("lecortar_session", "invitee-session")
    try:
        assert (
            invitee_client.post(
                "/api/v1/organizations/invitations/accept", json={"token": token}
            ).status_code
            == 400
        )
        _create_invitation(owner)
        second_token = emails[-1][2].split("#token=", 1)[1]
        declined = invitee_client.post(
            "/api/v1/organizations/invitations/reject", json={"token": second_token}
        )
        assert declined.status_code == 200
        assert (
            invitee_client.post(
                "/api/v1/organizations/invitations/reject", json={"token": second_token}
            ).status_code
            == 400
        )
        third = _create_invitation(owner)
        with factory() as session:
            expired = session.get(OrganizationInvitation, third["id"])
            expired.expires_at = datetime.now(UTC) - timedelta(seconds=1)
            session.commit()
        assert (
            invitee_client.post(
                "/api/v1/organizations/invitations/accept",
                json={"token": emails[-1][2].split("#token=", 1)[1]},
            ).status_code
            == 400
        )
    finally:
        invitee_client.close()


def test_unconfigured_email_returns_single_use_manual_invitation_link(organization_clients):
    owner, _other, _factory, _emails, _ids, delivery = organization_clients
    delivery["enabled"] = False
    response = owner.post(
        "/api/v1/organizations/invitations",
        json={"email": "copy-link@example.com", "role": "member"},
    )
    assert response.status_code == 201
    assert response.json()["email_delivery_configured"] is False
    link = response.json()["invitation_url"]
    assert link.startswith("https://app.example/team/invitation#token=")
    assert len(link.split("#token=", 1)[1]) >= 40
