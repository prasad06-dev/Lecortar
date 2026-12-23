"""PostgreSQL organization-role constraints and migration coverage."""

import os
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from alembic.config import Config
from sqlalchemy import create_engine, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from alembic import command
from app.models import AccountUser, Organization, OrganizationInvitation, OrganizationMembership

pytestmark = pytest.mark.postgres


def test_postgres_organization_membership_migration_and_constraints():
    database_url = os.getenv("LECORTAR_TEST_DATABASE_URL")
    if not database_url:
        pytest.skip("Set LECORTAR_TEST_DATABASE_URL to local lecortar_test")
    parsed = make_url(database_url)
    if parsed.database != "lecortar_test" or parsed.host not in {"localhost", "127.0.0.1", "::1"}:
        pytest.fail("PostgreSQL tests accept only a local database named lecortar_test")
    old_url = os.environ.get("DATABASE_URL")
    os.environ["DATABASE_URL"] = database_url
    try:
        command.upgrade(Config("alembic.ini"), "head")
    finally:
        if old_url is None:
            os.environ.pop("DATABASE_URL", None)
        else:
            os.environ["DATABASE_URL"] = old_url

    engine = create_engine(parsed.set(drivername="postgresql+psycopg"), pool_pre_ping=True)
    factory = sessionmaker(engine, expire_on_commit=False)
    suffix = uuid4().hex
    organization_id = owner_id = member_id = None
    try:
        with factory() as session:
            assert session.scalar(text("SELECT current_database()")) == "lecortar_test"
            revision = session.scalar(text("SELECT version_num FROM alembic_version"))
            assert revision == "20261226_0007"
            organization = Organization(name=f"PG org {suffix}")
            owner = AccountUser(
                email=f"owner-{suffix}@example.com",
                password_hash="test-only",
                account_type="business",
            )
            member = AccountUser(
                email=f"member-{suffix}@example.com",
                password_hash="test-only",
                account_type="business",
            )
            session.add_all([organization, owner, member])
            session.flush()
            organization_id, owner_id, member_id = organization.id, owner.id, member.id
            owner.organization_id = organization.id
            member.organization_id = organization.id
            session.add_all(
                [
                    OrganizationMembership(
                        organization_id=organization.id, user_id=owner.id, role="owner"
                    ),
                    OrganizationMembership(
                        organization_id=organization.id, user_id=member.id, role="member"
                    ),
                    OrganizationInvitation(
                        organization_id=organization.id,
                        invited_email=f"invite-{suffix}@example.com",
                        role="admin",
                        token_hash=uuid4().hex + uuid4().hex,
                        expires_at=datetime.now(UTC) + timedelta(days=7),
                        invited_by_user_id=owner.id,
                    ),
                ]
            )
            session.commit()
            roles = session.scalars(
                select(OrganizationMembership.role).where(
                    OrganizationMembership.organization_id == organization.id
                )
            ).all()
            assert sorted(roles) == ["member", "owner"]
            session.add(
                OrganizationMembership(
                    organization_id=organization.id, user_id=member.id, role="admin"
                )
            )
            with pytest.raises(IntegrityError):
                session.commit()
            session.rollback()
    finally:
        if organization_id is not None:
            with factory() as session:
                if owner_id is not None:
                    owner = session.get(AccountUser, owner_id)
                    if owner is not None:
                        session.delete(owner)
                if member_id is not None:
                    member = session.get(AccountUser, member_id)
                    if member is not None:
                        session.delete(member)
                organization = session.get(Organization, organization_id)
                if organization is not None:
                    session.delete(organization)
                session.commit()
        engine.dispose()
