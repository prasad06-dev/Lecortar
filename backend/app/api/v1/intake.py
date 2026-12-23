from typing import Annotated

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.deps import require_account
from app.core.config import get_settings
from app.db.session import get_session
from app.models import AccountUser
from app.schemas.intake import (
    IntakeParseRequest,
    IntakeParseResponse,
    RecommendationRequest,
    RecommendationResponse,
)
from app.services.abuse_controls import client_ip, consume_rate_limit
from app.services.intake import parse_description_with_llm
from app.services.recommendations import recommend

router = APIRouter(tags=["intake and recommendations"])


@router.post("/intake/parse", response_model=IntakeParseResponse)
def parse_intake(
    payload: IntakeParseRequest,
    request: Request,
    session: Annotated[Session, Depends(get_session)],
    account: Annotated[AccountUser, Depends(require_account)],
) -> IntakeParseResponse:
    del account
    settings = get_settings()
    consume_rate_limit(session, settings, "intake", client_ip(request, settings))
    return parse_description_with_llm(payload.description, session=session)


@router.post("/recommendations", response_model=RecommendationResponse)
def create_recommendations(
    payload: RecommendationRequest,
    account: Annotated[AccountUser, Depends(require_account)],
) -> RecommendationResponse:
    del account
    return recommend(payload.workload)
