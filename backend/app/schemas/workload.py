from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class WorkloadInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=120)
    provider_id: str = Field(min_length=1, max_length=40)
    model_id: str = Field(min_length=1, max_length=100)
    monthly_requests: int = Field(gt=0, le=1_000_000_000)
    avg_input_tokens: int = Field(ge=0, le=10_000_000)
    avg_output_tokens: int = Field(ge=0, le=10_000_000)
    cached_input_tokens_per_request: int = Field(default=0, ge=0, le=10_000_000)
    cache_write_tokens_per_request: int = Field(default=0, ge=0, le=10_000_000)
    cache_write_ttl: str | None = None
    batch_request_percentage: Decimal = Field(default=Decimal("0"), ge=0, le=100)
    peak_request_percentage: Decimal | None = Field(default=None, ge=0, le=100)
    average_cache_storage_hours: Decimal | None = Field(default=None, ge=0, le=744)

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("name must contain a non-whitespace character")
        return normalized

    @model_validator(mode="after")
    def validate_token_dimensions(self):
        if (
            self.cached_input_tokens_per_request + self.cache_write_tokens_per_request
            > self.avg_input_tokens
        ):
            raise ValueError("cached and cache-write tokens cannot exceed average input tokens")
        if (
            self.cache_write_tokens_per_request
            and self.provider_id in {"openai", "anthropic"}
            and not self.cache_write_ttl
        ):
            raise ValueError(
                "cache_write_ttl is required for this provider when cache writes are nonzero"
            )
        return self


class WorkloadCreate(WorkloadInput):
    pass


class WorkloadRead(WorkloadInput):
    id: int
    created_at: datetime
    updated_at: datetime


class PriceLine(BaseModel):
    component: str
    monthly_cost_usd: Decimal
    unit: str
    rate_per_million_usd: Decimal


class EstimateRead(BaseModel):
    id: int
    workload_id: int | None
    created_at: datetime
    pricing_version: str
    pricing_effective_date: date
    currency: str
    monthly_total_usd: Decimal
    annual_total_usd: Decimal
    breakdown: list[PriceLine]
    assumptions: list[str]
    workload_snapshot: dict[str, Any]
    pricing_snapshot: PricingSnapshot


class CatalogPrice(BaseModel):
    version: str
    effective_from: date
    effective_to: date | None
    currency: str
    source: str
    unit: str
    input: Decimal | None = None
    output: Decimal | None = None
    cached_input: Decimal | None = None
    cache_write_5m: Decimal | None = None
    cache_write_1h: Decimal | None = None
    cache_write_30m: Decimal | None = None
    cache_write_12h: Decimal | None = None
    batch_input: Decimal | None = None
    batch_output: Decimal | None = None
    batch_cached_input: Decimal | None = None
    batch_cache_write_5m: Decimal | None = None
    batch_cache_write_1h: Decimal | None = None
    batch_cache_write_30m: Decimal | None = None
    batch_cache_write_12h: Decimal | None = None
    batch_multiplier: Decimal | None = None
    cache_storage_per_million_token_hour: Decimal | None = None
    peak_input: Decimal | None = None
    peak_cached_input: Decimal | None = None
    peak_output: Decimal | None = None
    offpeak_input: Decimal | None = None
    offpeak_cached_input: Decimal | None = None
    offpeak_output: Decimal | None = None


class CatalogModel(BaseModel):
    provider_id: str
    provider_name: str
    model_id: str
    display_name: str
    context_limit: int
    pricing: list[CatalogPrice]


class CatalogRead(BaseModel):
    catalog_version: str
    models: list[CatalogModel]


class PricingSnapshot(BaseModel):
    model_config = ConfigDict(extra="allow")
    version: str
    effective_from: date
    effective_to: date | None
    currency: str
    source: str
    unit: str
    provider_id: str
    model_id: str
    display_name: str
    catalog_version: str
