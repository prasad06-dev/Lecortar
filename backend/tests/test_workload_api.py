from datetime import UTC, datetime

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.deps import require_account
from app.db.base import Base
from app.db.session import get_session
from app.main import app
from app.models import AccountUser

engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)


@event.listens_for(engine, "connect")
def enable_sqlite_foreign_keys(connection, _record):
    connection.execute("PRAGMA foreign_keys=ON")


TestingSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
Base.metadata.create_all(engine)
with TestingSession() as session:
    test_account = AccountUser(
        email="workload-tests@example.com",
        password_hash="test-only",
        account_type="individual",
        email_verified_at=datetime.now(UTC),
    )
    session.add(test_account)
    session.commit()
    TEST_ACCOUNT_ID = test_account.id


def session_override():
    with TestingSession() as session:
        yield session


def account_override():
    with TestingSession() as session:
        yield session.get(AccountUser, TEST_ACCOUNT_ID)


app.dependency_overrides[get_session] = session_override
app.dependency_overrides[require_account] = account_override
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
    analytics = client.get(
        f"/api/v1/analytics/estimates?days=365&workload_id={workload_id}&provider_id=openai"
    )
    assert analytics.status_code == 200
    assert len(analytics.json()) == 1
    point = analytics.json()[0]
    assert point["estimate_id"] == snapshot["id"]
    assert point["workload_name"] == "API test"
    assert point["provider_id"] == "openai"
    assert point["estimated_monthly_usd"] == snapshot["monthly_total_usd"]
    assert "actual" not in point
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


def test_group_line_crud_preserves_ids_and_order():
    line = {
        "name": "line",
        "provider_id": "openai",
        "model_id": "gpt-6-luna",
        "monthly_requests": 10,
        "avg_input_tokens": 20,
        "avg_output_tokens": 5,
    }
    created = client.post("/api/v1/workload-groups", json={"name": "group", "lines": [line, line]})
    assert created.status_code == 201, created.text
    gid = created.json()["id"]
    ids = [x["id"] for x in created.json()["lines"]]
    added = client.post(
        f"/api/v1/workload-groups/{gid}/lines", json={"workload": line, "position": 1}
    )
    assert added.status_code == 201, added.text
    new_id = added.json()["id"]
    order = [ids[1], new_id, ids[0]]
    assert client.put(f"/api/v1/workload-groups/{gid}/lines/order", json=order).status_code == 200
    assert [x["id"] for x in client.get(f"/api/v1/workload-groups/{gid}/lines").json()] == order
    edited = dict(
        line,
        name="edited",
        task_type="code_generation",
        quality_requirement="frontier",
        repeated_prefix_percentage=25,
    )
    response = client.put(f"/api/v1/workload-groups/{gid}/lines/{new_id}", json=edited)
    assert response.status_code == 200 and response.json()["id"] == new_id
    assert response.json()["task_type"] == "code_generation"
    assert client.get(f"/api/v1/workload-groups/{gid}/lines/{new_id}").json()["name"] == "edited"
    assert client.delete(f"/api/v1/workload-groups/{gid}/lines/{new_id}").status_code == 204
    assert [x["id"] for x in client.get(f"/api/v1/workload-groups/{gid}/lines").json()] == [
        ids[1],
        ids[0],
    ]


def test_group_line_missing_and_invalid_order_rejected():
    assert client.get("/api/v1/workload-groups/999999/lines").status_code == 404
    assert client.get("/api/v1/workload-groups/999999/lines/999999").status_code == 404
    line = {
        "name": "line",
        "provider_id": "openai",
        "model_id": "gpt-6-luna",
        "monthly_requests": 10,
        "avg_input_tokens": 20,
        "avg_output_tokens": 5,
    }
    group = client.post(
        "/api/v1/workload-groups", json={"name": "group", "lines": [line, line]}
    ).json()
    assert (
        client.put(
            f"/api/v1/workload-groups/{group['id']}/lines/order", json=[group["lines"][0]["id"]]
        ).status_code
        == 422
    )


def test_reorder_route_precedes_dynamic_line_route():
    from app.api.v1.workloads import reorder_group_lines, router

    routes = list(router.routes)
    reorder = next(i for i, route in enumerate(routes) if route.path.endswith("/lines/order"))
    dynamic = next(i for i, route in enumerate(routes) if route.path.endswith("/lines/{line_id}"))
    assert reorder < dynamic
    assert routes[reorder].endpoint is reorder_group_lines


def test_group_create_and_retrieve_emit_numeric_decimal_metadata():
    line = {
        "name": "numeric",
        "provider_id": "openai",
        "model_id": "gpt-6-luna",
        "monthly_requests": 5,
        "avg_input_tokens": 10,
        "avg_output_tokens": 2,
        "repeated_prefix_percentage": 25,
        "batch_request_percentage": 12.5,
        "peak_request_percentage": 30,
        "average_cache_storage_hours": 24,
    }
    response = client.post(
        "/api/v1/workload-groups", json={"name": "numeric", "lines": [line, line]}
    )
    assert response.status_code == 201, response.text
    group_id = response.json()["id"]
    for result in (response.json(), client.get(f"/api/v1/workload-groups/{group_id}").json()):
        actual = result["lines"][0]
        for field in (
            "repeated_prefix_percentage",
            "batch_request_percentage",
            "peak_request_percentage",
            "average_cache_storage_hours",
        ):
            assert isinstance(actual[field], (int, float)) and not isinstance(
                actual[field], bool
            ), (field, actual[field])
