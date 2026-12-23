from decimal import Decimal

from app.core.config import get_settings  # noqa: F401 - retained test compatibility seam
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
            eligibility_status="no_eligible_downgrade",
            eligibility_notice=(
                "Complete the missing workload fields before comparing eligible models."
            ),
        )

    recommendations = []
    excluded_models = []
    for model in models():
        if workload.provider_id and workload.provider_id != model["provider_id"]:
            continue
        quality_tier = model.get("quality_tier", "unclassified")
        quality = workload.quality_requirement
        if quality == "frontier" and quality_tier != "flagship":
            excluded_models.append(
                f"{model['display_name']}: no documented flagship classification "
                "for frontier quality."
            )
            continue
        if quality == "good_enough" and quality_tier not in {"flagship", "mid_tier"}:
            excluded_models.append(
                f"{model['display_name']}: no documented mid-tier or flagship classification."
            )
            continue
        supported_tasks = model.get("supported_tasks", [])
        if supported_tasks and workload.task_type not in supported_tasks:
            excluded_models.append(
                f"{model['display_name']}: official catalog evidence does not list "
                f"{workload.task_type} as a supported task."
            )
            continue
        try:
            selected_model, price = get_model(model["provider_id"], model["model_id"])
            requested_cached = workload.cached_input_tokens_per_request or 0
            requested_writes = workload.cache_write_tokens_per_request or 0
            requested_batch = workload.batch_request_percentage or Decimal(0)
            candidate_limitations = []
            cache_supported = price.get("cached_input") is not None
            if requested_cached and not cache_supported:
                candidate_limitations.append(
                    "Cached-input pricing is not verified for this model; candidate cost treats "
                    "all input tokens at the standard input rate."
                )
            ttl = workload.cache_write_ttl
            cache_write_key = f"cache_write_{ttl}" if ttl else None
            cache_write_supported = bool(cache_write_key and price.get(cache_write_key) is not None)
            if requested_writes and not cache_write_supported:
                candidate_limitations.append(
                    "Cache-write pricing is not verified for this model; candidate cost treats "
                    "all input tokens at the standard input rate."
                )
            batch_supported = price.get("batch_multiplier") is not None or (
                price.get("batch_input") is not None and price.get("batch_output") is not None
            )
            if requested_batch and not batch_supported:
                candidate_limitations.append(
                    "Batch pricing is not verified for this model; no batch discount is included."
                )
            # Mistral documents cache and batch prices independently, but does not document
            # stacking them. Keep the cache calculation and omit unsupported batch savings.
            if (
                model["provider_id"] == "mistral"
                and requested_batch
                and requested_cached
                and cache_supported
                and batch_supported
            ):
                requested_batch = Decimal(0)
                candidate_limitations.append(
                    "Mistral cached-input and batch pricing cannot be stacked from verified data; "
                    "batch savings are omitted for this candidate."
                )
            payload = WorkloadCreate(
                name=workload.name or workload.application_purpose or "Intake recommendation",
                provider_id=model["provider_id"],
                model_id=model["model_id"],
                monthly_requests=workload.monthly_requests,
                avg_input_tokens=workload.avg_input_tokens,
                avg_output_tokens=workload.avg_output_tokens,
                cached_input_tokens_per_request=requested_cached if cache_supported else 0,
                cache_write_tokens_per_request=requested_writes if cache_write_supported else 0,
                cache_write_ttl=ttl if cache_write_supported else None,
                batch_request_percentage=requested_batch if batch_supported else Decimal(0),
                peak_request_percentage=workload.peak_request_percentage,
                average_cache_storage_hours=workload.average_cache_storage_hours,
                task_type=workload.task_type,
                quality_requirement=workload.quality_requirement,
                repeated_prefix_percentage=workload.repeated_prefix_percentage,
            )
            result = calculate(selected_model, price, payload)
        except (ValueError, TypeError) as exc:
            excluded_models.append(f"{model['display_name']}: {exc}")
            continue
        evidence = get_capabilities(model["provider_id"], model["model_id"])
        verified = [item for item in evidence if item.status == "supported"]
        matching_tasks = [
            item for item in verified if item.capability == f"task_type:{workload.task_type}"
        ]
        features = ["catalogued pricing", "workload accepted by provider pricing strategy"]
        features.extend(f"verified capability: {item.capability}" for item in matching_tasks)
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
                capability_matches=[item.capability for item in matching_tasks],
                limitations=candidate_limitations
                + (
                    [item.note for item in evidence if item.status == "unknown"]
                    or [
                        "Task capability, quality, latency, and reliability "
                        "evidence are unavailable."
                    ]
                )
                + ([model["availability_note"]] if model.get("availability_note") else []),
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
    recommendations = recommendations[:3]
    for rank, item in enumerate(recommendations, start=1):
        item.ranking = rank
    # The first sorted entry is primary and the remaining entries are alternatives.
    return RecommendationResponse(
        missing_fields=[],
        clarification_questions=[],
        recommendations=recommendations,
        excluded_models=excluded_models,
        capability_evidence=capability_summary(),
        eligibility_status="eligible" if recommendations else "no_eligible_downgrade",
        eligibility_notice=(
            ""
            if recommendations
            else "No catalogued model meets the selected task and quality requirements. "
            "The current workload and its current-model cost remain available; no downgrade "
            "savings are assumed."
        ),
    )


def recommend(workload: IntakeDraft) -> RecommendationResponse:
    # OpenRouter is reserved for workload parsing. Candidate selection and ranking
    # stay deterministic and are derived only from validated pricing compatibility.
    return recommend_deterministic(workload)
