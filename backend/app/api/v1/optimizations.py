from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import get_session
from app.schemas.optimization import OptimizationRequest, OptimizationResponse
from app.services.abuse_controls import client_ip, consume_rate_limit
from app.services.optimization import simulate

router = APIRouter(tags=["optimization simulation"])


@router.post("/optimizations/simulate", response_model=OptimizationResponse)
def simulate_optimization(
    payload: OptimizationRequest,
    request: Request,
    session: Annotated[Session, Depends(get_session)],
) -> OptimizationResponse:
    settings = get_settings()
    consume_rate_limit(session, settings, "lead", client_ip(request, settings))
    try:
        return simulate(payload)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
