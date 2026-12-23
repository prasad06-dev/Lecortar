from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel


class AnalyticsSnapshot(BaseModel):
    snapshot_id: str
    workload_key: str
    created_at: datetime
    source: Literal["estimate", "report"]
    workload_id: int | None = None
    workload_name: str
    provider_id: str
    model_id: str
    baseline_monthly_usd: Decimal
    optimized_monthly_usd: Decimal
    monthly_savings_usd: Decimal


class AnalyticsSlice(BaseModel):
    label: str
    baseline_monthly_usd: Decimal
    optimized_monthly_usd: Decimal
    monthly_savings_usd: Decimal
    share_percentage: Decimal


class AnalyticsTrendPoint(BaseModel):
    bucket_start: date
    baseline_monthly_usd: Decimal
    optimized_monthly_usd: Decimal
    monthly_savings_usd: Decimal


class AnalyticsDashboardResponse(BaseModel):
    period_start: date
    period_end: date
    aggregation: Literal["day", "week", "month"]
    snapshot_count: int
    baseline_monthly_usd: Decimal
    optimized_monthly_usd: Decimal
    monthly_savings_usd: Decimal
    annual_savings_usd: Decimal
    provider_distribution: list[AnalyticsSlice]
    model_distribution: list[AnalyticsSlice]
    workload_distribution: list[AnalyticsSlice]
    trend: list[AnalyticsTrendPoint]
    snapshots: list[AnalyticsSnapshot]
