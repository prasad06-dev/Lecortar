from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.api.deps import require_account
from app.db.session import get_session
from app.models import AccountUser, CostCalculation, Workload, WorkloadGroup, WorkloadLine
from app.pricing.catalog import CATALOG_VERSION, get_model, models
from app.pricing.engine import calculate
from app.schemas.workload import (
    CatalogRead,
    EstimateAnalyticsPoint,
    EstimateRead,
    WorkloadCreate,
    WorkloadGroupCreate,
    WorkloadGroupLineCreate,
    WorkloadGroupRead,
    WorkloadRead,
)

router = APIRouter()


def _owner_filter(model, account: AccountUser):
    if account.account_type == "business":
        return model.owner_organization_id == account.organization_id
    return model.owner_user_id == account.id


def workload_data(row):
    return row.workload_data | {
        "id": row.id,
        "created_at": row.created_at,
        "updated_at": row.updated_at,
    }


def estimate_data(row):
    result = row.result_snapshot
    return {
        "id": row.id,
        "workload_id": row.workload_id,
        "created_at": row.created_at,
        "pricing_version": row.pricing_version,
        "pricing_effective_date": row.pricing_snapshot["effective_from"],
        "currency": result["currency"],
        "monthly_total_usd": result["monthly_total_usd"],
        "annual_total_usd": result["annual_total_usd"],
        "breakdown": result["breakdown"],
        "assumptions": result["assumptions"],
        "workload_snapshot": row.workload_snapshot,
        "pricing_snapshot": row.pricing_snapshot,
    }


def validate_model(payload):
    try:
        get_model(payload.provider_id, payload.model_id)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.get("/catalog", response_model=CatalogRead)
def catalog():
    return {"catalog_version": CATALOG_VERSION, "models": models()}


@router.get("/workloads", response_model=list[WorkloadRead])
def list_workloads(
    session: Annotated[Session, Depends(get_session)],
    account: Annotated[AccountUser, Depends(require_account)],
):
    return [
        workload_data(row)
        for row in session.scalars(
            select(Workload).where(_owner_filter(Workload, account)).order_by(Workload.id)
        )
    ]


@router.post("/workloads", response_model=WorkloadRead, status_code=201)
def create_workload(
    payload: WorkloadCreate,
    session: Annotated[Session, Depends(get_session)],
    account: Annotated[AccountUser, Depends(require_account)],
):
    validate_model(payload)
    row = Workload(
        name=payload.name,
        owner_user_id=account.id,
        owner_organization_id=account.organization_id,
        provider_id=payload.provider_id,
        model_id=payload.model_id,
        workload_data=payload.model_dump(mode="json"),
    )
    session.add(row)
    session.commit()
    session.refresh(row)
    return workload_data(row)


@router.get("/workloads/{workload_id}", response_model=WorkloadRead)
def get_workload(
    workload_id: int,
    session: Annotated[Session, Depends(get_session)],
    account: Annotated[AccountUser, Depends(require_account)],
):
    row = session.scalar(
        select(Workload).where(Workload.id == workload_id, _owner_filter(Workload, account))
    )
    if row is None:
        raise HTTPException(404, "Workload not found")
    return workload_data(row)


@router.put("/workloads/{workload_id}", response_model=WorkloadRead)
def update_workload(
    workload_id: int,
    payload: WorkloadCreate,
    session: Annotated[Session, Depends(get_session)],
    account: Annotated[AccountUser, Depends(require_account)],
):
    row = session.scalar(
        select(Workload).where(Workload.id == workload_id, _owner_filter(Workload, account))
    )
    if row is None:
        raise HTTPException(404, "Workload not found")
    validate_model(payload)
    row.name = payload.name
    row.provider_id = payload.provider_id
    row.model_id = payload.model_id
    row.workload_data = payload.model_dump(mode="json")
    session.commit()
    session.refresh(row)
    return workload_data(row)


@router.delete("/workloads/{workload_id}", status_code=204)
def delete_workload(
    workload_id: int,
    session: Annotated[Session, Depends(get_session)],
    account: Annotated[AccountUser, Depends(require_account)],
):
    row = session.scalar(
        select(Workload).where(Workload.id == workload_id, _owner_filter(Workload, account))
    )
    if row is None:
        raise HTTPException(404, "Workload not found")
    session.delete(row)
    session.commit()
    return Response(status_code=204)


def group_data(group: WorkloadGroup):
    return {
        "id": group.id,
        "name": group.name,
        "lines": [group_line_data(line) for line in group.lines],
    }


