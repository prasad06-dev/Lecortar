from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.db.session import get_session
from app.models import CostCalculation, Workload
from app.pricing.catalog import CATALOG_VERSION, get_model, models
from app.pricing.engine import calculate
from app.schemas.workload import CatalogRead, EstimateRead, WorkloadCreate, WorkloadRead

router = APIRouter()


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
def list_workloads(session: Annotated[Session, Depends(get_session)]):
    return [workload_data(row) for row in session.scalars(select(Workload).order_by(Workload.id))]


@router.post("/workloads", response_model=WorkloadRead, status_code=201)
def create_workload(payload: WorkloadCreate, session: Annotated[Session, Depends(get_session)]):
    validate_model(payload)
    row = Workload(
        name=payload.name,
        provider_id=payload.provider_id,
        model_id=payload.model_id,
        workload_data=payload.model_dump(mode="json"),
    )
    session.add(row)
    session.commit()
    session.refresh(row)
    return workload_data(row)


@router.get("/workloads/{workload_id}", response_model=WorkloadRead)
def get_workload(workload_id: int, session: Annotated[Session, Depends(get_session)]):
    row = session.get(Workload, workload_id)
    if row is None:
        raise HTTPException(404, "Workload not found")
    return workload_data(row)


@router.put("/workloads/{workload_id}", response_model=WorkloadRead)
def update_workload(
    workload_id: int, payload: WorkloadCreate, session: Annotated[Session, Depends(get_session)]
):
    row = session.get(Workload, workload_id)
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
def delete_workload(workload_id: int, session: Annotated[Session, Depends(get_session)]):
    row = session.get(Workload, workload_id)
    if row is None:
        raise HTTPException(404, "Workload not found")
    session.delete(row)
    session.commit()
    return Response(status_code=204)


def persist_estimate(payload, session, workload_id=None):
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
def create_estimate(payload: WorkloadCreate, session: Annotated[Session, Depends(get_session)]):
    return persist_estimate(payload, session)


@router.post("/workloads/{workload_id}/estimates", response_model=EstimateRead, status_code=201)
def estimate_workload(workload_id: int, session: Annotated[Session, Depends(get_session)]):
    row = session.get(Workload, workload_id)
    if row is None:
        raise HTTPException(404, "Workload not found")
    return persist_estimate(WorkloadCreate.model_validate(row.workload_data), session, row.id)


@router.get("/estimates", response_model=list[EstimateRead])
def list_estimates(
    session: Annotated[Session, Depends(get_session)],
    limit: int = Query(default=25, ge=1, le=100),
    workload_id: int | None = None,
):
    statement = (
        select(CostCalculation)
        .order_by(desc(CostCalculation.created_at), desc(CostCalculation.id))
        .limit(limit)
    )
    if workload_id is not None:
        statement = statement.where(CostCalculation.workload_id == workload_id)
    return [estimate_data(row) for row in session.scalars(statement)]


@router.get("/estimates/{estimate_id}", response_model=EstimateRead)
def get_estimate(estimate_id: int, session: Annotated[Session, Depends(get_session)]):
    row = session.get(CostCalculation, estimate_id)
    if row is None:
        raise HTTPException(404, "Estimate not found")
    return estimate_data(row)
