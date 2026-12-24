import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from hmac import compare_digest
from urllib.parse import urlparse

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.models import Lead, Report, WorkloadGroup
from app.schemas.intake import IntakeDraft, RecommendationResponse
from app.schemas.optimization import OptimizationRequest
from app.schemas.reports import (
    EmailReportRequest,
    PublicReportCreate,
    ReportCreate,
    ReportCreated,
    ReportDocument,
)
from app.schemas.workload import WorkloadCreate
from app.services.email import EmailDeliveryError, send_report_email
from app.services.optimization import simulate
from app.services.recommendations import recommend_deterministic

REPORT_LIFETIME = timedelta(days=30)


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_report(
    payload: ReportCreate,
    session: Session,
    owner_user_id: int,
    owner_organization_id: int | None,
) -> ReportCreated:
    if payload.workload_group_id is not None:
        return _create_group_report(payload, session, owner_user_id, owner_organization_id)
    for field in (
        "monthly_requests",
        "avg_input_tokens",
        "avg_output_tokens",
        "cached_input_tokens_per_request",
        "cache_write_tokens_per_request",
        "batch_request_percentage",
        "peak_request_percentage",
        "average_cache_storage_hours",
    ):
        report_value = getattr(payload.workload, field)
        intake_value = getattr(payload.recommendation_input, field)
        if intake_value is not None and report_value != intake_value:
            raise HTTPException(422, "Report workload must match the reviewed intake values")
    baseline = recommend_deterministic(payload.recommendation_input)
    submitted = {
        (item.provider_id, item.model_id): item for item in payload.recommendations.recommendations
    }
    authoritative = {(item.provider_id, item.model_id): item for item in baseline.recommendations}
    if set(submitted) != set(authoritative):
        raise HTTPException(
            422, "Report recommendations do not match current compatible candidates"
        )
    for key, item in submitted.items():
        expected = authoritative[key]
        if (
            item.monthly_total_usd != expected.monthly_total_usd
            or item.annual_total_usd != expected.annual_total_usd
            or item.pricing_version != expected.pricing_version
        ):
            raise HTTPException(
                422, "Report recommendation pricing does not match the backend catalog"
            )
    if (
        payload.optimization.workload.provider_id != payload.workload.provider_id
        or payload.optimization.workload.model_id != payload.workload.model_id
        or payload.optimization.workload.model_dump(exclude={"name"})
        != payload.workload.model_dump(exclude={"name"})
    ):
        raise HTTPException(422, "Optimization workload must match the report workload")

    try:
        optimization = simulate(payload.optimization)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    lowest_cost = min((item.monthly_total_usd for item in baseline.recommendations), default=None)
    ordered_recommendations = []
    for index, verified in enumerate(baseline.recommendations, start=1):
        ordered_recommendations.append(
            verified.model_copy(
                update={
                    "ranking": index,
                    "reasoning": "Ranked deterministically by backend cost and compatibility.",
                    "trade_offs": (
                        ["Lowest estimated monthly cost among compatible candidates."]
                        if verified.monthly_total_usd == lowest_cost
                        else [
                            f"${verified.monthly_total_usd - lowest_cost:.2f}/month above "
                            "the lowest-priced compatible candidate."
                        ]
                    ),
                }
            )
        )
    report_recommendations = RecommendationResponse(
        missing_fields=[],
        clarification_questions=[],
        recommendations=ordered_recommendations,
        excluded_models=baseline.excluded_models,
        capability_evidence=baseline.capability_evidence,
        reasoning_mode=baseline.reasoning_mode,
        reasoning_notice="Backend rebuilt recommendation facts, costs, and order when saved.",
        eligibility_status=baseline.eligibility_status,
        eligibility_notice=baseline.eligibility_notice,
    )
    document = ReportDocument(
        workload=payload.workload,
        recommendations=report_recommendations,
        optimization=optimization,
    )
    public_token = secrets.token_urlsafe(32)
    management_token = secrets.token_urlsafe(32)
    expires_at = datetime.now(UTC) + REPORT_LIFETIME
    row = Report(
        owner_user_id=owner_user_id,
        owner_organization_id=owner_organization_id,
        token_hash=_hash_token(public_token),
        management_token_hash=_hash_token(management_token),
        report_data=document.model_dump(mode="json"),
        expires_at=expires_at,
    )
    session.add(row)
    session.flush()
    if payload.lead is not None:
        session.add(
            Lead(
                report_id=row.id,
                name=payload.lead.name,
                email=payload.lead.email,
                company=payload.lead.company,
                role=payload.lead.role,
                spend_band=payload.lead.spend_band,
                price_drop_signup=payload.lead.price_drop_signup,
            )
        )
    session.commit()
    session.refresh(row)
    settings = get_settings()
    return ReportCreated(
        report_id=row.id,
        public_url=f"{settings.public_app_url.rstrip('/')}/reports/{public_token}",
        management_token=management_token,
        expires_at=row.expires_at,
        report=document,
    )


