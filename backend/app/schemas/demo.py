from decimal import Decimal

from pydantic import BaseModel

from app.schemas.intake import ModelRecommendation
from app.schemas.workload import WorkloadInput


class PublicDemoResponse(BaseModel):
    illustrative: bool
    notice: str
    catalog_version: str
    workload: WorkloadInput
    baseline_monthly_usd: Decimal
    baseline_annual_usd: Decimal
    recommendations: list[ModelRecommendation]
