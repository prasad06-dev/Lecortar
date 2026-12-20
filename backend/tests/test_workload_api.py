from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.session import get_session
from app.main import app

engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)


@event.listens_for(engine, "connect")
def enable_sqlite_foreign_keys(connection, _record):
    connection.execute("PRAGMA foreign_keys=ON")


TestingSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
Base.metadata.create_all(engine)


def session_override():
    with TestingSession() as session:
        yield session


app.dependency_overrides[get_session] = session_override
client = TestClient(app)


def test_workload_crud_and_saved_estimate_snapshot():
    body = {
        "name": "API test",
        "provider_id": "openai",
        "model_id": "gpt-6-luna",
        "monthly_requests": 1000,
        "avg_input_tokens": 1000,
        "avg_output_tokens": 500,
        "cached_input_tokens_per_request": 0,
        "cache_write_tokens_per_request": 0,
        "cache_write_ttl": None,
        "batch_request_percentage": 0,
        "peak_request_percentage": None,
        "average_cache_storage_hours": None,
    }
    created = client.post("/api/v1/workloads", json=body)
    assert created.status_code == 201
    workload_id = created.json()["id"]
    estimate = client.post(f"/api/v1/workloads/{workload_id}/estimates")
    assert estimate.status_code == 201
    snapshot = estimate.json()
    history = client.get("/api/v1/estimates").json()
    assert any(item["id"] == snapshot["id"] for item in history)
    assert snapshot["workload_id"] == workload_id
    body["name"] = "edited"
    assert client.put(f"/api/v1/workloads/{workload_id}", json=body).json()["name"] == "edited"
    loaded = client.get(f"/api/v1/estimates/{snapshot['id']}").json()
    assert loaded["workload_snapshot"]["name"] == "API test"
    assert loaded["pricing_snapshot"]["version"] == loaded["pricing_version"]
    assert loaded["pricing_snapshot"]["provider_id"] == "openai"
    assert loaded["pricing_snapshot"]["model_id"] == "gpt-6-luna"
    assert loaded["pricing_snapshot"]["catalog_version"]
    assert loaded["breakdown"]
    assert client.delete(f"/api/v1/workloads/{workload_id}").status_code == 204
    historical = client.get(f"/api/v1/estimates/{snapshot['id']}").json()
    assert historical["monthly_total_usd"] == snapshot["monthly_total_usd"]
    assert historical["workload_id"] is None
    assert historical["workload_snapshot"]["name"] == "API test"


def test_invalid_workload_inputs_are_rejected():
    response = client.post(
        "/api/v1/workloads",
        json={
            "name": "bad",
            "provider_id": "openai",
            "model_id": "gpt-6-luna",
            "monthly_requests": -1,
            "avg_input_tokens": 0,
            "avg_output_tokens": 0,
        },
    )
    assert response.status_code == 422


def test_rejected_estimate_does_not_persist_partial_data():
    body = {
        "name": "missing peak assumption",
        "provider_id": "deepseek",
        "model_id": "deepseek-flash",
        "monthly_requests": 10,
        "avg_input_tokens": 10,
        "avg_output_tokens": 2,
    }
    before = client.get("/api/v1/workloads").json()
    response = client.post("/api/v1/estimates", json=body)
    assert response.status_code == 422
    assert client.get("/api/v1/workloads").json() == before


def test_blank_workload_name_is_rejected():
    response = client.post(
        "/api/v1/workloads",
        json={
            "name": " ",
            "provider_id": "openai",
            "model_id": "gpt-6-luna",
            "monthly_requests": 1,
            "avg_input_tokens": 0,
            "avg_output_tokens": 0,
        },
    )
    assert response.status_code == 422
