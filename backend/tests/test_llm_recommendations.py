import json
from types import SimpleNamespace

import httpx
import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.llm.client import OpenRouterClient, OpenRouterError
from app.llm.config import OpenRouterConfig
from app.llm.schemas import IntakeExtractionResponse, RankingResponse
from app.llm.service import enrich_recommendations
from app.schemas.intake import IntakeDraft
from app.services.recommendations import recommend, recommend_deterministic


def config(**overrides):
    values = {
        "enabled": True,
        "provider": "openrouter",
        "api_key": "test-secret",
        "model": "qwen/qwen3.8-27b",
        "base_url": "https://openrouter.ai/api/v1",
        "timeout_seconds": 60,
    }
    values.update(overrides)
    return OpenRouterConfig(**values)


def draft():
    return IntakeDraft(
        workload_type="conversational",
        monthly_requests=1000,
        avg_input_tokens=1000,
        avg_output_tokens=500,
    )


class FakeRankingClient:
    def __init__(self, ids=None, error=None):
        self.ids = ids
        self.error = error
        self.messages = None

    def rank(self, messages):
        self.messages = messages
        if self.error:
            raise self.error
        return RankingResponse(ranked_model_ids=self.ids)


def test_successful_llm_order_preserves_authoritative_engine_costs_and_verified_features():
    workload = draft()
    baseline = recommend_deterministic(workload)
    ids = [item.model_id for item in reversed(baseline.recommendations)]
    client = FakeRankingClient(ids)
    result = enrich_recommendations(
        workload.model_dump(mode="json"), baseline, config(), client=client
    )
    assert result.reasoning_mode == "openrouter"
    assert [item.model_id for item in result.recommendations] == ids
    assert result.recommendations[0].ranking == 1
    assert result.recommendations[0].monthly_total_usd == next(
        item.monthly_total_usd for item in baseline.recommendations if item.model_id == ids[0]
    )
    assert result.recommendations[0].capability_matches == []
    assert result.recommendations[0].compatible_pricing_features
    user_payload = json.loads(client.messages[1]["content"].split("facts:\n", 1)[1])
    assert "name" not in user_payload["workload"]
    assert "API key" not in client.messages[1]["content"]


@pytest.mark.parametrize(
    "ids",
    [[], ["not-in-catalog"], ["openai/gpt-6-luna", "openai/gpt-6-luna"]],
)
def test_invalid_or_incomplete_model_ids_use_deterministic_fallback(ids):
    workload = draft()
    baseline = recommend_deterministic(workload)
    result = enrich_recommendations(
        workload.model_dump(mode="json"), baseline, config(), client=FakeRankingClient(ids)
    )
    assert result.reasoning_mode == "deterministic_fallback"
    assert [item.model_id for item in result.recommendations] == [
        item.model_id for item in baseline.recommendations
    ]


def test_model_response_schema_rejects_extra_fields_and_duplicate_ids():
    with pytest.raises(ValidationError):
        RankingResponse.model_validate({"ranked_model_ids": ["a"], "monthly_cost_usd": "0.01"})
    with pytest.raises(ValidationError):
        RankingResponse(ranked_model_ids=["a", "a"])


def test_disabled_or_unconfigured_provider_uses_deterministic_recommendations():
    baseline = recommend_deterministic(draft())
    disabled = enrich_recommendations({}, baseline, config(enabled=False))
    no_key = enrich_recommendations({}, baseline, config(api_key=None))
    assert disabled.reasoning_mode == no_key.reasoning_mode == "deterministic_fallback"
    assert "disabled" in disabled.reasoning_notice
    assert "not configured" in no_key.reasoning_notice
    no_model = enrich_recommendations({}, baseline, config(model=""))
    assert no_model.reasoning_mode == "deterministic_fallback"
    assert "unavailable or invalid" in no_model.reasoning_notice


