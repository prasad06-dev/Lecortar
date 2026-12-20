from datetime import datetime
from typing import Any

from sqlalchemy import JSON, CheckConstraint, DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Workload(Base):
    __tablename__ = "workloads"
    __table_args__ = (
        CheckConstraint("length(trim(name)) > 0", name="ck_workloads_name_not_blank"),
    )
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    provider_id: Mapped[str] = mapped_column(String(40), nullable=False)
    model_id: Mapped[str] = mapped_column(String(100), nullable=False)
    workload_data: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class CostCalculation(Base):
    __tablename__ = "cost_calculations"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    workload_id: Mapped[int | None] = mapped_column(
        ForeignKey("workloads.id", ondelete="SET NULL"), nullable=True
    )
    catalog_version: Mapped[str] = mapped_column(String(80), nullable=False)
    pricing_version: Mapped[str] = mapped_column(String(100), nullable=False)
    workload_snapshot: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    pricing_snapshot: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    result_snapshot: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
