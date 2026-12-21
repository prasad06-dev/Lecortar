from datetime import date
from decimal import Decimal

import pytest

from app.pricing.catalog import get_model
from app.pricing.engine import calculate
from app.schemas.workload import WorkloadCreate


def workload(provider, model, **values):
    return WorkloadCreate(
        name="test",
        provider_id=provider,
        model_id=model,
        monthly_requests=1000,
        avg_input_tokens=1000,
        avg_output_tokens=500,
        **values,
    )


@pytest.mark.parametrize(
    "provider,model,expected_monthly",
    [
        ("openai", "gpt-6-luna", "0.35"),
        ("anthropic", "claude-haiku-5-5", "0.35"),
        ("google", "gemini-3.8-flash", "2.63"),
        ("mistral", "mistral-5-flash", "0.51"),
        ("deepseek", "deepseek-flash", "0.56"),
        ("fireworks", "accounts/fireworks/models/gpt-oss-120b", "0.45"),
    ],
)
def test_each_provider_prices_and_versions(provider, model, expected_monthly):
    w = workload(
        provider, model, peak_request_percentage=Decimal("25") if provider == "deepseek" else None
    )
    m, p = get_model(provider, model, date(2026, 12, 20))
    result = calculate(m, p, w)
    assert result["monthly_total_usd"] == Decimal(expected_monthly)
    assert result["annual_total_usd"] == Decimal(expected_monthly) * 12
    assert result["pricing_version"] == p["version"]


@pytest.mark.parametrize(
    "batch_percentage,expected_monthly,expected_annual",
    [("0", "0.35", "4.20"), ("50", "0.26", "3.12"), ("100", "0.18", "2.16")],
)
def test_openai_batch_splits_usage_without_double_counting(
    batch_percentage, expected_monthly, expected_annual
):
    w = workload("openai", "gpt-6-luna", batch_request_percentage=Decimal(batch_percentage))
    m, p = get_model(w.provider_id, w.model_id)
    result = calculate(m, p, w)
    assert result["monthly_total_usd"] == Decimal(expected_monthly)
    assert result["annual_total_usd"] == Decimal(expected_annual)
    if batch_percentage == "50":
        assert {line["component"]: line["monthly_cost_usd"] for line in result["breakdown"]} == {
            "Input": Decimal("0.0500"),
            "Batch input": Decimal("0.0250"),
            "Output": Decimal("0.1250"),
            "Batch output": Decimal("0.0625"),
        }


@pytest.mark.parametrize(
    "provider,model,expected_monthly,expected_annual,expected_components",
    [
        (
            "google",
            "gemini-3.8-flash",
            "1.97",
            "23.64",
            {
                "Input standard": "0.3750",
                "Input batch": "0.1875",
                "Output standard": "0.9375",
                "Output batch": "0.4688",
            },
        ),
        (
            "mistral",
            "mistral-5-flash",
            "0.38",
            "4.56",
            {
                "Input standard": "0.1050",
                "Input batch": "0.0525",
                "Output standard": "0.1500",
                "Output batch": "0.0750",
            },
        ),
    ],
)
def test_google_and_mistral_batch_pricing(
    provider, model, expected_monthly, expected_annual, expected_components
):
    w = workload(provider, model, batch_request_percentage=Decimal("50"))
    m, p = get_model(provider, model)
    result = calculate(m, p, w)
    components = {line["component"]: line["monthly_cost_usd"] for line in result["breakdown"]}
    assert components == {name: Decimal(value) for name, value in expected_components.items()}
    assert result["monthly_total_usd"] == Decimal(expected_monthly)
    assert result["annual_total_usd"] == Decimal(expected_annual)


@pytest.mark.parametrize(
    "provider,model,expected_monthly,expected_annual",
    [
        ("google", "gemini-3.8-flash", "1.31", "15.72"),
        ("mistral", "mistral-5-flash", "0.26", "3.12"),
    ],
)
def test_google_and_mistral_fully_batched_usage(provider, model, expected_monthly, expected_annual):
    w = workload(provider, model, batch_request_percentage=Decimal("100"))
    m, p = get_model(provider, model)
    result = calculate(m, p, w)
    assert result["monthly_total_usd"] == Decimal(expected_monthly)
    assert result["annual_total_usd"] == Decimal(expected_annual)
    assert all(
        line["monthly_cost_usd"] == 0
        for line in result["breakdown"]
        if "standard" in line["component"]
    )


