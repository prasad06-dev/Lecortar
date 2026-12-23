from decimal import Decimal

from pydantic import BaseModel, Field, model_validator

from app.schemas.workload import WorkloadCreate


class CacheScenario(BaseModel):
    enabled: bool = False
    eligible_input_percentage: Decimal = Field(default=Decimal(100), ge=0, le=100)
    cache_hit_rate: Decimal = Field(default=Decimal(0), ge=0, le=100)
    cache_write_ttl: str | None = None
    average_cache_storage_hours: Decimal | None = Field(default=None, ge=0, le=744)


class BatchScenario(BaseModel):
    enabled: bool = False
    batch_request_percentage: Decimal = Field(default=Decimal(0), ge=0, le=100)


class MeterlineScenario(BaseModel):
    enabled: bool = False
    eligible_capacity_percentage: Decimal = Field(default=Decimal(100), ge=0, le=100)


class RouteAllocation(BaseModel):
    provider_id: str = Field(min_length=1, max_length=40)
    model_id: str = Field(min_length=1, max_length=100)
    traffic_percentage: Decimal = Field(gt=0, le=100)


class OptimizationRequest(BaseModel):
    workload: WorkloadCreate | None = None
    workload_lines: list[WorkloadCreate] = Field(default_factory=list, min_length=0, max_length=50)
    caching: CacheScenario = Field(default_factory=CacheScenario)
    batch: BatchScenario = Field(default_factory=BatchScenario)
    meterline: MeterlineScenario = Field(default_factory=MeterlineScenario)
    routes: list[RouteAllocation] = Field(default_factory=list, max_length=10)

    @model_validator(mode="after")
    def validate_route_allocations(self):
        if self.workload is None and not self.workload_lines:
            raise ValueError("Provide workload or workload_lines")
        if self.workload is not None and self.workload_lines:
            raise ValueError("Use workload_lines for multi-workload requests")
        if len(self.workload_lines) == 1:
            raise ValueError("Use workload for a single workload request")
        if self.workload is None:
            if self.routes:
                raise ValueError("Routing must be configured per workload line")
            return self
        total = sum((route.traffic_percentage for route in self.routes), Decimal(0))
        if total > 100:
            raise ValueError("Routed traffic allocations cannot exceed 100%")
        destinations = [(route.provider_id, route.model_id) for route in self.routes]
        if len(destinations) != len(set(destinations)):
            raise ValueError("Each destination model may appear only once")
        if (self.workload.provider_id, self.workload.model_id) in destinations:
            raise ValueError("The baseline model cannot also be a route destination")
        return self


class CostSummary(BaseModel):
    monthly_total_usd: Decimal
    annual_total_usd: Decimal
    pricing_versions: list[str]


class OptimizationVariant(BaseModel):
    available: bool
    monthly_total_usd: Decimal | None = None
    annual_total_usd: Decimal | None = None
    monthly_savings_usd: Decimal | None = None
    annual_savings_usd: Decimal | None = None
    savings_percentage: Decimal | None = None
    pricing_versions: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    exclusions: list[str] = Field(default_factory=list)
    eligible_capacity_percentage: Decimal | None = None
    eligible_capacity_cost_monthly_usd: Decimal | None = None
    capacity_discount_percentage: Decimal | None = None
    capacity_discount_monthly_usd: Decimal | None = None


class OptimizationResponse(BaseModel):
    baseline_provider_id: str
    baseline_model_id: str
    baseline: CostSummary
    prompt_caching: OptimizationVariant
    batch_processing: OptimizationVariant
    model_routing: OptimizationVariant
    combined: OptimizationVariant
    meterline: OptimizationVariant
    combined_with_meterline: OptimizationVariant
    capability_evidence: str
    workload_results: list["WorkloadOptimizationResult"]


class WorkloadOptimizationResult(BaseModel):
    name: str
    baseline: CostSummary
    combined: OptimizationVariant
