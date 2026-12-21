from fastapi import APIRouter

from app.schemas.intake import (
    IntakeParseRequest,
    IntakeParseResponse,
    RecommendationRequest,
    RecommendationResponse,
)
from app.services.intake import parse_description_with_llm
from app.services.recommendations import recommend

router = APIRouter(tags=["intake and recommendations"])


@router.post("/intake/parse", response_model=IntakeParseResponse)
def parse_intake(payload: IntakeParseRequest) -> IntakeParseResponse:
    return parse_description_with_llm(payload.description)


@router.post("/recommendations", response_model=RecommendationResponse)
def create_recommendations(payload: RecommendationRequest) -> RecommendationResponse:
    return recommend(payload.workload)
