from fastapi.testclient import TestClient

from app.main import app
from app.pricing.catalog import get_model
from app.pricing.engine import calculate
from app.schemas.workload import WorkloadInput


def test_public_demo_is_explicitly_illustrative_and_uses_catalog_costs():
    response = TestClient(app).get("/api/v1/public/demo")
    assert response.status_code == 200
    data = response.json()
    assert data["illustrative"] is True
    assert "not provider billing" in data["notice"]
    assert len(data["recommendations"]) <= 3
    workload = WorkloadInput.model_validate(data["workload"])
    model, price = get_model(workload.provider_id, workload.model_id)
    calculated = calculate(model, price, workload)
    assert data["baseline_monthly_usd"] == str(calculated["monthly_total_usd"])
    assert data["baseline_annual_usd"] == str(calculated["annual_total_usd"])