def test_google_future_price_is_effective_dated():
    _, old = get_model("google", "gemini-3.8-flash", date(2026, 12, 31))
    _, new = get_model("google", "gemini-3.8-flash", date(2027, 1, 1))
    assert old["input"] == 0.75 and new["input"] == 1.5 and old["version"] != new["version"]


def test_deepseek_requires_peak_assumption():
    w = workload("deepseek", "deepseek-flash")
    m, p = get_model(w.provider_id, w.model_id)
    with pytest.raises(ValueError, match="peak_request_percentage"):
        calculate(m, p, w)


@pytest.mark.parametrize("batch_percentage", ["0.01", "50", "100"])
def test_deepseek_rejects_unsupported_batch_requests(batch_percentage):
    w = workload(
        "deepseek",
        "deepseek-flash",
        batch_request_percentage=Decimal(batch_percentage),
        peak_request_percentage=Decimal("25"),
    )
    m, p = get_model(w.provider_id, w.model_id)
    with pytest.raises(ValueError, match="DeepSeek batch pricing is unavailable"):
        calculate(m, p, w)


def test_cache_tokens_cannot_exceed_input():
    with pytest.raises(ValueError, match="cannot exceed"):
        workload("openai", "gpt-6-luna", cached_input_tokens_per_request=1001)


def test_anthropic_batch_discount_applies_to_cache_writes():
    w = workload(
        "anthropic",
        "claude-haiku-5-5",
        batch_request_percentage=Decimal(10),
        cache_write_tokens_per_request=50,
        cache_write_ttl="5m",
    )
    m, p = get_model(w.provider_id, w.model_id)
    result = calculate(m, p, w)
    components = {line["component"]: line["monthly_cost_usd"] for line in result["breakdown"]}
    assert components == {
        "Input standard": Decimal("0.0855"),
        "Input batch": Decimal("0.0048"),
        "Output standard": Decimal("0.2250"),
        "Output batch": Decimal("0.0125"),
        "Cache write standard": Decimal("0.0056"),
        "Cache write batch": Decimal("0.0003"),
    }
    assert result["monthly_total_usd"] == Decimal("0.33")
    assert result["annual_total_usd"] == Decimal("3.96")


def test_openai_and_anthropic_use_provider_specific_cache_ttls():
    ow = workload("openai", "gpt-6-luna", cache_write_tokens_per_request=100, cache_write_ttl="30m")
    _, op = get_model(ow.provider_id, ow.model_id)
    assert calculate(get_model(ow.provider_id, ow.model_id)[0], op, ow)["monthly_total_usd"] > 0
    aw = workload(
        "anthropic", "claude-haiku-5-5", cache_write_tokens_per_request=100, cache_write_ttl="5m"
    )
    am, ap = get_model(aw.provider_id, aw.model_id)
    assert calculate(am, ap, aw)["monthly_total_usd"] > 0


def test_zero_token_usage_has_zero_cost():
    w = WorkloadCreate(
        name="zero",
        provider_id="openai",
        model_id="gpt-6-luna",
        monthly_requests=1,
        avg_input_tokens=0,
        avg_output_tokens=0,
    )
    m, p = get_model(w.provider_id, w.model_id)
    result = calculate(m, p, w)
    assert result["monthly_total_usd"] == Decimal("0.00")
    assert result["breakdown"] == []


def test_high_context_pricing_tier_is_rejected_when_not_catalogued():
    w = WorkloadCreate(
        name="long",
        provider_id="anthropic",
        model_id="claude-haiku-5-5",
        monthly_requests=1,
        avg_input_tokens=100001,
        avg_output_tokens=1,
    )
    m, p = get_model(w.provider_id, w.model_id)
    with pytest.raises(ValueError, match="long-context tier"):
        calculate(m, p, w)


def test_unsupported_fireworks_batch_is_rejected():
    w = workload(
        "fireworks", "accounts/fireworks/models/gpt-oss-120b", batch_request_percentage=Decimal("1")
    )
    m, p = get_model(w.provider_id, w.model_id)
    with pytest.raises(ValueError, match="batch pricing is unavailable"):
        calculate(m, p, w)


def test_google_cache_write_uses_storage_assumption_without_write_ttl():
    w = workload(
        "google",
        "gemini-3.8-flash",
        cache_write_tokens_per_request=100,
        average_cache_storage_hours=Decimal("24"),
    )
    m, p = get_model(w.provider_id, w.model_id)
    result = calculate(m, p, w)
    assert any(line["component"] == "Cache storage" for line in result["breakdown"])