def group_line_data(line: WorkloadLine) -> dict:
    data = WorkloadCreate.model_validate(line.workload_data).model_dump(mode="python")
    return {"id": line.id, "position": line.position, **data}


@router.post("/workload-groups", response_model=WorkloadGroupRead, status_code=201)
def create_workload_group(
    payload: WorkloadGroupCreate,
    session: Annotated[Session, Depends(get_session)],
    account: Annotated[AccountUser, Depends(require_account)],
):
    for line in payload.lines:
        validate_model(line)
    group = WorkloadGroup(
        name=payload.name.strip(),
        owner_user_id=account.id,
        owner_organization_id=account.organization_id,
    )
    group.lines = [
        WorkloadLine(position=i, workload_data=line.model_dump(mode="json"))
        for i, line in enumerate(payload.lines)
    ]
    session.add(group)
    session.commit()
    session.refresh(group)
    return group_data(group)


@router.get("/workload-groups", response_model=list[WorkloadGroupRead])
def list_workload_groups(
    session: Annotated[Session, Depends(get_session)],
    account: Annotated[AccountUser, Depends(require_account)],
):
    return [
        group_data(group)
        for group in session.scalars(
            select(WorkloadGroup)
            .where(_owner_filter(WorkloadGroup, account))
            .order_by(WorkloadGroup.id)
        )
    ]


@router.get("/workload-groups/{group_id}", response_model=WorkloadGroupRead)
def get_workload_group(
    group_id: int,
    session: Annotated[Session, Depends(get_session)],
    account: Annotated[AccountUser, Depends(require_account)],
):
    group = session.scalar(
        select(WorkloadGroup).where(
            WorkloadGroup.id == group_id, _owner_filter(WorkloadGroup, account)
        )
    )
    if group is None:
        raise HTTPException(404, "Workload group not found")
    return group_data(group)


@router.put("/workload-groups/{group_id}", response_model=WorkloadGroupRead)
def update_workload_group(
    group_id: int,
    payload: WorkloadGroupCreate,
    session: Annotated[Session, Depends(get_session)],
    account: Annotated[AccountUser, Depends(require_account)],
):
    group = session.scalar(
        select(WorkloadGroup).where(
            WorkloadGroup.id == group_id, _owner_filter(WorkloadGroup, account)
        )
    )
    if group is None:
        raise HTTPException(404, "Workload group not found")
    for line in payload.lines:
        validate_model(line)
    group.name = payload.name.strip()
    # Preserve existing line IDs by position; append/remove as needed.
    existing = sorted(group.lines, key=lambda item: item.position)
    for i, data in enumerate(payload.lines):
        if i < len(existing):
            existing[i].position = 100 + i
            existing[i].workload_data = data.model_dump(mode="json")
        else:
            group.lines.append(
                WorkloadLine(position=100 + i, workload_data=data.model_dump(mode="json"))
            )
    session.flush()
    group.lines = sorted(group.lines, key=lambda item: item.position)[: len(payload.lines)]
    for i, line in enumerate(group.lines):
        line.position = i
    session.commit()
    session.refresh(group)
    return group_data(group)


@router.delete("/workload-groups/{group_id}", status_code=204)
def delete_workload_group(
    group_id: int,
    session: Annotated[Session, Depends(get_session)],
    account: Annotated[AccountUser, Depends(require_account)],
):
    group = session.scalar(
        select(WorkloadGroup).where(
            WorkloadGroup.id == group_id, _owner_filter(WorkloadGroup, account)
        )
    )
    if group is None:
        raise HTTPException(404, "Workload group not found")
    session.delete(group)
    session.commit()
    return Response(status_code=204)


@router.get("/workload-groups/{group_id}/lines", response_model=list[dict])
def list_group_lines(
    group_id: int,
    session: Annotated[Session, Depends(get_session)],
    account: Annotated[AccountUser, Depends(require_account)],
):
    group = session.scalar(
        select(WorkloadGroup).where(
            WorkloadGroup.id == group_id, _owner_filter(WorkloadGroup, account)
        )
    )
    if group is None:
        raise HTTPException(404, "Workload group not found")
    return [group_line_data(x) for x in sorted(group.lines, key=lambda x: x.position)]


