from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.pricing.capabilities import CapabilityEvidence, get_capabilities
from app.schemas.optimization import (
    BatchScenario,
    CacheScenario,
    OptimizationRequest,
    RouteAllocation,
)
from app.schemas.workload import WorkloadCreate
from app.services.optimization import simulate


def workload(provider="openai", model="gpt-6-luna", **updates):
    values = {
        "name": "test",
        "provider_id": provider,
        "model_id": model,
        "monthly_requests": 1000,
        "avg_input_tokens": 1000,
        "avg_output_tokens": 500,
    }
    values.update(updates)
    return WorkloadCreate(**values)


def scenario(base=None, caching=None, batch=None, routes=None):
    return OptimizationRequest(
        workload=base or workload(),
        caching=caching or CacheScenario(),
        batch=batch or BatchScenario(),
        routes=routes or [],
    )


def test_zero_cache_hits_charges_all_eligible_input_as_writes():
    result = simulate(
        scenario(caching=CacheScenario(enabled=True, cache_hit_rate=0, cache_write_ttl="30m"))
    )
    assert result.prompt_caching.monthly_total_usd > result.baseline.monthly_total_usd
    assert result.prompt_caching.monthly_savings_usd < 0


def test_full_cache_hits_use_cached_read_price_and_no_write_tokens():
    result = simulate(scenario(caching=CacheScenario(enabled=True, cache_hit_rate=100)))
    assert result.prompt_caching.monthly_total_usd < result.baseline.monthly_total_usd
    assert result.prompt_caching.annual_total_usd == result.prompt_caching.monthly_total_usd * 12


def test_cache_write_cost_can_exceed_read_savings():
    result = simulate(
        scenario(
            base=workload("anthropic", "claude-haiku-5-5"),
            caching=CacheScenario(enabled=True, cache_hit_rate=0, cache_write_ttl="1h"),
        )
    )
    assert result.prompt_caching.monthly_savings_usd < 0


@pytest.mark.parametrize(
    "provider,model,ttl",
    [
        ("anthropic", "claude-haiku-5-5", "5m"),
        ("anthropic", "claude-haiku-5-5", "1h"),
        ("openai", "gpt-6-luna", "30m"),
        ("openai", "gpt-6-luna", "12h"),
    ],
)
def test_catalog_strategy_handles_supported_ttls(provider, model, ttl):
    result = simulate(
        scenario(
            base=workload(provider, model),
            caching=CacheScenario(enabled=True, cache_hit_rate=50, cache_write_ttl=ttl),
        )
    )
    assert result.prompt_caching.available


def test_unsupported_cache_ttl_is_reported_as_unavailable():
    result = simulate(
        scenario(
            base=workload("anthropic", "claude-haiku-5-5"),
            caching=CacheScenario(enabled=True, cache_write_ttl="unsupported"),
        )
    )
    assert not result.prompt_caching.available
    assert result.prompt_caching.exclusions


def test_unsupported_cache_provider_is_reported_as_unavailable():
    result = simulate(
        scenario(
            base=workload("deepseek", "deepseek-flash", peak_request_percentage=50),
            caching=CacheScenario(enabled=True, cache_hit_rate=50),
        )
    )
    assert not result.prompt_caching.available
    assert result.prompt_caching.exclusions


@pytest.mark.parametrize("percentage", [0, 25, 100])
def test_batch_zero_partial_and_full_percentages(percentage):
    result = simulate(
        scenario(
            base=workload("google", "gemini-3.8-flash"),
            batch=BatchScenario(enabled=True, batch_request_percentage=percentage),
        )
    )
    assert result.batch_processing.available
    assert (
        result.batch_processing.annual_total_usd == result.batch_processing.monthly_total_usd * 12
    )


def test_unsupported_batch_is_reported_without_regular_price_fallback():
    result = simulate(
        scenario(
            base=workload("deepseek", "deepseek-flash", peak_request_percentage=50),
            batch=BatchScenario(enabled=True, batch_request_percentage=10),
        )
    )
    assert not result.batch_processing.available
    assert result.batch_processing.exclusions


def test_zero_percent_batch_equals_baseline():
    result = simulate(
        scenario(
            base=workload("google", "gemini-3.8-flash"),
            batch=BatchScenario(enabled=True, batch_request_percentage=0),
        )
    )
    assert result.batch_processing.monthly_total_usd == result.baseline.monthly_total_usd


def test_routing_prorates_each_model_and_keeps_unrouted_traffic_on_baseline():
    result = simulate(
        scenario(
            routes=[
                RouteAllocation(
                    provider_id="mistral", model_id="mistral-5-flash", traffic_percentage=25
                ),
                RouteAllocation(
                    provider_id="google", model_id="gemini-3.8-flash", traffic_percentage=25
                ),
            ]
        )
    )
    assert result.model_routing.available
    assert len(result.model_routing.pricing_versions) == 3


@pytest.mark.parametrize(
    "routes",
    [
        [
            RouteAllocation(
                provider_id="mistral", model_id="mistral-5-flash", traffic_percentage=100
            ),
            RouteAllocation(
                provider_id="google",
                model_id="gemini-3.8-flash",
                traffic_percentage=Decimal("0.01"),
            ),
        ],
        [RouteAllocation(provider_id="openai", model_id="gpt-6-luna", traffic_percentage=10)],
    ],
)
def test_invalid_routes_are_rejected(routes):
    with pytest.raises(ValidationError):
        scenario(routes=routes)