def test_recommendation_decision_never_calls_llm(monkeypatch):
    def reject(*_args, **_kwargs):
        raise AssertionError("Recommendation decision must remain deterministic")

    monkeypatch.setattr("app.llm.client.OpenRouterClient.rank", reject)
    result = recommend(draft())
    assert result.reasoning_mode == "deterministic_fallback"
    assert [item.monthly_total_usd for item in result.recommendations] == sorted(
        item.monthly_total_usd for item in result.recommendations
    )


def test_openrouter_client_sends_strict_schema_and_validates_structured_response(monkeypatch):
    def post(url, **kwargs):
        assert url.endswith("/chat/completions")
        assert kwargs["headers"]["Authorization"] == "Bearer test-secret"
        assert kwargs["json"]["response_format"]["type"] == "json_schema"
        assert kwargs["json"]["provider"]["require_parameters"] is True
        assert kwargs["timeout"] == 60
        return SimpleNamespace(
            status_code=200,
            json=lambda: {"choices": [{"message": {"content": '{"ranked_model_ids":["a"]}'}}]},
        )

    monkeypatch.setattr("app.llm.client.httpx.post", post)
    response = OpenRouterClient(config()).rank([])
    assert response.ranked_model_ids == ["a"]


def test_openrouter_client_accepts_valid_supported_object_form(monkeypatch):
    monkeypatch.setattr(
        "app.llm.client.httpx.post",
        lambda *_args, **_kwargs: SimpleNamespace(
            status_code=200,
            json=lambda: {
                "choices": [{"message": {"content": None, "parsed": {"ranked_model_ids": ["a"]}}}]
            },
        ),
    )
    assert OpenRouterClient(config()).rank([]).ranked_model_ids == ["a"]


@pytest.mark.parametrize("content", [None, [], {"ranked_model_ids": ["a"]}])
def test_openrouter_client_rejects_unsupported_content_shapes(monkeypatch, content):
    monkeypatch.setattr(
        "app.llm.client.httpx.post",
        lambda *_args, **_kwargs: SimpleNamespace(
            status_code=200,
            json=lambda: {"choices": [{"message": {"content": content}}]},
        ),
    )
    with pytest.raises(OpenRouterError, match="invalid structured ranking"):
        OpenRouterClient(config()).rank([])


def test_llm_intake_requires_exact_evidence_and_reports_openrouter(monkeypatch):
    from app.services import intake

    monkeypatch.setattr(
        intake,
        "get_settings",
        lambda: Settings(
            _env_file=None,
            llm_input_usd_per_million_tokens=1,
            llm_output_usd_per_million_tokens=1,
        ),
    )
    monkeypatch.setattr(intake, "openrouter_config", lambda _: config())
    monkeypatch.setattr(intake, "reserve_llm_budget", lambda *_args: "test-reservation")
    monkeypatch.setattr(intake, "reconcile_llm_budget", lambda *_args: None)

    class FakeClient:
        def complete(self, *_args):
            return IntakeExtractionResponse(
                application_purpose="support assistant",
                monthly_requests=1200,
                avg_input_tokens=2000,
                avg_output_tokens=300,
                evidence={
                    "application_purpose": "support assistant",
                    "monthly_requests": "1200 requests/month",
                    "avg_input_tokens": "2000 input tokens",
                    "avg_output_tokens": "300 output tokens",
                },
            )

    result = intake.parse_description_with_llm(
        "A support assistant gets 1200 requests/month, 2000 input tokens and 300 output tokens.",
        client=FakeClient(),
    )
    assert result.extraction_method == "openrouter"
    assert result.workload.monthly_requests == 1200
    assert result.missing_fields == []


