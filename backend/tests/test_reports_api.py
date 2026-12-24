from datetime import UTC, datetime, timedelta
from decimal import Decimal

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
from app.models import AccountUser, Lead, Report
from app.schemas.intake import IntakeDraft
from app.schemas.optimization import OptimizationRequest
from app.services.email import EmailDeliveryError, send_report_email
from app.services.recommendations import recommend_deterministic


@pytest.fixture
def report_client(monkeypatch):
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def session_override():
        with factory() as session:
            yield session

    previous = app.dependency_overrides.get(get_session)
    app.dependency_overrides[get_session] = session_override
    previous_account = app.dependency_overrides.get(require_account)
    with factory() as session:
        account = AccountUser(
            email="report-tests@example.com",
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
    monkeypatch.setattr(
        "app.services.reports.get_settings",
        lambda: Settings(
            _env_file=None,
            public_app_url="https://lecortar.example",
            rate_limit_hash_secret="test-rate-secret",
        ),
    )
    monkeypatch.setattr(
        "app.api.v1.reports.get_settings",
        lambda: Settings(
            _env_file=None,
            public_app_url="https://lecortar.example",
            rate_limit_hash_secret="test-rate-secret",
        ),
    )
    with TestClient(app) as client:
        yield client, factory
    if previous is None:
        app.dependency_overrides.pop(get_session, None)
    else:
        app.dependency_overrides[get_session] = previous
    if previous_account is None:
        app.dependency_overrides.pop(require_account, None)
    else:
        app.dependency_overrides[require_account] = previous_account
    Base.metadata.drop_all(engine)
    engine.dispose()


def make_payload():
    workload = {
        "name": "Report workload",
        "provider_id": "openai",
        "model_id": "gpt-6-luna",
        "monthly_requests": 1000,
        "avg_input_tokens": 1000,
        "avg_output_tokens": 500,
    }
    recommendation = recommend_deterministic(IntakeDraft.model_validate(workload))
    return {
        "workload": workload,
        "recommendation_input": workload,
        "recommendations": recommendation.model_dump(mode="json"),
        "optimization": OptimizationRequest.model_validate({"workload": workload}).model_dump(
            mode="json"
        ),
        "lead": {"name": "Report User", "email": "user@example.com", "company": "Example"},
    }


def test_report_snapshot_lead_public_link_and_private_email_flow(report_client, monkeypatch):
    client, factory = report_client
    created = client.post("/api/v1/reports", json=make_payload())
    assert created.status_code == 201, created.text
    body = created.json()
    assert len(body["management_token"]) >= 40
    assert body["report"]["optimization"]["baseline"]["monthly_total_usd"]
    assert body["report"]["recommendations"]["reasoning_mode"] == "deterministic_fallback"
    public_url = body["public_url"]
    token = public_url.rsplit("/", 1)[-1]
    public = client.get(f"/api/v1/public/reports/{token}")
    assert public.status_code == 200
    assert public.headers["cache-control"] == "private, no-store"
    assert public.json()["report"]["workload"]["name"] == "Report workload"
    assert "lead" not in public.json()
    assert "user@example.com" not in public.text

    with factory() as session:
        row = session.get(Report, body["report_id"])
        assert row.token_hash != token
        assert len(row.token_hash) == 64
        assert len(row.management_token_hash) == 64
        lead = session.query(Lead).filter(Lead.report_id == row.id).one()
        assert lead.email == "user@example.com"

    sent = {}

    def fake_send(_settings, recipient, url, cost):
        sent.update(recipient=recipient, url=url, cost=cost)

    monkeypatch.setattr("app.services.reports.send_report_email", fake_send)
    unauthorized = client.post(
        f"/api/v1/reports/{body['report_id']}/email", json={"public_url": public_url}
    )
    assert unauthorized.status_code == 404
    emailed = client.post(
        f"/api/v1/reports/{body['report_id']}/email",
        headers={"X-Report-Management-Token": body["management_token"]},
        json={"public_url": public_url},
    )
    assert emailed.status_code == 200
    assert sent["recipient"] == "user@example.com"
    assert sent["url"] == public_url


def test_report_rejects_forged_costs_and_invalid_public_link(report_client):
    client, _factory = report_client
    payload = make_payload()
    payload["recommendations"]["recommendations"][0]["monthly_total_usd"] = "999999"
    rejected = client.post("/api/v1/reports", json=payload)
    assert rejected.status_code == 422

    payload = make_payload()
    payload["recommendations"]["recommendations"][0]["explanation"] = "Injected claim"
    rebuilt = client.post("/api/v1/reports", json=payload)
    assert rebuilt.status_code == 201
    assert "Injected claim" not in str(rebuilt.json()["report"]["recommendations"])

    payload = make_payload()
    created = client.post("/api/v1/reports", json=payload).json()
    response = client.post(
        f"/api/v1/reports/{created['report_id']}/email",
        headers={"X-Report-Management-Token": created["management_token"]},
        json={
            "public_url": "https://lecortar.example/reports/forged-token-that-is-long-enough-to-pass"
        },
    )
    assert response.status_code == 422


def test_report_rebuilds_candidate_order_deterministically(report_client):
    client, _factory = report_client
    payload = make_payload()
    payload["recommendations"]["recommendations"].reverse()
    payload["recommendations"]["reasoning_mode"] = "openrouter"
    created = client.post("/api/v1/reports", json=payload)
    assert created.status_code == 201, created.text

    expected = recommend_deterministic(IntakeDraft.model_validate(payload["recommendation_input"]))
    report = created.json()["report"]["recommendations"]
    assert [(item["provider_id"], item["model_id"]) for item in report["recommendations"]] == [
        (item.provider_id, item.model_id) for item in expected.recommendations
    ]
    assert report["reasoning_mode"] == "deterministic_fallback"


def test_expired_public_report_is_not_retrievable(report_client):
    client, factory = report_client
    created = client.post("/api/v1/reports", json=make_payload()).json()
    token = created["public_url"].rsplit("/", 1)[-1]
    with factory() as session:
        row = session.get(Report, created["report_id"])
        row.expires_at = datetime.now(UTC) - timedelta(seconds=1)
        session.commit()
    assert client.get(f"/api/v1/public/reports/{token}").status_code == 404


def test_resend_delivery_uses_backend_credentials_and_handles_provider_failure(monkeypatch):
    settings = Settings(resend_api_key="private-key", resend_from_email="reports@example.com")
    captured = {}

    def post(url, **kwargs):
        captured.update(url=url, kwargs=kwargs)
        return type("Response", (), {"status_code": 200})()

    monkeypatch.setattr("app.services.email.httpx.post", post)
    send_report_email(
        settings, "recipient@example.com", "https://app.example/reports/token", "$1.25"
    )
    assert captured["url"] == "https://api.resend.com/emails"
    assert captured["kwargs"]["headers"]["Authorization"] == "Bearer private-key"
    assert captured["kwargs"]["json"]["to"] == ["recipient@example.com"]

    monkeypatch.setattr(
        "app.services.email.httpx.post",
        lambda *_args, **_kwargs: type("Response", (), {"status_code": 429})(),
    )
    with pytest.raises(EmailDeliveryError, match="HTTP 429"):
        send_report_email(
            settings, "recipient@example.com", "https://app.example/reports/token", "$1.25"
        )
    with pytest.raises(EmailDeliveryError, match="not configured"):
        send_report_email(
            Settings(_env_file=None),
            "recipient@example.com",
            "https://app.example/reports/token",
            "$1.25",
        )


def test_email_cors_preflight_allows_management_header():
    response = TestClient(app).options(
        "/api/v1/reports/1/email",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type,x-report-management-token",
        },
    )
    assert response.status_code == 200
    assert "x-report-management-token" in response.headers["access-control-allow-headers"].lower()


