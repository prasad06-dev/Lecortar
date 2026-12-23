from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import require_account
from app.db.session import get_session
from app.models import AccountUser
from app.schemas.analytics import AnalyticsDashboardResponse
from app.services.analytics import dashboard_analytics

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/dashboard", response_model=AnalyticsDashboardResponse)
def get_dashboard_analytics(
    session: Annotated[Session, Depends(get_session)],
    account: Annotated[AccountUser, Depends(require_account)],
    days: int = Query(default=365, ge=1, le=3650),
    aggregation: Literal["day", "week", "month"] = "month",
    workload_id: int | None = Query(default=None, gt=0),
    workload_name: str | None = Query(default=None, min_length=1, max_length=120),
    provider_id: str | None = Query(default=None, min_length=1, max_length=40),
):
    return dashboard_analytics(
        session,
        account,
        days=days,
        aggregation=aggregation,
        workload_id=workload_id,
        workload_name=workload_name,
        provider_id=provider_id,
    )