def test_llm_intake_invalid_evidence_uses_deterministic_fallback(monkeypatch):
    from app.services import intake

    monkeypatch.setattr(
        intake,
        "get_settings",
        lambda: Settings(
            _env_file=None,
            llm_input_usd_per_million_tokens=1,
            llm_output_usd_per_million_tokens=1,
        ),
    )
    monkeypatch.setattr(intake, "openrouter_config", lambda _: config())
    monkeypatch.setattr(intake, "reserve_llm_budget", lambda *_args: "test-reservation")
    monkeypatch.setattr(intake, "reconcile_llm_budget", lambda *_args: None)

    class FakeClient:
        def complete(self, *_args):
            return IntakeExtractionResponse(
                monthly_requests=1200,
                avg_input_tokens=2000,
                avg_output_tokens=300,
                evidence={
                    "monthly_requests": "invented 1200",
                    "avg_input_tokens": "2000",
                    "avg_output_tokens": "300",
                },
            )

    result = intake.parse_description_with_llm("a workload description", client=FakeClient())
    assert result.extraction_method == "deterministic"


@pytest.mark.parametrize(
    "failure,expected",
    [
        (httpx.ReadTimeout("timeout"), "timed out"),
        (httpx.ConnectError("network"), "request failed"),
    ],
)
def test_openrouter_transport_failures_are_sanitized(monkeypatch, failure, expected):
    def post(*_args, **_kwargs):
        raise failure

    monkeypatch.setattr("app.llm.client.httpx.post", post)
    with pytest.raises(OpenRouterError, match=expected):
        OpenRouterClient(config()).rank([])


@pytest.mark.parametrize("status", [429, 500, 404])
def test_openrouter_http_errors_include_status_without_provider_body(monkeypatch, status):
    monkeypatch.setattr(
        "app.llm.client.httpx.post",
        lambda *_args, **_kwargs: SimpleNamespace(status_code=status),
    )
    with pytest.raises(OpenRouterError, match=f"HTTP {status}"):
        OpenRouterClient(config()).rank([])


@pytest.mark.parametrize(
    "content",
    ["not json", '{"ranked_model_ids": []}', '{"ranked_model_ids": ["a"], "extra": 1}'],
)
def test_openrouter_malformed_or_schema_invalid_response_is_rejected(monkeypatch, content):
    monkeypatch.setattr(
        "app.llm.client.httpx.post",
        lambda *_args, **_kwargs: SimpleNamespace(
            status_code=200,
            json=lambda: {"choices": [{"message": {"content": content}}]},
        ),
    )
    with pytest.raises(OpenRouterError, match="invalid structured ranking"):
        OpenRouterClient(config()).rank([])


@pytest.mark.parametrize("error", [OpenRouterError("HTTP 429"), OpenRouterError("network failed")])
def test_rate_limit_and_provider_failure_return_deterministic_fallback(error):
    workload = draft()
    baseline = recommend_deterministic(workload)
    result = enrich_recommendations(
        workload.model_dump(mode="json"), baseline, config(), client=FakeRankingClient(error=error)
    )
    assert result.reasoning_mode == "deterministic_fallback"
    assert [item.model_id for item in result.recommendations] == [
        item.model_id for item in baseline.recommendations
    ]


@pytest.mark.skipif(
    __import__("os").environ.get("LECORTAR_OPENROUTER_SMOKE") != "1",
    reason="Set LECORTAR_OPENROUTER_SMOKE=1 to run the optional live OpenRouter check",
)
def test_openrouter_live_smoke():
    from app.core.config import get_settings

    settings = get_settings()
    result = recommend_deterministic(draft())
    client = OpenRouterClient(
        OpenRouterConfig(
            enabled=True,
            provider="openrouter",
            api_key=(
                settings.openrouter_api_key.get_secret_value()
                if settings.openrouter_api_key
                else None
            ),
            model=settings.openrouter_model,
            base_url=settings.openrouter_base_url,
            timeout_seconds=settings.llm_timeout_seconds,
        )
    )
    ids = [item.model_id for item in result.recommendations]
    response = client.rank(build_smoke_messages(ids))
    assert set(response.ranked_model_ids) == set(ids)


def build_smoke_messages(model_ids):
    return [
        {"role": "system", "content": "Return the supplied IDs in an array."},
        {"role": "user", "content": json.dumps({"ids": model_ids})},
    ]
