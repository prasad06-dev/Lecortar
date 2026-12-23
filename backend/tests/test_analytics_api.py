from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.deps import require_account
from app.db.base import Base
from app.db.session import get_session
from app.main import app
from app.models import AccountUser, CostCalculation, Report


@pytest.fixture
def analytics_client():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)

    def session_override():
        with factory() as session:
            yield session

    previous_session = app.dependency_overrides.get(get_session)
    previous_account = app.dependency_overrides.get(require_account)
    app.dependency_overrides[get_session] = session_override
    with factory() as session:
        owner = AccountUser(
            email="analytics@example.com",
            password_hash="test-only",
            account_type="individual",
            email_verified_at=datetime.now(UTC),
        )
        other = AccountUser(
            email="other-analytics@example.com",
            password_hash="test-only",
            account_type="individual",
            email_verified_at=datetime.now(UTC),
        )
        session.add_all([owner, other])
        session.flush()
        owner_id, other_id = owner.id, other.id
        now = datetime.now(UTC)
        session.add_all(
            [
                CostCalculation(
                    owner_user_id=owner_id,
                    workload_id=11,
                    catalog_version="test-catalog-v1",
                    pricing_version="openai-price-v1",
                    workload_snapshot={
                        "name": "Search",
                        "provider_id": "openai",
                        "model_id": "alpha",
                    },
                    pricing_snapshot={
                        "provider_id": "openai",
                        "model_id": "alpha",
                        "effective_from": "2026-12-01",
                    },
                    result_snapshot={
                        "monthly_total_usd": "1000",
                        "annual_total_usd": "12000",
                        "currency": "USD",
                        "breakdown": [],
                        "assumptions": [],
                    },
                    created_at=now - timedelta(days=28),
                ),
                CostCalculation(
                    owner_user_id=owner_id,
                    workload_id=12,
                    catalog_version="test-catalog-v1",
                    pricing_version="mistral-price-v1",
                    workload_snapshot={
                        "name": "Summary",
                        "provider_id": "mistral",
                        "model_id": "beta",
                    },
                    pricing_snapshot={
                        "provider_id": "mistral",
                        "model_id": "beta",
                        "effective_from": "2026-12-01",
                    },
                    result_snapshot={
                        "monthly_total_usd": "300",
                        "annual_total_usd": "3600",
                        "currency": "USD",
                        "breakdown": [],
                        "assumptions": [],
                    },
                    created_at=now - timedelta(days=14),
                ),
                CostCalculation(
                    owner_user_id=other_id,
                    workload_id=13,
                    catalog_version="test-catalog-v1",
                    pricing_version="private-price-v1",
                    workload_snapshot={
                        "name": "Private",
                        "provider_id": "deepseek",
                        "model_id": "secret",
                    },
                    pricing_snapshot={
                        "provider_id": "deepseek",
                        "model_id": "secret",
                        "effective_from": "2026-12-01",
                    },
                    result_snapshot={
                        "monthly_total_usd": "9999",
                        "annual_total_usd": "119988",
                        "currency": "USD",
                        "breakdown": [],
                        "assumptions": [],
                    },
                    created_at=now - timedelta(days=2),
                ),
                Report(
                    owner_user_id=owner_id,
                    token_hash="a" * 64,
                    management_token_hash="b" * 64,
                    report_data={
                        "workload_group_id": 90,
                        "workload_lines": [
                            {
                                "id": 1,
                                "position": 0,
                                "workload": {
                                    "name": "Search group",
                                    "provider_id": "openai",
                                    "model_id": "alpha",
                                },
                                "optimization": {
                                    "baseline": {"monthly_total_usd": "100"},
                                    "combined": {"available": True, "monthly_total_usd": "90"},
                                },
                            },
                            {
                                "id": 2,
                                "position": 1,
                                "workload": {
                                    "name": "Summary group",
                                    "provider_id": "mistral",
                                    "model_id": "beta",
                                },
                                "optimization": {
                                    "baseline": {"monthly_total_usd": "200"},
                                    "combined_with_meterline": {
                                        "available": True,
                                        "monthly_total_usd": "160",
                                    },
                                },
                            },
                        ],
                        "optimization": {"baseline": {"monthly_total_usd": "300"}},
                    },
                    expires_at=now + timedelta(days=20),
                    created_at=now - timedelta(days=1),
                ),
            ]
        )
        session.commit()
        account = session.get(AccountUser, owner_id)

    app.dependency_overrides[require_account] = lambda: account
    with TestClient(app) as client:
        yield client
    if previous_session is None:
        app.dependency_overrides.pop(get_session, None)
    else:
        app.dependency_overrides[get_session] = previous_session
    if previous_account is None:
        app.dependency_overrides.pop(require_account, None)
    else:
        app.dependency_overrides[require_account] = previous_account
    Base.metadata.drop_all(engine)
    engine.dispose()


def test_dashboard_analytics_reconciles_saved_estimates_and_report_lines(analytics_client):
    response = analytics_client.get("/api/v1/analytics/dashboard?days=365&aggregation=week")
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["aggregation"] == "week"
    assert data["snapshot_count"] == 4
    assert data["baseline_monthly_usd"] == "1600"
    assert data["optimized_monthly_usd"] == "1550"
    assert data["monthly_savings_usd"] == "50"
    assert data["annual_savings_usd"] == "600"
    assert [item["label"] for item in data["provider_distribution"]] == ["openai", "mistral"]
    assert data["provider_distribution"][0]["baseline_monthly_usd"] == "1100"
    assert all("secret" not in item["model_id"] for item in data["snapshots"])
    assert len(data["trend"]) >= 2


def test_dashboard_analytics_filters_by_workload_and_provider(analytics_client):
    response = analytics_client.get(
        "/api/v1/analytics/dashboard?days=365&aggregation=day&workload_id=11&provider_id=openai"
    )
    assert response.status_code == 200
    data = response.json()
    assert data["snapshot_count"] == 1
    assert data["snapshots"][0]["workload_name"] == "Search"
    assert data["baseline_monthly_usd"] == "1000"
