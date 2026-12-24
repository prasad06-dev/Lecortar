from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class IntakeDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, max_length=120)
    provider_id: str | None = None
    model_id: str | None = None
    application_purpose: str | None = None
    workload_type: str | None = None
    task_type: Literal[
        "chat", "classification_extraction", "summarisation", "code_generation", "rag_qa", "agentic"
    ] = "chat"
    quality_requirement: Literal["frontier", "good_enough", "cheapest"] = "good_enough"
    repeated_prefix_percentage: Decimal = Field(default=Decimal(0), ge=0, le=100)
    monthly_requests: int | None = Field(default=None, gt=0, le=1_000_000_000)
    avg_input_tokens: int | None = Field(default=None, ge=0, le=10_000_000)
    avg_output_tokens: int | None = Field(default=None, ge=0, le=10_000_000)
    cached_input_tokens_per_request: int | None = Field(default=None, ge=0, le=10_000_000)
    cache_write_tokens_per_request: int | None = Field(default=None, ge=0, le=10_000_000)
    cache_write_ttl: str | None = None
    batch_request_percentage: Decimal | None = Field(default=None, ge=0, le=100)
    peak_request_percentage: Decimal | None = Field(default=None, ge=0, le=100)
    average_cache_storage_hours: Decimal | None = Field(default=None, ge=0, le=744)


class IntakeParseRequest(BaseModel):
    description: str = Field(min_length=1, max_length=10_000)


class IntakeParseResponse(BaseModel):
    workload: IntakeDraft
    missing_fields: list[str]
    clarification_questions: list[str]
    validation_issues: list[str]
    inferred_fields: list[str] = Field(default_factory=list)
    extraction_method: Literal["openrouter", "deterministic"]
    notice: str


class RecommendationRequest(BaseModel):
    workload: IntakeDraft


class ModelRecommendation(BaseModel):
    provider_id: str
    model_id: str
    display_name: str
    pricing_version: str
    monthly_total_usd: Decimal
    annual_total_usd: Decimal
    explanation: str
    reasoning: str = ""
    compatible_pricing_features: list[str]
    capability_matches: list[str] = Field(default_factory=list)
    trade_offs: list[str] = Field(default_factory=list)
    ranking: int = 0
    limitations: list[str]


class RecommendationResponse(BaseModel):
    missing_fields: list[str]
    clarification_questions: list[str]
    recommendations: list[ModelRecommendation]
    excluded_models: list[str]
    capability_evidence: str
    reasoning_mode: Literal["openrouter", "deterministic_fallback"] = "deterministic_fallback"
    reasoning_notice: str = ""
    eligibility_status: Literal["eligible", "no_eligible_downgrade"] = "eligible"
    eligibility_notice: str = ""
