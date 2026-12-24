from datetime import UTC, datetime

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
from app.models import AccountUser

client = TestClient(app)


@pytest.fixture(autouse=True)
def keep_recommendation_tests_offline(monkeypatch):
    monkeypatch.setattr(
        "app.services.recommendations.get_settings",
        lambda: Settings(llm_enabled=False),
    )
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    with factory() as session:
        account = AccountUser(
            email="intake-tests@example.com",
            password_hash="test-only",
            account_type="individual",
            email_verified_at=datetime.now(UTC),
        )
        session.add(account)
        session.commit()
        account_id = account.id

    def session_override():
        with factory() as session:
            yield session

    previous = app.dependency_overrides.get(get_session)
    previous_account = app.dependency_overrides.get(require_account)
    app.dependency_overrides[get_session] = session_override

    def account_override():
        with factory() as session:
            yield session.get(AccountUser, account_id)

    app.dependency_overrides[require_account] = account_override
    settings = Settings(
        _env_file=None,
        llm_enabled=False,
        rate_limit_hash_secret="test-rate-secret",
        lead_rate_limit_requests=100,
    )
    monkeypatch.setattr("app.api.v1.intake.get_settings", lambda: settings)
    monkeypatch.setattr("app.services.intake.get_settings", lambda: settings)
    monkeypatch.setattr("app.api.v1.optimizations.get_settings", lambda: settings)
    yield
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


