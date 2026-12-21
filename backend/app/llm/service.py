from decimal import Decimal
from typing import Any

from pydantic import ValidationError

from app.llm.client import OpenRouterClient, OpenRouterError
from app.llm.config import OpenRouterConfig
from app.llm.prompts import build_messages
from app.pricing.catalog import models
from app.schemas.intake import RecommendationResponse


def _fallback(response: RecommendationResponse, notice: str) -> RecommendationResponse:
    ranked = [
        item.model_copy(
            update={
                "ranking": index,
                "reasoning": (
                    "Ranked by Lecortar's deterministic monthly cost ordering. "
                    "Costs are calculated by the provider pricing engine."
                ),
                "capability_matches": [],
                "trade_offs": _trade_offs(item.monthly_total_usd, response),
            }
        )
        for index, item in enumerate(response.recommendations, start=1)
    ]
    return response.model_copy(
        update={
            "recommendations": ranked,
            "reasoning_mode": "deterministic_fallback",
            "reasoning_notice": notice,
        }
    )


def _trade_offs(cost: Decimal, response: RecommendationResponse) -> list[str]:
    if not response.recommendations:
        return []
    lowest = min(item.monthly_total_usd for item in response.recommendations)
    if cost == lowest:
        return ["Lowest estimated monthly cost among pricing-compatible candidates."]
    return [f"${(cost - lowest):.2f}/month above the lowest-cost compatible candidate."]


def enrich_recommendations(
    workload: dict[str, Any],
    response: RecommendationResponse,
    config: OpenRouterConfig,
    client: OpenRouterClient | None = None,
) -> RecommendationResponse:
    if not response.recommendations:
        return _fallback(response, "No compatible candidates were available for LLM ranking.")
    if not config.enabled:
        return _fallback(
            response, "LLM reasoning is disabled; deterministic pricing ranking returned."
        )
    if config.provider.lower() != "openrouter":
        return _fallback(
            response, "Configured LLM provider is unsupported; deterministic ranking returned."
        )
    if not config.api_key:
        return _fallback(
            response, "OpenRouter API key is not configured; deterministic ranking returned."
        )

    catalog_models = {(item["provider_id"], item["model_id"]): item for item in models()}
    candidates = [
        {
            "model_id": item.model_id,
            "provider_id": item.provider_id,
            "display_name": item.display_name,
            "monthly_cost_usd": str(item.monthly_total_usd),
            "annual_cost_usd": str(item.annual_total_usd),
            "context_limit_tokens": catalog_models[(item.provider_id, item.model_id)][
                "context_limit"
            ],
            "verified_pricing_features": item.compatible_pricing_features,
            "task_capability_evidence": "unavailable",
        }
        for item in response.recommendations
    ]
    allowed_ids = {item["model_id"] for item in candidates}
    try:
        ranking = (
            (client or OpenRouterClient(config))
            .rank(build_messages(workload, candidates))
            .ranked_model_ids
        )
        if set(ranking) != allowed_ids or len(ranking) != len(allowed_ids):
            raise OpenRouterError("OpenRouter ranking did not match candidate allowlist")
    except (OpenRouterError, ValidationError):
        return _fallback(
            response,
            "OpenRouter reasoning was unavailable or invalid; "
            "deterministic pricing ranking returned.",
        )

    by_id = {item.model_id: item for item in response.recommendations}
    lowest = min(item.monthly_total_usd for item in response.recommendations)
    ranked = []
    for position, model_id in enumerate(ranking, start=1):
        item = by_id[model_id]
        ranked.append(
            item.model_copy(
                update={
                    "ranking": position,
                    "reasoning": (
                        "OpenRouter ranked this candidate using the supplied workload and "
                        "catalog-verified pricing metadata. The displayed costs are recalculated "
                        "by Lecortar's provider pricing engine. No task capability was claimed."
                    ),
                    "capability_matches": [],
                    "trade_offs": (
                        ["Lowest estimated monthly cost among pricing-compatible candidates."]
                        if item.monthly_total_usd == lowest
                        else [
                            f"${(item.monthly_total_usd - lowest):.2f}/month above the "
                            "lowest-cost compatible candidate."
                        ]
                    ),
                }
            )
        )
    return response.model_copy(
        update={
            "recommendations": ranked,
            "reasoning_mode": "openrouter",
            "reasoning_notice": (
                "OpenRouter selected the ordering. Prices and compatibility are verified and "
                "calculated by Lecortar; task capability evidence is unavailable."
            ),
        }
    )
