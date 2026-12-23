from fastapi import APIRouter

from app.pricing.catalog import CATALOG_VERSION, get_model
from app.pricing.engine import calculate
from app.schemas.demo import PublicDemoResponse
from app.schemas.intake import IntakeDraft
from app.schemas.workload import WorkloadInput
from app.services.recommendations import recommend_deterministic

router = APIRouter(prefix="/public", tags=["public demo"])


@router.get("/demo", response_model=PublicDemoResponse)
def public_demo() -> PublicDemoResponse:
    workload = WorkloadInput(
        name="Illustrative customer support assistant",
        provider_id="openai",
        model_id="gpt-6-luna",
        monthly_requests=10_000,
        avg_input_tokens=1_200,
        avg_output_tokens=300,
        task_type="chat",
        quality_requirement="good_enough",
        repeated_prefix_percentage=20,
    )
    model, price = get_model(workload.provider_id, workload.model_id)
    baseline = calculate(model, price, workload)
    intake = IntakeDraft.model_validate(workload.model_dump())
    recommendations = recommend_deterministic(intake)
    return PublicDemoResponse(
        illustrative=True,
        notice=(
            "Illustrative workload only. Costs use the current verified Lecortar catalog; "
            "they are not provider billing."
        ),
        catalog_version=CATALOG_VERSION,
        workload=workload,
        baseline_monthly_usd=baseline["monthly_total_usd"],
        baseline_annual_usd=baseline["annual_total_usd"],
        recommendations=recommendations.recommendations,
    )
