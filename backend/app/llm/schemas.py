from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class RankingResponse(BaseModel):
    """Strict response envelope from the model; all factual copy is server-generated."""

    model_config = ConfigDict(extra="forbid", strict=True)

    ranked_model_ids: list[str] = Field(min_length=1, max_length=50)

    @field_validator("ranked_model_ids")
    @classmethod
    def unique_model_ids(cls, value: list[str]) -> list[str]:
        if len(value) != len(set(value)):
            raise ValueError("model ranking contains duplicate IDs")
        return value


class IntakeExtractionResponse(BaseModel):
    """Values explicitly stated in a description with source text for validation."""

    model_config = ConfigDict(extra="forbid", strict=True)

    application_purpose: str | None = None
    workload_type: str | None = None
    monthly_requests: int | None = Field(default=None, gt=0, le=1_000_000_000)
    avg_input_tokens: int | None = Field(default=None, ge=0, le=10_000_000)
    avg_output_tokens: int | None = Field(default=None, ge=0, le=10_000_000)
    cached_input_tokens_per_request: int | None = Field(default=None, ge=0, le=10_000_000)
    cache_write_tokens_per_request: int | None = Field(default=None, ge=0, le=10_000_000)
    cache_write_ttl: str | None = None
    batch_request_percentage: Decimal | None = Field(default=None, ge=0, le=100)
    peak_request_percentage: Decimal | None = Field(default=None, ge=0, le=100)
    average_cache_storage_hours: Decimal | None = Field(default=None, ge=0, le=744)
    evidence: dict[str, str] = Field(default_factory=dict)

    @field_validator("workload_type")
    @classmethod
    def supported_workload_type(cls, value: str | None) -> str | None:
        allowed = {"conversational", "embeddings", "summarization", "classification", "translation"}
        if value is not None and value not in allowed:
            raise ValueError("unsupported workload type")
        return value
