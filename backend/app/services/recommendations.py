from decimal import Decimal

from app.core.config import get_settings
from app.llm.config import openrouter_config
from app.llm.service import enrich_recommendations
from app.pricing.capabilities import capability_summary, get_capabilities
from app.pricing.catalog import get_model, models
from app.pricing.engine import calculate
from app.schemas.intake import IntakeDraft, ModelRecommendation, RecommendationResponse
from app.schemas.workload import WorkloadCreate

REQUIRED_FIELDS = ("monthly_requests", "avg_input_tokens", "avg_output_tokens")
_QUESTIONS = {
    "monthly_requests": "How many requests do you expect each month?",
    "avg_input_tokens": "What is the average number of input tokens per request?",
    "avg_output_tokens": "What is the average number of output tokens per request?",
}


def recommend_deterministic(workload: IntakeDraft) -> RecommendationResponse:
    missing = [field for field in REQUIRED_FIELDS if getattr(workload, field) is None]
    if missing:
        return RecommendationResponse(
            missing_fields=missing,
            clarification_questions=[_QUESTIONS[field] for field in missing],
            recommendations=[],
            excluded_models=[],
            capability_evidence=capability_summary(),
        )

    recommendations = []
    excluded_models = []
    for model in models():
        if workload.provider_id and workload.provider_id != model["provider_id"]:
            continue
        if workload.model_id and workload.model_id != model["model_id"]:
            continue
        try:
            selected_model, price = get_model(model["provider_id"], model["model_id"])
            payload = WorkloadCreate(
                name=workload.name or workload.application_purpose or "Intake recommendation",
                provider_id=model["provider_id"],
                model_id=model["model_id"],
                monthly_requests=workload.monthly_requests,
                avg_input_tokens=workload.avg_input_tokens,
                avg_output_tokens=workload.avg_output_tokens,
                cached_input_tokens_per_request=workload.cached_input_tokens_per_request or 0,
                cache_write_tokens_per_request=workload.cache_write_tokens_per_request or 0,
                cache_write_ttl=workload.cache_write_ttl,
                batch_request_percentage=workload.batch_request_percentage or Decimal(0),
                peak_request_percentage=workload.peak_request_percentage,
                average_cache_storage_hours=workload.average_cache_storage_hours,
            )
            result = calculate(selected_model, price, payload)
        except (ValueError, TypeError) as exc:
            excluded_models.append(f"{model['display_name']}: {exc}")
            continue
        evidence = get_capabilities(model["provider_id"], model["model_id"])
        verified = [item for item in evidence if item.status == "supported"]
        features = ["catalogued pricing", "workload accepted by provider pricing strategy"]
        features.extend(f"verified capability: {item.capability}" for item in verified)
        if payload.batch_request_percentage:
            features.append("batch pricing")
        if payload.cached_input_tokens_per_request:
            features.append("cached input pricing")
        if payload.cache_write_tokens_per_request:
            features.append("cache-write pricing")
        recommendations.append(
            ModelRecommendation(
                provider_id=model["provider_id"],
                model_id=model["model_id"],
                display_name=model["display_name"],
                pricing_version=price["version"],
                monthly_total_usd=result["monthly_total_usd"],
                annual_total_usd=result["annual_total_usd"],
                explanation=(
                    "This model has an effective catalog price and its provider pricing strategy "
                    "accepts the reviewed workload. It is ordered by estimated monthly cost."
                ),
                compatible_pricing_features=features,
                limitations=[item.note for item in evidence if item.status == "unknown"]
                or ["Task capability, quality, latency, and reliability evidence are unavailable."],
            )
        )
    recommendations.sort(key=lambda item: (item.monthly_total_usd, item.provider_id, item.model_id))
    if recommendations:
        lowest = recommendations[0].monthly_total_usd
        for item in recommendations:
            delta = item.monthly_total_usd - lowest
            if delta == 0:
                price_comparison = (
                    "It matches the lowest estimated monthly price in this catalog comparison."
                )
            else:
                price_comparison = (
                    f"It is ${delta} per month above the lowest-priced compatible catalog option."
                )
            item.explanation = (
                f"{price_comparison} The backend pricing strategy accepted the reviewed workload "
                f"and priced its catalogued features. {capability_summary()}"
            )
    # The first sorted entry is primary and the remaining entries are alternatives.
    return RecommendationResponse(
        missing_fields=[],
        clarification_questions=[],
        recommendations=recommendations,
        excluded_models=excluded_models,
        capability_evidence=capability_summary(),
    )


def recommend(workload: IntakeDraft) -> RecommendationResponse:
    deterministic = recommend_deterministic(workload)
    return enrich_recommendations(
        workload.model_dump(mode="json", exclude_none=True),
        deterministic,
        openrouter_config(get_settings()),
    )
