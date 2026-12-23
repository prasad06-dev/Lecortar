from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AccountUser, CostCalculation, Report


def _owner_filter(model, account: AccountUser):
    if account.account_type == "business":
        return model.owner_organization_id == account.organization_id
    return model.owner_user_id == account.id


def _decimal(value) -> Decimal:
    return Decimal(str(value or "0"))


def _report_optimized(optimization: dict, baseline: Decimal) -> Decimal:
    for name in ("combined_with_meterline", "combined"):
        variant = optimization.get(name) or {}
        value = variant.get("monthly_total_usd")
        if variant.get("available") and value is not None:
            return _decimal(value)
    return baseline


def _report_snapshots(row: Report) -> list[dict]:
    document = row.report_data
    grouped = document.get("workload_lines") or []
    if grouped:
        group_id = document.get("workload_group_id") or "unknown"
        result = []
        for line in grouped:
            workload = line.get("workload") or {}
            optimization = line.get("optimization") or {}
            baseline = _decimal((optimization.get("baseline") or {}).get("monthly_total_usd"))
            optimized = _report_optimized(optimization, baseline)
            line_id = line.get("id", "unknown")
            result.append(
                {
                    "snapshot_id": f"report:{row.id}:line:{line_id}",
                    "workload_key": f"group:{group_id}:line:{line_id}",
                    "created_at": row.created_at,
                    "source": "report",
                    "workload_id": None,
                    "workload_name": workload.get("name") or f"Workload line {line_id}",
                    "provider_id": workload.get("provider_id") or "unknown",
                    "model_id": workload.get("model_id") or "unknown",
                    "baseline_monthly_usd": baseline,
                    "optimized_monthly_usd": optimized,
                    "monthly_savings_usd": baseline - optimized,
                }
            )
        return result
    workload = document.get("workload") or {}
    optimization = document.get("optimization") or {}
    baseline = _decimal((optimization.get("baseline") or {}).get("monthly_total_usd"))
    optimized = _report_optimized(optimization, baseline)
    return [
        {
            "snapshot_id": f"report:{row.id}",
            "workload_key": f"report:{row.id}",
            "created_at": row.created_at,
            "source": "report",
            "workload_id": None,
            "workload_name": workload.get("name") or f"Report {row.id}",
            "provider_id": workload.get("provider_id")
            or optimization.get("baseline_provider_id", "unknown"),
            "model_id": workload.get("model_id")
            or optimization.get("baseline_model_id", "unknown"),
            "baseline_monthly_usd": baseline,
            "optimized_monthly_usd": optimized,
            "monthly_savings_usd": baseline - optimized,
        }
    ]


def _snapshot_records(
    session: Session,
    account: AccountUser,
    start: datetime,
    workload_id: int | None,
) -> list[dict]:
    estimate_query = (
        select(CostCalculation)
        .where(_owner_filter(CostCalculation, account), CostCalculation.created_at >= start)
        .order_by(CostCalculation.created_at, CostCalculation.id)
        .limit(5000)
    )
    if workload_id is not None:
        estimate_query = estimate_query.where(CostCalculation.workload_id == workload_id)
    records = []
    for row in session.scalars(estimate_query):
        monthly = _decimal(row.result_snapshot.get("monthly_total_usd"))
        workload = row.workload_snapshot
        provider_id = row.pricing_snapshot.get(
            "provider_id", workload.get("provider_id", "unknown")
        )
        model_id = row.pricing_snapshot.get("model_id", workload.get("model_id", "unknown"))
        workload_name = workload.get("name") or f"Estimate {row.id}"
        workload_key = (
            f"workload:{row.workload_id}" if row.workload_id is not None else f"estimate:{row.id}"
        )
        records.append(
            {
                "snapshot_id": f"estimate:{row.id}",
                "workload_key": workload_key,
                "created_at": row.created_at,
                "source": "estimate",
                "workload_id": row.workload_id,
                "workload_name": workload_name,
                "provider_id": provider_id,
                "model_id": model_id,
                "baseline_monthly_usd": monthly,
                "optimized_monthly_usd": monthly,
                "monthly_savings_usd": Decimal(0),
            }
        )
    if workload_id is None:
        report_query = (
            select(Report)
            .where(_owner_filter(Report, account), Report.created_at >= start)
            .order_by(Report.created_at, Report.id)
            .limit(2000)
        )
        for row in session.scalars(report_query):
            records.extend(_report_snapshots(row))
    return sorted(records, key=lambda item: (item["created_at"], item["snapshot_id"]))