def create_public_report(payload: PublicReportCreate, session: Session) -> ReportCreated:
    """Persist a guest report without creating or assigning an account owner."""
    try:
        optimization = simulate(payload.optimization)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc

    recommendations = []
    line_snapshots = []
    for position, workload in enumerate(payload.workloads):
        intake = IntakeDraft.model_validate(
            workload.model_dump(include=set(IntakeDraft.model_fields))
        )
        recommendation = recommend_deterministic(intake)
        recommendations.append(recommendation)
        if len(payload.workloads) > 1:
            line_optimization = simulate(OptimizationRequest(workload=workload))
            line_snapshots.append(
                {
                    "position": position,
                    "workload": workload.model_dump(mode="json"),
                    "recommendations": recommendation.model_dump(mode="json"),
                    "optimization": line_optimization.model_dump(mode="json"),
                }
            )

    document = ReportDocument(
        workload=payload.workloads[0],
        recommendations=recommendations[0],
        optimization=optimization,
        workload_lines=line_snapshots,
    )
    public_token, management_token = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    expires_at = datetime.now(UTC) + REPORT_LIFETIME
    row = Report(
        owner_user_id=None,
        owner_organization_id=None,
        token_hash=_hash_token(public_token),
        management_token_hash=_hash_token(management_token),
        report_data=document.model_dump(mode="json"),
        expires_at=expires_at,
    )
    if payload.lead is not None:
        row.leads.append(
            Lead(
                name=payload.lead.name,
                email=payload.lead.email,
                company=payload.lead.company,
                role=payload.lead.role,
                spend_band=payload.lead.spend_band,
                price_drop_signup=payload.lead.price_drop_signup,
            )
        )
    session.add(row)
    session.commit()
    session.refresh(row)
    settings = get_settings()
    return ReportCreated(
        report_id=row.id,
        public_url=f"{settings.public_app_url.rstrip('/')}/reports/{public_token}",
        management_token=management_token,
        expires_at=row.expires_at,
        report=document,
    )