def test_pg_report_protection_fixture_repr_redacts_settings(pg_report_protection):
    rendered = repr(pg_report_protection)
    assert "<redacted>" in rendered
    assert "Settings(" not in rendered
    assert "postgresql://" not in rendered
    assert "postgresql+psycopg://" not in rendered


def test_group_report_is_immutable_and_private(report_client):
    client, factory = report_client
    line_a = make_payload()["workload"]
    line_b = {
        **line_a,
        "name": "Second line",
        "provider_id": "mistral",
        "model_id": "mistral-5-flash",
        "monthly_requests": 2000,
    }
    group = client.post(
        "/api/v1/workload-groups", json={"name": "Combined", "lines": [line_a, line_b]}
    )
    assert group.status_code == 201, group.text
    gid = group.json()["id"]
    saved_lines = group.json()["lines"]
    created = client.post(
        "/api/v1/reports",
        json={
            "workload_group_id": gid,
            "lead": {"name": "Private Person", "email": "private@example.com"},
        },
    )
    assert created.status_code == 201, created.text
    token = created.json()["public_url"].rsplit("/", 1)[-1]
    public = client.get(f"/api/v1/public/reports/{token}")
    assert public.status_code == 200
    report = public.json()["report"]
    assert [line["id"] for line in report["workload_lines"]] == [x["id"] for x in saved_lines]
    assert len(report["workload_lines"]) == 2
    assert report["optimization"]["baseline"]["monthly_total_usd"]
    assert report["optimization"]["meterline"]["available"]
    assert report["optimization"]["combined_with_meterline"]["available"]
    assert "private@example.com" not in public.text
    assert len(report["workload_lines"][0]["recommendations"]["recommendations"]) > 0
    client.put(
        f"/api/v1/workload-groups/{gid}", json={"name": "Changed", "lines": [line_b, line_a]}
    )
    client.delete(f"/api/v1/workload-groups/{gid}")
    preserved = client.get(f"/api/v1/public/reports/{token}").json()["report"]
    assert preserved["workload_lines"] == report["workload_lines"]
    assert preserved["optimization"] == report["optimization"]
    with factory() as session:
        assert (
            session.get(Report, created.json()["report_id"]).report_data["workload_lines"]
            == report["workload_lines"]
        )