def _bucket(value: datetime, aggregation: str) -> date:
    day = value.astimezone(UTC).date() if value.tzinfo else value.date()
    if aggregation == "day":
        return day
    if aggregation == "week":
        return day - timedelta(days=day.weekday())
    return day.replace(day=1)


def _totals(records: list[dict]) -> tuple[Decimal, Decimal, Decimal]:
    baseline = sum((item["baseline_monthly_usd"] for item in records), Decimal(0))
    optimized = sum((item["optimized_monthly_usd"] for item in records), Decimal(0))
    return baseline, optimized, baseline - optimized


def _distribution(records: list[dict], field: str) -> list[dict]:
    grouped: dict[str, list[dict]] = defaultdict(list)
    for item in records:
        grouped[str(item[field])].append(item)
    total = sum((item["baseline_monthly_usd"] for item in records), Decimal(0))
    slices = []
    for label, values in grouped.items():
        baseline, optimized, savings = _totals(values)
        percentage = (baseline * 100 / total).quantize(Decimal("0.01")) if total else Decimal(0)
        slices.append(
            {
                "label": label,
                "baseline_monthly_usd": baseline,
                "optimized_monthly_usd": optimized,
                "monthly_savings_usd": savings,
                "share_percentage": percentage,
            }
        )
    return sorted(slices, key=lambda item: (-item["baseline_monthly_usd"], item["label"]))


def dashboard_analytics(
    session: Session,
    account: AccountUser,
    *,
    days: int = 365,
    aggregation: str = "month",
    workload_id: int | None = None,
    workload_name: str | None = None,
    provider_id: str | None = None,
) -> dict:
    now = datetime.now(UTC)
    start = now - timedelta(days=days)
    records = _snapshot_records(session, account, start, workload_id)
    if workload_name is not None:
        records = [item for item in records if item["workload_name"] == workload_name]
    if provider_id is not None:
        records = [item for item in records if item["provider_id"] == provider_id]
    latest_by_workload: dict[str, dict] = {}
    by_bucket: dict[date, dict[str, dict]] = defaultdict(dict)
    for item in records:
        latest_by_workload[item["workload_key"]] = item
        by_bucket[_bucket(item["created_at"], aggregation)][item["workload_key"]] = item
    latest = list(latest_by_workload.values())
    baseline, optimized, savings = _totals(latest)
    trend = []
    for bucket_start, per_workload in sorted(by_bucket.items()):
        baseline_at_date, optimized_at_date, savings_at_date = _totals(list(per_workload.values()))
        trend.append(
            {
                "bucket_start": bucket_start,
                "baseline_monthly_usd": baseline_at_date,
                "optimized_monthly_usd": optimized_at_date,
                "monthly_savings_usd": savings_at_date,
            }
        )
    return {
        "period_start": start.date(),
        "period_end": now.date(),
        "aggregation": aggregation,
        "snapshot_count": len(records),
        "baseline_monthly_usd": baseline,
        "optimized_monthly_usd": optimized,
        "monthly_savings_usd": savings,
        "annual_savings_usd": savings * 12,
        "provider_distribution": _distribution(latest, "provider_id"),
        "model_distribution": _distribution(latest, "model_id"),
        "workload_distribution": _distribution(latest, "workload_name"),
        "trend": trend,
        "snapshots": records,
    }
