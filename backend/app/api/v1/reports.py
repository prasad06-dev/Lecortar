from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Path, Request, Response
from sqlalchemy.orm import Session

from app.api.deps import require_account
from app.core.config import get_settings
from app.db.session import get_session
from app.models import AccountUser
from app.schemas.reports import (
    EmailReportRequest,
    EmailReportResponse,
    PublicReport,
    PublicReportCreate,
    ReportCreate,
    ReportCreated,
)
from app.services.abuse_controls import client_ip, consume_rate_limit
from app.services.reports import (
    create_public_report,
    create_report,
    email_report,
    get_public_report,
)

router = APIRouter(tags=["reports"])


@router.post("/public/reports", response_model=ReportCreated, status_code=201)
def create_public_report_endpoint(
    payload: PublicReportCreate,
    request: Request,
    session: Annotated[Session, Depends(get_session)],
) -> ReportCreated:
    settings = get_settings()
    consume_rate_limit(session, settings, "lead", client_ip(request, settings))
    return create_public_report(payload, session)


@router.post("/reports", response_model=ReportCreated, status_code=201)
def create_report_endpoint(
    payload: ReportCreate,
    request: Request,
    session: Annotated[Session, Depends(get_session)],
    account: Annotated[AccountUser, Depends(require_account)],
) -> ReportCreated:
    settings = get_settings()
    consume_rate_limit(session, settings, "lead", client_ip(request, settings))
    return create_report(payload, session, account.id, account.organization_id)


@router.get("/public/reports/{token}", response_model=PublicReport)
def public_report_endpoint(
    token: Annotated[str, Path(min_length=40, max_length=128)],
    session: Annotated[Session, Depends(get_session)],
    response: Response,
) -> dict:
    response.headers["Cache-Control"] = "private, no-store"
    return get_public_report(token, session)


@router.post("/reports/{report_id}/email", response_model=EmailReportResponse)
def email_report_endpoint(
    report_id: int,
    payload: EmailReportRequest,
    request: Request,
    session: Annotated[Session, Depends(get_session)],
    management_token: Annotated[str | None, Header(alias="X-Report-Management-Token")] = None,
) -> EmailReportResponse:
    settings = get_settings()
    consume_rate_limit(session, settings, "lead", client_ip(request, settings))
    if not management_token:
        raise HTTPException(404, "Report not found")
    email_report(report_id, management_token, payload, session, settings)
    return EmailReportResponse(status="sent")