def _create_group_report(
    payload: ReportCreate,
    session: Session,
    owner_user_id: int,
    owner_organization_id: int | None,
) -> ReportCreated:
    owner_condition = (
        WorkloadGroup.owner_organization_id == owner_organization_id
        if owner_organization_id is not None
        else WorkloadGroup.owner_user_id == owner_user_id
    )
    group = session.scalar(
        select(WorkloadGroup).where(
            WorkloadGroup.id == payload.workload_group_id,
            owner_condition,
        )
    )
    if group is None:
        raise HTTPException(404, "Workload group not found")
    ordered = sorted(group.lines, key=lambda line: line.position)
    if len(ordered) < 2:
        raise HTTPException(422, "Grouped reports require at least two workload lines")
    inputs = [WorkloadCreate.model_validate(line.workload_data) for line in ordered]
    line_snapshots = []
    for row, workload in zip(ordered, inputs, strict=True):
        intake_values = workload.model_dump()
        intake = IntakeDraft.model_validate(
            {key: value for key, value in intake_values.items() if key in IntakeDraft.model_fields}
        )
        recommendations = recommend_deterministic(intake)
        optimization = simulate(
            OptimizationRequest(
                workload=workload,
                meterline={"enabled": True, "eligible_capacity_percentage": 100},
            )
        )
        line_snapshots.append(
            {
                "id": row.id,
                "position": row.position,
                "workload": workload.model_dump(mode="json"),
                "recommendations": recommendations.model_dump(mode="json"),
                "optimization": optimization.model_dump(mode="json"),
            }
        )
    aggregate = simulate(
        OptimizationRequest(
            workload_lines=inputs,
            meterline={"enabled": True, "eligible_capacity_percentage": 100},
        )
    )
    document = ReportDocument(
        workload=inputs[0],
        recommendations=RecommendationResponse.model_validate(line_snapshots[0]["recommendations"]),
        optimization=aggregate,
        workload_group_id=group.id,
        workload_lines=line_snapshots,
    )
    public_token, management_token = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    expires_at = datetime.now(UTC) + REPORT_LIFETIME
    row = Report(
        owner_user_id=owner_user_id,
        owner_organization_id=owner_organization_id,
        token_hash=_hash_token(public_token),
        management_token_hash=_hash_token(management_token),
        report_data=document.model_dump(mode="json"),
        expires_at=expires_at,
    )
    if payload.lead is not None:
        row.leads.append(
            Lead(
                name=payload.lead.name,
                email=payload.lead.email,
                company=payload.lead.company,
                role=payload.lead.role,
                spend_band=payload.lead.spend_band,
                price_drop_signup=payload.lead.price_drop_signup,
            )
        )
    session.add(row)
    session.commit()
    session.refresh(row)
    settings = get_settings()
    return ReportCreated(
        report_id=row.id,
        public_url=f"{settings.public_app_url.rstrip('/')}/reports/{public_token}",
        management_token=management_token,
        expires_at=expires_at,
        report=document,
    )


def get_public_report(token: str, session: Session):
    row = session.query(Report).filter(Report.token_hash == _hash_token(token)).first()
    if row is None:
        raise HTTPException(404, "Report not found or expired")
    expiration = row.expires_at
    if expiration.tzinfo is None:
        expiration = expiration.replace(tzinfo=UTC)
    if expiration <= datetime.now(UTC):
        raise HTTPException(404, "Report not found or expired")
    return {
        "created_at": row.created_at,
        "expires_at": row.expires_at,
        "report": row.report_data,
    }


def email_report(
    report_id: int,
    management_token: str,
    payload: EmailReportRequest,
    session: Session,
    settings: Settings | None = None,
) -> None:
    row = session.get(Report, report_id)
    if row is None or not compare_digest(row.management_token_hash, _hash_token(management_token)):
        raise HTTPException(404, "Report not found")
    expiration = row.expires_at
    if expiration.tzinfo is None:
        expiration = expiration.replace(tzinfo=UTC)
    if expiration <= datetime.now(UTC):
        raise HTTPException(404, "Report not found")
    lead = session.query(Lead).filter(Lead.report_id == report_id).first()
    if payload.recipient is None and lead is None:
        raise HTTPException(404, "Report recipient not found")
    recipient = payload.recipient or lead.email
    settings = settings or get_settings()
    parsed = urlparse(payload.public_url)
    configured_origin = urlparse(settings.public_app_url)
    if (
        parsed.scheme != configured_origin.scheme
        or parsed.netloc != configured_origin.netloc
        or not parsed.path.startswith("/reports/")
        or parsed.query
        or parsed.fragment
    ):
        raise HTTPException(422, "Public report URL is invalid")
    token = parsed.path.removeprefix("/reports/")
    if not token or not compare_digest(row.token_hash, _hash_token(token)):
        raise HTTPException(422, "Public report URL does not belong to this report")
    report_cost = row.report_data["optimization"]["baseline"]["monthly_total_usd"]
    try:
        send_report_email(settings, recipient, payload.public_url, f"${report_cost}")
    except EmailDeliveryError as exc:
        raise HTTPException(502, str(exc)) from exc