@router.put("/workload-groups/{group_id}/lines/order", response_model=list[dict])
def reorder_group_lines(
    group_id: int,
    line_ids: list[int],
    session: Annotated[Session, Depends(get_session)],
    account: Annotated[AccountUser, Depends(require_account)],
):
    with session.begin():
        group = session.scalar(
            select(WorkloadGroup)
            .where(WorkloadGroup.id == group_id, _owner_filter(WorkloadGroup, account))
            .with_for_update()
        )
        if group is None:
            raise HTTPException(404, "Workload group not found")
        by_id = {line.id: line for line in group.lines}
        if len(line_ids) != len(by_id) or set(line_ids) != set(by_id):
            raise HTTPException(422, "Order must contain all lines exactly once")
        for i, line_id in enumerate(line_ids):
            by_id[line_id].position = 100 + i
        session.flush()
        for i, line_id in enumerate(line_ids):
            by_id[line_id].position = i
        result = [
            group_line_data(by_id[line_id]) | {"position": i} for i, line_id in enumerate(line_ids)
        ]
    return result


@router.get("/workload-groups/{group_id}/lines/{line_id}", response_model=dict)
def get_group_line(
    group_id: int,
    line_id: int,
    session: Annotated[Session, Depends(get_session)],
    account: Annotated[AccountUser, Depends(require_account)],
):
    line = session.scalar(
        select(WorkloadLine)
        .join(WorkloadGroup)
        .where(
            WorkloadLine.id == line_id,
            WorkloadLine.group_id == group_id,
            _owner_filter(WorkloadGroup, account),
        )
    )
    if line is None:
        raise HTTPException(404, "Workload group line not found")
    return group_line_data(line)


@router.post("/workload-groups/{group_id}/lines", response_model=dict, status_code=201)
def add_group_line(
    group_id: int,
    payload: WorkloadGroupLineCreate,
    session: Annotated[Session, Depends(get_session)],
    account: Annotated[AccountUser, Depends(require_account)],
):
    with session.begin():
        group = session.scalar(
            select(WorkloadGroup)
            .where(WorkloadGroup.id == group_id, _owner_filter(WorkloadGroup, account))
            .with_for_update()
        )
        if group is None:
            raise HTTPException(404, "Workload group not found")
        validate_model(payload.workload)
        ordered = sorted(group.lines, key=lambda x: x.position)
        pos = len(ordered) if payload.position is None else payload.position
        if pos > len(ordered) or len(ordered) >= 50:
            raise HTTPException(422, "Invalid line position")
        for i, item in enumerate(ordered):
            item.position = 100 + i
        session.flush()
        added = WorkloadLine(
            group_id=group_id,
            position=100 + len(ordered),
            workload_data=payload.workload.model_dump(mode="json"),
        )
        session.add(added)
        ordered.insert(pos, added)
        for i, item in enumerate(ordered):
            item.position = i
        session.flush()
        result = group_line_data(added)
    return result


@router.put("/workload-groups/{group_id}/lines/{line_id}", response_model=dict)
def update_group_line(
    group_id: int,
    line_id: int,
    payload: WorkloadCreate,
    session: Annotated[Session, Depends(get_session)],
    account: Annotated[AccountUser, Depends(require_account)],
):
    with session.begin():
        line = session.scalar(
            select(WorkloadLine)
            .where(WorkloadLine.id == line_id, WorkloadLine.group_id == group_id)
            .join(WorkloadGroup, WorkloadGroup.id == WorkloadLine.group_id)
            .where(_owner_filter(WorkloadGroup, account))
            .with_for_update()
        )
        if line is None:
            raise HTTPException(404, "Workload group line not found")
        validate_model(payload)
        line.workload_data = payload.model_dump(mode="json")
        result = group_line_data(line)
    return result


@router.delete("/workload-groups/{group_id}/lines/{line_id}", status_code=204)
def delete_group_line(
    group_id: int,
    line_id: int,
    session: Annotated[Session, Depends(get_session)],
    account: Annotated[AccountUser, Depends(require_account)],
):
    with session.begin():
        group = session.scalar(
            select(WorkloadGroup)
            .where(WorkloadGroup.id == group_id, _owner_filter(WorkloadGroup, account))
            .with_for_update()
        )
        if group is None:
            raise HTTPException(404, "Workload group not found")
        line = session.get(WorkloadLine, line_id)
        if line is None or line.group_id != group_id:
            raise HTTPException(404, "Workload group line not found")
        ordered = [x for x in sorted(group.lines, key=lambda x: x.position) if x.id != line_id]
        session.delete(line)
        for i, item in enumerate(ordered):
            item.position = 100 + i
        session.flush()
        for i, item in enumerate(ordered):
            item.position = i
    return Response(status_code=204)