def test_intake_extracts_supported_quantities_without_inventing_missing_values():
    response = client.post(
        "/api/v1/intake/parse",
        json={
            "description": (
                "A support app gets 12k requests/month, 2k input tokens and 400 output tokens."
            )
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["workload"]["monthly_requests"] == 12_000
    assert body["workload"]["avg_input_tokens"] == 2_000
    assert body["workload"]["avg_output_tokens"] == 400
    assert body["missing_fields"] == []
    # The description gives no explicit application purpose or name to infer.
    assert body["inferred_fields"] == []
    assert body["extraction_method"] == "deterministic"


def test_guest_intake_and_recommendations_work_without_account_override():
    previous = app.dependency_overrides.pop(require_account, None)
    try:
        parsed = client.post(
            "/api/v1/intake/parse",
            json={
                "description": (
                    "A support workload uses 100 requests/month, 200 input and 50 output tokens."
                )
            },
        )
        assert parsed.status_code == 200, parsed.text
        assert parsed.json()["workload"]["monthly_requests"] == 100
        recommendation = client.post(
            "/api/v1/recommendations", json={"workload": parsed.json()["workload"]}
        )
        assert recommendation.status_code == 200, recommendation.text
        assert recommendation.json()["reasoning_mode"] == "deterministic_fallback"
        from app.schemas.intake import IntakeDraft
        from app.services.recommendations import recommend_deterministic

        expected = recommend_deterministic(IntakeDraft.model_validate(parsed.json()["workload"]))
        assert recommendation.json() == expected.model_dump(mode="json")
    finally:
        if previous is not None:
            app.dependency_overrides[require_account] = previous


def test_guest_cannot_access_private_workloads_or_organization_workspace():
    previous = app.dependency_overrides.pop(require_account, None)
    try:
        assert client.get("/api/v1/workloads").status_code == 401
        assert client.get("/api/v1/organizations/workspace").status_code == 401
    finally:
        if previous is not None:
            app.dependency_overrides[require_account] = previous


def test_intake_extracts_explicit_workload_and_pricing_features():
    response = client.post(
        "/api/v1/intake/parse",
        json={
            "description": (
                "Building a customer support chatbot for customer support, 1k requests/month, "
                "1k input tokens, 200 output tokens, 100 cached input tokens, "
                "50 cache-write tokens with TTL 5m, 10% requests in batch, "
                "20% at peak, cache storage for 24 hours."
            )
        },
    )
    assert response.status_code == 200
    draft = response.json()["workload"]
    assert draft["application_purpose"] == "customer support"
    assert draft["workload_type"] == "conversational"
    assert draft["cached_input_tokens_per_request"] == 100
    assert draft["cache_write_tokens_per_request"] == 50
    assert draft["cache_write_ttl"] == "5m"
    assert draft["batch_request_percentage"] == "10"
    assert draft["peak_request_percentage"] == "20"
    assert draft["average_cache_storage_hours"] == "24"


def test_intake_requests_clarification_for_missing_and_ambiguous_quantities():
    response = client.post(
        "/api/v1/intake/parse",
        json={"description": "I need an assistant for customer support with typical usage."},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["workload"]["monthly_requests"] is None
    assert body["workload"]["avg_input_tokens"] is None
    assert body["workload"]["avg_output_tokens"] is None
    assert body["missing_fields"] == ["monthly_requests", "avg_input_tokens", "avg_output_tokens"]
    assert len(body["clarification_questions"]) == 3


def test_extracted_out_of_range_values_are_reported_for_correction():
    response = client.post(
        "/api/v1/intake/parse",
        json={
            "description": (
                "A tool expects 2b requests/month, 12m input tokens and 20m output tokens."
            )
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["workload"]["monthly_requests"] is None
    assert body["workload"]["avg_input_tokens"] is None
    assert body["workload"]["avg_output_tokens"] is None
    assert len(body["validation_issues"]) == 3


def test_recommendations_share_engine_costs_and_return_alternatives():
    response = client.post(
        "/api/v1/recommendations",
        json={
            "workload": {
                "name": "Support assistant",
                "application_purpose": "customer support",
                "monthly_requests": 1000,
                "avg_input_tokens": 1000,
                "avg_output_tokens": 500,
            }
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["recommendations"]
    assert (
        body["recommendations"][0]["monthly_total_usd"]
        <= body["recommendations"][1]["monthly_total_usd"]
    )
    assert body["recommendations"][0]["pricing_version"]
    assert "unknown" in body["capability_evidence"].lower()
    assert all(item["limitations"] for item in body["recommendations"])


def test_recommendations_filter_unsupported_provider_workload_combinations():
    response = client.post(
        "/api/v1/recommendations",
        json={
            "workload": {
                "monthly_requests": 1000,
                "avg_input_tokens": 1000,
                "avg_output_tokens": 500,
                "provider_id": "deepseek",
                "batch_request_percentage": 25,
            }
        },
    )
    assert response.status_code == 200
    assert response.json()["recommendations"] == []
    assert any("DeepSeek" in item for item in response.json()["excluded_models"])


def test_recommendations_report_missing_information_before_estimation():
    response = client.post("/api/v1/recommendations", json={"workload": {}})
    assert response.status_code == 200
    assert response.json()["recommendations"] == []
    assert response.json()["missing_fields"] == [
        "monthly_requests",
        "avg_input_tokens",
        "avg_output_tokens",
    ]


def test_invalid_intake_values_are_rejected_by_schema():
    response = client.post(
        "/api/v1/recommendations",
        json={"workload": {"monthly_requests": -1, "avg_input_tokens": 0, "avg_output_tokens": 0}},
    )
    assert response.status_code == 422


def test_optimization_api_calculates_baseline_and_supported_batch():
    response = client.post(
        "/api/v1/optimizations/simulate",
        json={
            "workload": {
                "name": "Batch test",
                "provider_id": "google",
                "model_id": "gemini-3.8-flash",
                "monthly_requests": 1000,
                "avg_input_tokens": 1000,
                "avg_output_tokens": 500,
            },
            "batch": {"enabled": True, "batch_request_percentage": 100},
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["baseline"]["monthly_total_usd"]
    assert body["batch_processing"]["available"] is True
    assert body["batch_processing"]["monthly_total_usd"] < body["baseline"]["monthly_total_usd"]
    assert body["batch_processing"]["pricing_versions"]


def test_guest_optimization_runs_without_account_override():
    previous = app.dependency_overrides.pop(require_account, None)
    try:
        response = client.post(
            "/api/v1/optimizations/simulate",
            json={
                "workload": {
                    "name": "Guest workload",
                    "provider_id": "openai",
                    "model_id": "gpt-6-luna",
                    "monthly_requests": 100,
                    "avg_input_tokens": 200,
                    "avg_output_tokens": 50,
                }
            },
        )
        assert response.status_code == 200, response.text
        assert response.json()["baseline"]["monthly_total_usd"]
    finally:
        if previous is not None:
            app.dependency_overrides[require_account] = previous
