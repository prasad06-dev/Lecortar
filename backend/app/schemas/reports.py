import re
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.intake import IntakeDraft, RecommendationResponse
from app.schemas.optimization import OptimizationRequest, OptimizationResponse
from app.schemas.workload import WorkloadCreate


class LeadCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=120)
    email: str = Field(min_length=3, max_length=254)
    company: str | None = Field(default=None, max_length=160)
    role: str | None = Field(default=None, max_length=120)
    spend_band: (
        Literal["under_50", "50_500", "500_1000", "1000_5000", "over_5000", "prefer_not_to_say"]
        | None
    ) = None
    price_drop_signup: bool = False

    @field_validator("name")
    @classmethod
    def nonblank_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("name must not be blank")
        return value

    @field_validator("email")
    @classmethod
    def valid_email(cls, value: str) -> str:
        value = value.strip().lower()
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
            raise ValueError("email address is invalid")
        return value

    @field_validator("company")
    @classmethod
    def normalize_company(cls, value: str | None) -> str | None:
        return value.strip() or None if value is not None else None

    @field_validator("role")
    @classmethod
    def normalize_role(cls, value: str | None) -> str | None:
        return value.strip() or None if value is not None else None


class ReportCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    workload: WorkloadCreate | None = None
    recommendation_input: IntakeDraft | None = None
    recommendations: RecommendationResponse | None = None
    optimization: OptimizationRequest | None = None
    workload_group_id: int | None = Field(default=None, gt=0)
    lead: LeadCreate | None = None

    @model_validator(mode="after")
    def require_single_or_group(self):
        if self.workload_group_id is not None:
            if any(
                x is not None
                for x in (
                    self.workload,
                    self.recommendation_input,
                    self.recommendations,
                    self.optimization,
                )
            ):
                raise ValueError("Grouped report requests accept only workload_group_id and lead")
        elif any(
            x is None
            for x in (
                self.workload,
                self.recommendation_input,
                self.recommendations,
                self.optimization,
            )
        ):
            raise ValueError("Single-workload report fields are required")
        return self


class PublicReportCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    workloads: list[WorkloadCreate] = Field(min_length=1, max_length=50)
    optimization: OptimizationRequest
    lead: LeadCreate | None = None

    @model_validator(mode="after")
    def match_optimization_inputs(self):
        if len(self.workloads) == 1:
            if self.optimization.workload != self.workloads[0]:
                raise ValueError("Optimization workload must match the submitted workload")
        elif self.optimization.workload_lines != self.workloads:
            raise ValueError("Optimization lines must match the submitted workloads in order")
        return self


class ReportWorkloadLine(BaseModel):
    id: int | None = None
    position: int
    workload: WorkloadCreate
    recommendations: RecommendationResponse
    optimization: OptimizationResponse


class ReportDocument(BaseModel):
    workload: WorkloadCreate | None = None
    recommendations: RecommendationResponse | None = None
    optimization: OptimizationResponse | None = None
    workload_group_id: int | None = None
    workload_lines: list[ReportWorkloadLine] = Field(default_factory=list)


class ReportCreated(BaseModel):
    report_id: int
    public_url: str
    management_token: str
    expires_at: datetime
    report: ReportDocument


class PublicReport(BaseModel):
    created_at: datetime
    expires_at: datetime
    report: ReportDocument


class EmailReportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    public_url: str = Field(min_length=20, max_length=2048)
    recipient: str | None = Field(default=None, max_length=254)

    @field_validator("recipient")
    @classmethod
    def valid_recipient(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip().lower()
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
            raise ValueError("email address is invalid")
        return value


class EmailReportResponse(BaseModel):
    status: str
