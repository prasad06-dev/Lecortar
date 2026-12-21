from fastapi import APIRouter, HTTPException

from app.schemas.optimization import OptimizationRequest, OptimizationResponse
from app.services.optimization import simulate

router = APIRouter(tags=["optimization simulation"])


@router.post("/optimizations/simulate", response_model=OptimizationResponse)
def simulate_optimization(payload: OptimizationRequest) -> OptimizationResponse:
    try:
        return simulate(payload)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
