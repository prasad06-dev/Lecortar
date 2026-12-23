"""Real PostgreSQL grouped report lifecycle; restricted to local lecortar_test."""

import os
from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from alembic import command
from app.api.deps import require_account
from app.db.session import get_session
from app.main import app
from app.models import AccountUser, Lead, Report, WorkloadGroup

pytestmark = pytest.mark.postgres


def test_postgres_grouped_report_immutable_lifecycle(pg_report_protection):
    database_url = os.getenv("LECORTAR_TEST_DATABASE_URL")
    if not database_url:
        pytest.skip("Set LECORTAR_TEST_DATABASE_URL to local lecortar_test")
    parsed = make_url(database_url)
    if parsed.database != "lecortar_test" or parsed.host not in {"localhost", "127.0.0.1", "::1"}:
        pytest.fail("PostgreSQL integration tests are restricted to local lecortar_test")

    previous_url = os.environ.get("DATABASE_URL")
    os.environ["DATABASE_URL"] = database_url
    try:
        command.upgrade(Config("alembic.ini"), "head")
    finally:
        if previous_url is None:
            os.environ.pop("DATABASE_URL", None)
        else:
            os.environ["DATABASE_URL"] = previous_url

    engine = create_engine(parsed.set(drivername="postgresql+psycopg"), pool_pre_ping=True)
    factory = sessionmaker(engine, expire_on_commit=False)
    group_id = report_id = None
    original_override = app.dependency_overrides.get(get_session)
    original_account_override = app.dependency_overrides.get(require_account)

    def session_override():
        with factory() as session:
            yield session

    app.dependency_overrides[get_session] = session_override
    suffix = uuid4().hex
    with factory() as session:
        account = AccountUser(
            email=f"pg-report-{suffix}@example.com",
            password_hash="test-only",
            account_type="individual",
            email_verified_at=datetime.now(UTC),
        )
        session.add(account)
        session.commit()
        account_id = account.id

    def account_override():
        with factory() as session:
            yield session.get(AccountUser, account_id)

    app.dependency_overrides[require_account] = account_override
    try:
        with factory() as session:
            assert session.scalar(text("SELECT current_database()")) == "lecortar_test"
        client = TestClient(app)
        line_a = {
            "name": f"chat-{suffix}",
            "provider_id": "openai",
            "model_id": "gpt-6-luna",
            "monthly_requests": 1000,
            "avg_input_tokens": 1200,
            "avg_output_tokens": 300,
            "task_type": "chat",
            "quality_requirement": "good_enough",
            "repeated_prefix_percentage": 25,
            "batch_request_percentage": 10,
        }
        line_b = {
            "name": f"summary-{suffix}",
            "provider_id": "mistral",
            "model_id": "mistral-5-flash",
            "monthly_requests": 2500,
            "avg_input_tokens": 800,
            "avg_output_tokens": 200,
            "task_type": "summarisation",
            "quality_requirement": "cheapest",
            "repeated_prefix_percentage": 40,
            "batch_request_percentage": 20,
        }
        created_group = client.post(
            "/api/v1/workload-groups",
            json={"name": f"pg-group-{suffix}", "lines": [line_a, line_b]},
        )
        assert created_group.status_code == 201, created_group.text
        group_id = created_group.json()["id"]
        group = client.get(f"/api/v1/workload-groups/{group_id}").json()
        lines = group["lines"]
        assert [line["position"] for line in lines] == [0, 1]
        assert [line["name"] for line in lines] == [line_a["name"], line_b["name"]]
        assert lines[0]["repeated_prefix_percentage"] == 25
        assert lines[1]["batch_request_percentage"] == 20

        created_report = client.post(
            "/api/v1/reports",
            json={
                "workload_group_id": group_id,
                "lead": {"name": "PG Group Lead", "email": f"{suffix}@example.com"},
            },
        )
        assert created_report.status_code == 201, created_report.text
        assert pg_report_protection.calls
        assert pg_report_protection.calls[-1][0] == "lead"
        report_id = created_report.json()["report_id"]
        token = created_report.json()["public_url"].rsplit("/", 1)[-1]
        public = client.get(f"/api/v1/public/reports/{token}")
        assert public.status_code == 200
        original = public.json()["report"]
        assert [item["id"] for item in original["workload_lines"]] == [x["id"] for x in lines]
        assert len(original["workload_lines"]) == 2
        for item in original["workload_lines"]:
            assert item["recommendations"]["recommendations"]
            assert item["optimization"]["baseline"]["monthly_total_usd"]
        aggregate_baseline = Decimal(str(original["optimization"]["baseline"]["monthly_total_usd"]))
        line_baseline_total = sum(
            (
                Decimal(str(item["baseline"]["monthly_total_usd"]))
                for item in original["optimization"]["workload_results"]
            ),
            start=Decimal("0"),
        )
        assert aggregate_baseline == line_baseline_total
        aggregate_baseline_annual = Decimal(
            str(original["optimization"]["baseline"]["annual_total_usd"])
        )
        line_baseline_annual_total = sum(
            (
                Decimal(str(item["baseline"]["annual_total_usd"]))
                for item in original["optimization"]["workload_results"]
            ),
            start=Decimal("0"),
        )
        assert aggregate_baseline_annual == line_baseline_annual_total

        aggregate_optimized = Decimal(
            str(original["optimization"]["combined"]["monthly_total_usd"])
        )
        line_optimized_total = sum(
            (
                Decimal(str(item["combined"]["monthly_total_usd"]))
                for item in original["optimization"]["workload_results"]
            ),
            start=Decimal("0"),
        )
        assert aggregate_optimized == line_optimized_total
        aggregate_optimized_annual = Decimal(
            str(original["optimization"]["combined"]["annual_total_usd"])
        )
        line_optimized_annual_total = sum(
            (
                Decimal(str(item["combined"]["annual_total_usd"]))
                for item in original["optimization"]["workload_results"]
            ),
            start=Decimal("0"),
        )
        assert aggregate_optimized_annual == aggregate_optimized * 12
        assert aggregate_optimized_annual == line_optimized_annual_total
        assert f"{suffix}@example.com" not in public.text

        edited = client.put(
            f"/api/v1/workload-groups/{group_id}",
            json={"name": f"changed-{suffix}", "lines": [line_b, line_a]},
        )
        assert edited.status_code == 200
        assert client.delete(f"/api/v1/workload-groups/{group_id}").status_code == 204
        reread = client.get(f"/api/v1/public/reports/{token}")
        assert reread.status_code == 200
        assert reread.json()["report"] == original
        with factory() as session:
            stored = session.get(Report, report_id)
            assert stored.report_data == original
            assert (
                session.query(Lead).filter_by(report_id=report_id).one().email
                == f"{suffix}@example.com"
            )
    finally:
        with factory() as session:
            if report_id is not None:
                session.query(Lead).filter_by(report_id=report_id).delete()
                session.query(Report).filter_by(id=report_id).delete()
            if group_id is not None:
                group = session.get(WorkloadGroup, group_id)
                if group is not None:
                    session.delete(group)
            session.query(AccountUser).filter_by(id=account_id).delete()
            session.commit()
        if original_override is None:
            app.dependency_overrides.pop(get_session, None)
        else:
            app.dependency_overrides[get_session] = original_override
        if original_account_override is None:
            app.dependency_overrides.pop(require_account, None)
        else:
            app.dependency_overrides[require_account] = original_account_override
        engine.dispose()
