from collections import Counter
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from app.pricing.catalog import CATALOG, CATALOG_VERSION, models
from app.schemas.intake import IntakeDraft
from app.schemas.workload import CatalogRead
from app.services.recommendations import recommend_deterministic


def test_catalog_has_verified_prices_and_supported_model_metadata():
    catalog = CatalogRead.model_validate(CATALOG)
    assert catalog.catalog_version == CATALOG_VERSION
    assert len(catalog.models) >= 18
    counts = Counter(model.provider_id for model in catalog.models)
    assert {"openai", "anthropic", "google", "mistral", "deepseek", "fireworks"} <= set(counts)
    for model in catalog.models:
        assert model.model_id
        assert model.quality_tier in {"flagship", "mid_tier", "smallest", "unclassified"}
        if model.quality_tier == "unclassified":
            assert model.quality_source is None and model.quality_verified_on is None
        else:
            assert model.quality_source and model.quality_verified_on == date(2026, 12, 23)
        assert model.capability_source and model.capability_verified_on == date(2026, 12, 23)
        assert model.pricing
        for price in model.pricing:
            assert price.source.startswith("https://")
            assert price.verified_on == date(2026, 12, 23)
            assert price.input is not None or price.peak_input is not None
            assert price.output is not None or price.peak_output is not None

    # DeepSeek's official list currently documents two API IDs; legacy flash names
    # are routed aliases and are not counted as additional models.
    assert counts["deepseek"] == 2
    alias = next(model for model in catalog.models if model.model_id == "deepseek-v4-pro")
    assert "not a separate serving family" in alias.availability_note


def test_catalog_contains_three_quality_tiers_where_official_evidence_exists():
    grouped = {}
    for model in models():
        grouped.setdefault(model["provider_id"], set()).add(model["quality_tier"])
    for provider in ("openai", "anthropic", "google", "mistral", "fireworks"):
        assert {"flagship", "mid_tier", "smallest"} <= grouped[provider]


def test_recommendations_are_deterministic_top_three_and_quality_filtered():
    workload = IntakeDraft(
        monthly_requests=1000,
        avg_input_tokens=2000,
        avg_output_tokens=500,
        task_type="chat",
        quality_requirement="good_enough",
    )
    result = recommend_deterministic(workload)
    assert len(result.recommendations) == 3
    assert [item.ranking for item in result.recommendations] == [1, 2, 3]
    assert [item.monthly_total_usd for item in result.recommendations] == sorted(
        item.monthly_total_usd for item in result.recommendations
    )
    assert all(item.capability_matches == ["task_type:chat"] for item in result.recommendations)

    frontier = recommend_deterministic(
        workload.model_copy(
            update={"quality_requirement": "frontier", "task_type": "code_generation"}
        )
    )
    assert frontier.recommendations
    assert len(frontier.recommendations) <= 3
    flagship_ids = {item["model_id"] for item in models() if item["quality_tier"] == "flagship"}
    assert {item.model_id for item in frontier.recommendations} <= flagship_ids


def test_mistral_summarisation_cheapest_keeps_candidate_without_unsupported_levers():
    workload = IntakeDraft(
        provider_id="mistral",
        model_id="mistral-5-flash",
        monthly_requests=100_000,
        avg_input_tokens=1000,
        avg_output_tokens=100,
        cached_input_tokens_per_request=250,
        batch_request_percentage=20,
        repeated_prefix_percentage=40,
        task_type="summarisation",
        quality_requirement="cheapest",
    )

    result = recommend_deterministic(workload)
    small = next(item for item in result.recommendations if item.model_id == "mistral-small-2603")
    price = next(
        item["pricing"][0] for item in models() if item["model_id"] == "mistral-small-2603"
    )
    expected = (
        Decimal(workload.monthly_requests)
        * (
            Decimal(workload.avg_input_tokens) * Decimal(str(price["input"]))
            + Decimal(workload.avg_output_tokens) * Decimal(str(price["output"]))
        )
        / Decimal(1_000_000)
    ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    assert small.monthly_total_usd == expected
    assert any("Cached-input pricing is not verified" in note for note in small.limitations)
    assert any("Batch pricing is not verified" in note for note in small.limitations)
    assert "batch pricing" not in small.compatible_pricing_features


def test_unsupported_fireworks_cache_and_batch_are_not_priced_as_savings(monkeypatch):
    workload = IntakeDraft(
        provider_id="fireworks",
        model_id="accounts/fireworks/models/gpt-oss-20b",
        monthly_requests=100_000,
        avg_input_tokens=1000,
        avg_output_tokens=100,
        cached_input_tokens_per_request=300,
        batch_request_percentage=50,
        repeated_prefix_percentage=30,
        task_type="code_generation",
        quality_requirement="cheapest",
    )
    selected = next(
        item for item in models() if item["model_id"] == "accounts/fireworks/models/gpt-oss-20b"
    )
    monkeypatch.setattr("app.services.recommendations.models", lambda: [selected])
    result = recommend_deterministic(workload)
    candidate = next(
        item
        for item in result.recommendations
        if item.model_id == "accounts/fireworks/models/gpt-oss-20b"
    )
    model = next(item for item in models() if item["model_id"] == candidate.model_id)
    price = model["pricing"][0]
    expected = (
        Decimal(workload.monthly_requests)
        * (
            Decimal(workload.avg_input_tokens) * Decimal(str(price["input"]))
            + Decimal(workload.avg_output_tokens) * Decimal(str(price["output"]))
        )
        / Decimal(1_000_000)
    ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    assert candidate.monthly_total_usd == expected
    assert any("Cached-input pricing is not verified" in note for note in candidate.limitations)
    assert any("Batch pricing is not verified" in note for note in candidate.limitations)
    assert "batch pricing" not in candidate.compatible_pricing_features


def test_no_eligible_downgrade_is_explicit_without_changing_quality_or_task_rules():
    result = recommend_deterministic(
        IntakeDraft(
            provider_id="mistral",
            model_id="mistral-5-flash",
            monthly_requests=1000,
            avg_input_tokens=1000,
            avg_output_tokens=200,
            task_type="summarisation",
            quality_requirement="frontier",
        )
    )
    assert result.recommendations == []
    assert result.eligibility_status == "no_eligible_downgrade"
    assert "current workload" in result.eligibility_notice