def test_group_report_retains_current_cost_when_no_model_meets_requirements(report_client):
    client, _factory = report_client
    supported_line = make_payload()["workload"]
    no_downgrade_line = {
        **supported_line,
        "name": "Mistral summarisation with frontier requirement",
        "provider_id": "mistral",
        "model_id": "mistral-5-flash",
        "task_type": "summarisation",
        "quality_requirement": "frontier",
        "batch_request_percentage": 0,
    }
    group = client.post(
        "/api/v1/workload-groups",
        json={"name": "No downgrade", "lines": [supported_line, no_downgrade_line]},
    )
    assert group.status_code == 201, group.text
    created = client.post(
        "/api/v1/reports",
        json={
            "workload_group_id": group.json()["id"],
            "lead": {"name": "No downgrade", "email": "no-downgrade@example.com"},
        },
    )
    assert created.status_code == 201, created.text
    line = created.json()["report"]["workload_lines"][1]
    assert line["recommendations"]["recommendations"] == []
    assert line["recommendations"]["eligibility_status"] == "no_eligible_downgrade"
    assert "current workload" in line["recommendations"]["eligibility_notice"]
    assert Decimal(line["optimization"]["baseline"]["monthly_total_usd"]) > 0


def test_guest_can_create_and_share_single_workload_report_without_email(report_client):
    client, factory = report_client
    previous = app.dependency_overrides.pop(require_account, None)
    workload = make_payload()["workload"]
    try:
        response = client.post(
            "/api/v1/public/reports",
            json={
                "workloads": [workload],
                "optimization": {"workload": workload},
            },
        )
        assert response.status_code == 201, response.text
        created = response.json()
        assert created["report"]["workload"]["name"] == workload["name"]
        token = created["public_url"].rsplit("/", 1)[-1]
        public = client.get(f"/api/v1/public/reports/{token}")
        assert public.status_code == 200
        assert "email" not in public.text.lower()
        assert "management_token" not in public.text
        with factory() as session:
            row = session.get(Report, created["report_id"])
            assert row.owner_user_id is None
            assert row.owner_organization_id is None
            assert session.query(Lead).filter_by(report_id=row.id).count() == 0
    finally:
        if previous is not None:
            app.dependency_overrides[require_account] = previous


def test_guest_multi_workload_report_snapshots_lines_and_keeps_lead_private(report_client):
    client, factory = report_client
    previous = app.dependency_overrides.pop(require_account, None)
    first = make_payload()["workload"]
    second = {
        **first,
        "name": "Nightly summary",
        "provider_id": "mistral",
        "model_id": "mistral-5-flash",
        "task_type": "summarisation",
        "quality_requirement": "cheapest",
        "monthly_requests": 200,
    }
    lines = [first, second]
    try:
        response = client.post(
            "/api/v1/public/reports",
            json={
                "workloads": lines,
                "optimization": {"workload_lines": lines, "meterline": {"enabled": True}},
                "lead": {
                    "name": "Guest Contact",
                    "email": "guest-contact@example.com",
                    "company": "Private Company",
                },
            },
        )
        assert response.status_code == 201, response.text
        created = response.json()
        token = created["public_url"].rsplit("/", 1)[-1]
        public = client.get(f"/api/v1/public/reports/{token}")
        assert public.status_code == 200
        report = public.json()["report"]
        assert [line["position"] for line in report["workload_lines"]] == [0, 1]
        assert [line["workload"]["name"] for line in report["workload_lines"]] == [
            "Report workload",
            "Nightly summary",
        ]
        assert all(line["recommendations"] is not None for line in report["workload_lines"])
        assert Decimal(report["optimization"]["baseline"]["monthly_total_usd"]) > 0
        for private_value in ("guest-contact@example.com", "Guest Contact", "Private Company"):
            assert private_value not in public.text
        with factory() as session:
            row = session.get(Report, created["report_id"])
            assert row.owner_user_id is None
            lead = session.query(Lead).filter_by(report_id=row.id).one()
            assert lead.email == "guest-contact@example.com"
    finally:
        if previous is not None:
            app.dependency_overrides[require_account] = previous


def test_lead_role_spend_band_and_price_drop_preference_are_persisted_privately(report_client):
    client, factory = report_client
    payload = make_payload()
    payload["lead"].update(
        {"role": "Engineering", "spend_band": "under_50", "price_drop_signup": True}
    )
    created = client.post("/api/v1/reports", json=payload)
    assert created.status_code == 201, created.text
    token = created.json()["public_url"].rsplit("/", 1)[-1]
    public_text = client.get(f"/api/v1/public/reports/{token}").text
    assert "Engineering" not in public_text
    assert "under_50" not in public_text
    assert "price_drop_signup" not in public_text
    with factory() as session:
        lead = session.query(Lead).filter(Lead.report_id == created.json()["report_id"]).one()
        assert (lead.role, lead.spend_band, lead.price_drop_signup) == (
            "Engineering",
            "under_50",
            True,
        )
