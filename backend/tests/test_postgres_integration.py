"""Opt-in PostgreSQL integration test. Never points at a shared or hosted database."""

import os
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from alembic import command
from app.api.deps import require_account
from app.db.session import get_session
from app.main import app
from app.models import AccountUser, Lead, Report
from app.schemas.intake import IntakeDraft
from app.schemas.optimization import OptimizationRequest
from app.services.recommendations import recommend_deterministic

pytestmark = pytest.mark.postgres


def test_postgres_workload_estimate_lifecycle_and_immutable_snapshot(pg_report_protection):
    database_url = os.getenv("LECORTAR_TEST_DATABASE_URL")
    if not database_url:
        pytest.skip("Set LECORTAR_TEST_DATABASE_URL to a dedicated local lecortar_test database")
    parsed = make_url(database_url)
    if parsed.database != "lecortar_test" or parsed.host not in {"localhost", "127.0.0.1", "::1"}:
        pytest.fail("PostgreSQL tests accept only a local database named lecortar_test")

    previous_database_url = os.environ.get("DATABASE_URL")
    os.environ["DATABASE_URL"] = database_url
    try:
        config = Config("alembic.ini")
        command.upgrade(config, "head")
    finally:
        if previous_database_url is None:
            os.environ.pop("DATABASE_URL", None)
        else:
            os.environ["DATABASE_URL"] = previous_database_url

    engine = create_engine(
        parsed.set(drivername="postgresql+psycopg"),
        pool_pre_ping=True,
    )
    TestingSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def session_override():
        with TestingSession() as session:
            yield session

    previous_override = app.dependency_overrides.get(get_session)
    previous_account_override = app.dependency_overrides.get(require_account)
    app.dependency_overrides[get_session] = session_override
    client = TestClient(app)
    name = f"postgres integration {uuid4()}"
    with TestingSession() as session:
        account = AccountUser(
            email=f"pg-lifecycle-{uuid4().hex}@example.com",
            password_hash="test-only",
            account_type="individual",
            email_verified_at=datetime.now(UTC),
        )
        session.add(account)
        session.commit()
        account_id = account.id

    def account_override():
        with TestingSession() as session:
            yield session.get(AccountUser, account_id)

    app.dependency_overrides[require_account] = account_override
    workload_id = None
    report_id = None
    try:
        payload = {
            "name": name,
            "provider_id": "openai",
            "model_id": "gpt-6-luna",
            "monthly_requests": 25,
            "avg_input_tokens": 1000,
            "avg_output_tokens": 200,
        }
        created = client.post("/api/v1/workloads", json=payload)
        assert created.status_code == 201
        workload_id = created.json()["id"]
        assert client.get(f"/api/v1/workloads/{workload_id}").status_code == 200

        estimate_response = client.post(f"/api/v1/workloads/{workload_id}/estimates")
        assert estimate_response.status_code == 201
        estimate = estimate_response.json()
        assert estimate["pricing_snapshot"]["version"] == estimate["pricing_version"]
        assert estimate["pricing_snapshot"]["catalog_version"]
        assert estimate["pricing_snapshot"]["model_id"] == "gpt-6-luna"
        assert estimate["breakdown"]

        intake = IntakeDraft.model_validate(payload)
        recommendations = recommend_deterministic(intake).model_dump(mode="json")
        optimization = OptimizationRequest.model_validate({"workload": payload}).model_dump(
            mode="json"
        )
        report_response = client.post(
            "/api/v1/reports",
            json={
                "workload": payload,
                "recommendation_input": payload,
                "recommendations": recommendations,
                "optimization": optimization,
                "lead": {
                    "name": "PostgreSQL integration",
                    "email": "postgres-integration@example.com",
                },
            },
        )
        assert report_response.status_code == 201, report_response.text
        assert pg_report_protection.calls
        assert pg_report_protection.calls[-1][0] == "lead"
        report = report_response.json()
        report_id = report["report_id"]
        token = report["public_url"].rsplit("/", 1)[-1]
        public_report = client.get(f"/api/v1/public/reports/{token}")
        assert public_report.status_code == 200
        assert public_report.json()["report"]["workload"]["name"] == name
        assert "postgres-integration@example.com" not in public_report.text
        with TestingSession() as session:
            lead = session.query(Lead).filter(Lead.report_id == report_id).one()
            assert lead.email == "postgres-integration@example.com"
            assert session.get(Report, report_id).token_hash != token

        payload["name"] = f"edited {name}"
        assert client.put(f"/api/v1/workloads/{workload_id}", json=payload).status_code == 200
        historical = client.get(f"/api/v1/estimates/{estimate['id']}").json()
        assert historical["workload_snapshot"]["name"] == name
        assert historical["pricing_snapshot"] == estimate["pricing_snapshot"]
        assert historical["monthly_total_usd"] == estimate["monthly_total_usd"]

        assert client.delete(f"/api/v1/workloads/{workload_id}").status_code == 204
        after_delete = client.get(f"/api/v1/estimates/{estimate['id']}").json()
        assert after_delete["workload_id"] is None
        assert after_delete["workload_snapshot"]["name"] == name
        assert after_delete["pricing_snapshot"] == estimate["pricing_snapshot"]
        assert after_delete["monthly_total_usd"] == estimate["monthly_total_usd"]
    finally:
        if report_id is not None:
            with TestingSession() as session:
                session.query(Lead).filter(Lead.report_id == report_id).delete()
                session.query(Report).filter(Report.id == report_id).delete()
                session.commit()
        if workload_id is not None:
            client.delete(f"/api/v1/workloads/{workload_id}")
        with TestingSession() as session:
            session.query(AccountUser).filter_by(id=account_id).delete()
            session.commit()
        if previous_override is None:
            app.dependency_overrides.pop(get_session, None)
        else:
            app.dependency_overrides[get_session] = previous_override
        if previous_account_override is None:
            app.dependency_overrides.pop(require_account, None)
        else:
            app.dependency_overrides[require_account] = previous_account_override
        engine.dispose()