def test_combined_uses_one_traffic_allocation_and_applies_batch_and_cache_once():
    result = simulate(
        scenario(
            caching=CacheScenario(enabled=True, cache_hit_rate=100),
            batch=BatchScenario(enabled=True, batch_request_percentage=50),
            routes=[
                RouteAllocation(
                    provider_id="google",
                    model_id="gemini-3.8-flash",
                    traffic_percentage=40,
                )
            ],
        )
    )
    assert result.combined.available
    assert result.combined.monthly_total_usd > 0
    assert result.combined.annual_total_usd == result.combined.monthly_total_usd * 12
    assert "Traffic allocations are applied once" in " ".join(result.combined.assumptions)


def test_zero_usage_and_zero_cost_baseline_have_no_division_error():
    result = simulate(
        scenario(base=workload("openai", "gpt-6-luna", avg_input_tokens=0, avg_output_tokens=0))
    )
    assert result.baseline.monthly_total_usd == 0
    assert result.prompt_caching.savings_percentage is None


def test_no_routes_is_available_and_equal_to_baseline():
    result = simulate(scenario())
    assert result.model_routing.available
    assert result.model_routing.monthly_total_usd == result.baseline.monthly_total_usd
    assert "unknown" in result.capability_evidence.lower()


def test_capability_evidence_keeps_missing_and_unverified_records_unknown():
    evidence = get_capabilities("openai", "gpt-6-luna")
    assert any(
        item.capability == "task_type:chat" and item.status == "supported" for item in evidence
    )
    assert any(
        item.capability == "benchmark and quality equivalence" and item.status == "unknown"
        for item in evidence
    )
    assert get_capabilities("missing", "model") == []
    with pytest.raises(ValidationError):
        CapabilityEvidence(
            capability="task suitability",
            status="verified",
            source_url=None,
            verified_on=None,
            note="Invalid status must not be accepted.",
        )


def test_multi_workload_optimization_aggregates_independent_costs():
    first = workload("openai", "gpt-6-luna", name="chat", monthly_requests=1000)
    second = workload("mistral", "mistral-5-flash", name="summary", monthly_requests=2000)
    first_result = simulate(scenario(base=first))
    second_result = simulate(scenario(base=second))
    combined = simulate(OptimizationRequest(workload_lines=[first, second]))
    assert len(combined.workload_results) == 2
    assert combined.baseline.monthly_total_usd == (
        first_result.baseline.monthly_total_usd + second_result.baseline.monthly_total_usd
    )
    assert combined.baseline.annual_total_usd == combined.baseline.monthly_total_usd * 12


def test_multi_workload_request_rejects_ambiguous_single_and_multi_inputs():
    with pytest.raises(ValidationError):
        OptimizationRequest()
    with pytest.raises(ValidationError):
        OptimizationRequest(
            workload=workload("openai", "gpt-6-luna"),
            workload_lines=[workload("mistral", "mistral-5-flash")],
        )


def test_meterline_applies_twenty_percent_only_to_eligible_capacity_once():
    base = workload("openai", "gpt-6-luna", monthly_requests=1000)
    result = simulate(
        OptimizationRequest(
            workload=base,
            meterline={"enabled": True, "eligible_capacity_percentage": 50},
        )
    )
    assert result.meterline.available
    assert result.meterline.monthly_total_usd == (
        result.baseline.monthly_total_usd * Decimal("0.90")
    ).quantize(Decimal("0.01"))
    assert result.meterline.monthly_savings_usd == (
        result.baseline.monthly_total_usd - result.meterline.monthly_total_usd
    )
    assert result.meterline.eligible_capacity_percentage == 50
    assert result.meterline.capacity_discount_percentage == 20
    assert result.meterline.capacity_discount_monthly_usd == (
        result.meterline.eligible_capacity_cost_monthly_usd * Decimal("0.2")
    )
    assert result.meterline.annual_total_usd == result.meterline.monthly_total_usd * 12


def test_meterline_combines_after_other_optimization_levers_without_double_counting():
    base = workload("openai", "gpt-6-luna", monthly_requests=1000)
    request = OptimizationRequest(
        workload=base.model_copy(update={"cache_write_ttl": "30m"}),
        caching={"enabled": True, "eligible_input_percentage": 100, "cache_hit_rate": 50},
        meterline={"enabled": True, "eligible_capacity_percentage": 100},
    )
    result = simulate(request)
    assert result.combined.available and result.combined_with_meterline.available
    assert result.combined_with_meterline.monthly_total_usd == (
        result.combined.monthly_total_usd * Decimal("0.80")
    ).quantize(Decimal("0.01"))
    assert result.combined_with_meterline.monthly_savings_usd == (
        result.baseline.monthly_total_usd - result.combined_with_meterline.monthly_total_usd
    )
    assert result.combined_with_meterline.eligible_capacity_percentage == 100
    assert result.combined_with_meterline.capacity_discount_monthly_usd == (
        result.combined_with_meterline.eligible_capacity_cost_monthly_usd * Decimal("0.2")
    )
