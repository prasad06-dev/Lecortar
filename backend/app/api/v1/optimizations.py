from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import require_account
from app.models import AccountUser
from app.schemas.optimization import OptimizationRequest, OptimizationResponse
from app.services.optimization import simulate

router = APIRouter(tags=["optimization simulation"])


@router.post("/optimizations/simulate", response_model=OptimizationResponse)
def simulate_optimization(
    payload: OptimizationRequest,
    account: Annotated[AccountUser, Depends(require_account)],
) -> OptimizationResponse:
    del account
    try:
        return simulate(payload)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