def persist_estimate(
    payload, session, owner_user_id: int, owner_organization_id: int | None, workload_id=None
):
    try:
        model, price = get_model(payload.provider_id, payload.model_id)
        result = calculate(model, price, payload)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    snap = {
        **price,
        "provider_id": payload.provider_id,
        "model_id": payload.model_id,
        "display_name": model["display_name"],
        "catalog_version": CATALOG_VERSION,
    }
    data = {
        k: (
            str(v)
            if isinstance(v, Decimal)
            else [
                {
                    **x,
                    "monthly_cost_usd": str(x["monthly_cost_usd"]),
                    "rate_per_million_usd": str(x["rate_per_million_usd"]),
                }
                for x in v
            ]
            if k == "breakdown"
            else v
        )
        for k, v in result.items()
    }
    row = CostCalculation(
        owner_user_id=owner_user_id,
        owner_organization_id=owner_organization_id,
        workload_id=workload_id,
        catalog_version=CATALOG_VERSION,
        pricing_version=price["version"],
        workload_snapshot=payload.model_dump(mode="json"),
        pricing_snapshot=snap,
        result_snapshot=data,
    )
    session.add(row)
    session.commit()
    session.refresh(row)
    return estimate_data(row)


@router.post("/estimates", response_model=EstimateRead, status_code=201)
def create_estimate(
    payload: WorkloadCreate,
    session: Annotated[Session, Depends(get_session)],
    account: Annotated[AccountUser, Depends(require_account)],
):
    return persist_estimate(payload, session, account.id, account.organization_id)


@router.post("/workloads/{workload_id}/estimates", response_model=EstimateRead, status_code=201)
def estimate_workload(
    workload_id: int,
    session: Annotated[Session, Depends(get_session)],
    account: Annotated[AccountUser, Depends(require_account)],
):
    row = session.scalar(
        select(Workload).where(Workload.id == workload_id, _owner_filter(Workload, account))
    )
    if row is None:
        raise HTTPException(404, "Workload not found")
    return persist_estimate(
        WorkloadCreate.model_validate(row.workload_data),
        session,
        account.id,
        account.organization_id,
        row.id,
    )


@router.get("/estimates", response_model=list[EstimateRead])
def list_estimates(
    session: Annotated[Session, Depends(get_session)],
    account: Annotated[AccountUser, Depends(require_account)],
    limit: int = Query(default=25, ge=1, le=100),
    workload_id: int | None = None,
):
    statement = (
        select(CostCalculation)
        .where(_owner_filter(CostCalculation, account))
        .order_by(desc(CostCalculation.created_at), desc(CostCalculation.id))
        .limit(limit)
    )
    if workload_id is not None:
        statement = statement.where(CostCalculation.workload_id == workload_id)
    return [estimate_data(row) for row in session.scalars(statement)]


@router.get("/analytics/estimates", response_model=list[EstimateAnalyticsPoint])
def estimate_analytics(
    session: Annotated[Session, Depends(get_session)],
    account: Annotated[AccountUser, Depends(require_account)],
    days: int = Query(default=90, ge=1, le=3650),
    workload_id: int | None = Query(default=None, gt=0),
    provider_id: str | None = Query(default=None, min_length=1, max_length=40),
):
    """Return dated estimate snapshots, not external provider billing data."""
    cutoff = datetime.now(UTC) - timedelta(days=days)
    statement = (
        select(CostCalculation)
        .where(
            _owner_filter(CostCalculation, account),
            CostCalculation.created_at >= cutoff,
        )
        .order_by(CostCalculation.created_at, CostCalculation.id)
        .limit(500)
    )
    if workload_id is not None:
        statement = statement.where(CostCalculation.workload_id == workload_id)
    points = []
    for row in session.scalars(statement):
        pricing = row.pricing_snapshot
        if provider_id is not None and pricing.get("provider_id") != provider_id:
            continue
        points.append(
            EstimateAnalyticsPoint(
                estimate_id=row.id,
                created_at=row.created_at,
                workload_id=row.workload_id,
                workload_name=row.workload_snapshot["name"],
                provider_id=pricing["provider_id"],
                model_id=pricing["model_id"],
                estimated_monthly_usd=row.result_snapshot["monthly_total_usd"],
                estimated_annual_usd=row.result_snapshot["annual_total_usd"],
            )
        )
    return points


@router.get("/estimates/{estimate_id}", response_model=EstimateRead)
def get_estimate(
    estimate_id: int,
    session: Annotated[Session, Depends(get_session)],
    account: Annotated[AccountUser, Depends(require_account)],
):
    row = session.scalar(
        select(CostCalculation).where(
            CostCalculation.id == estimate_id, _owner_filter(CostCalculation, account)
        )
    )
    if row is None:
        raise HTTPException(404, "Estimate not found")
    return estimate_data(row)
