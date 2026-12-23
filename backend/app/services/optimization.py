from decimal import ROUND_HALF_UP, Decimal

from app.pricing.catalog import get_model
from app.pricing.engine import calculate
from app.schemas.optimization import (
    BatchScenario,
    CacheScenario,
    CostSummary,
    OptimizationRequest,
    OptimizationResponse,
    OptimizationVariant,
    RouteAllocation,
)
from app.schemas.workload import WorkloadCreate

CENT = Decimal("0.01")
LINE_PRECISION = Decimal("0.0000000001")


def _money(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def _cache_workload(workload: WorkloadCreate, scenario: CacheScenario) -> WorkloadCreate:
    if not scenario.enabled:
        return workload
    eligible = Decimal(workload.avg_input_tokens) * scenario.eligible_input_percentage / 100
    cache_hits = eligible * scenario.cache_hit_rate / 100
    cache_writes = eligible - cache_hits
    return workload.model_copy(
        update={
            "cached_input_tokens_per_request": cache_hits,
            "cache_write_tokens_per_request": cache_writes,
            "cache_write_ttl": scenario.cache_write_ttl or workload.cache_write_ttl,
            "average_cache_storage_hours": (
                scenario.average_cache_storage_hours
                if scenario.average_cache_storage_hours is not None
                else workload.average_cache_storage_hours
            ),
        }
    )


def _batch_workload(workload: WorkloadCreate, scenario: BatchScenario) -> WorkloadCreate:
    if not scenario.enabled:
        return workload
    return workload.model_copy(
        update={"batch_request_percentage": scenario.batch_request_percentage}
    )


def _one_cost(workload: WorkloadCreate, traffic_share: Decimal = Decimal(1)):
    model, price = get_model(workload.provider_id, workload.model_id)
    result = calculate(
        model,
        price,
        workload,
        traffic_share=traffic_share,
        line_precision=LINE_PRECISION,
    )
    raw_monthly = sum((line["monthly_cost_usd"] for line in result["breakdown"]), Decimal(0))
    return raw_monthly, price["version"]


def _sum_costs(workloads: list[tuple[WorkloadCreate, Decimal]]):
    total = Decimal(0)
    versions = []
    for workload, share in workloads:
        cost, version = _one_cost(workload, share)
        total += cost
        if version not in versions:
            versions.append(version)
    return total, versions


def _variant(
    baseline_monthly: Decimal,
    optimized_raw_monthly: Decimal | None,
    versions: list[str] | None = None,
    assumptions: list[str] | None = None,
    limitations: list[str] | None = None,
    exclusions: list[str] | None = None,
) -> OptimizationVariant:
    if optimized_raw_monthly is None:
        return OptimizationVariant(
            available=False,
            pricing_versions=versions or [],
            assumptions=assumptions or [],
            limitations=limitations or [],
            exclusions=exclusions or [],
        )
    baseline = _money(baseline_monthly)
    monthly = _money(optimized_raw_monthly)
    monthly_savings = baseline - monthly
    percentage = (
        (monthly_savings / baseline * 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if baseline
        else None
    )
    return OptimizationVariant(
        available=True,
        monthly_total_usd=monthly,
        annual_total_usd=(monthly * 12).quantize(CENT),
        monthly_savings_usd=monthly_savings,
        annual_savings_usd=(monthly_savings * 12).quantize(CENT),
        savings_percentage=percentage,
        pricing_versions=versions or [],
        assumptions=(assumptions or []) + ["Monthly usage repeats unchanged for 12 months."],
        limitations=limitations or [],
        exclusions=exclusions or [],
    )


def _try_costs(workloads, assumptions, limitations=None):
    try:
        total, versions = _sum_costs(workloads)
        return total, versions, []
    except (ValueError, TypeError) as exc:
        return None, [], [str(exc)]


def _route_workloads(
    workload: WorkloadCreate,
    routes: list[RouteAllocation],
    caching: CacheScenario,
    batch: BatchScenario,
):
    routed_share = sum((route.traffic_percentage for route in routes), Decimal(0)) / 100
    assignments = [(workload, Decimal(1) - routed_share)] if routed_share < 1 else []
    for route in routes:
        target = workload.model_copy(
            update={"provider_id": route.provider_id, "model_id": route.model_id}
        )
        target = _batch_workload(_cache_workload(target, caching), batch)
        assignments.append((target, route.traffic_percentage / 100))
    if assignments and assignments[0][1] > 0:
        assignments[0] = (
            _batch_workload(_cache_workload(workload, caching), batch),
            assignments[0][1],
        )
    return assignments


def simulate(request: OptimizationRequest) -> OptimizationResponse:
    if request.workload_lines:
        results = [
            simulate(request.model_copy(update={"workload": line, "workload_lines": []}, deep=True))
            for line in request.workload_lines
        ]
        baseline_monthly = sum((item.baseline.monthly_total_usd for item in results), Decimal(0))

        def aggregate(field: str) -> OptimizationVariant:
            variants = [getattr(item, field) for item in results]
            if not all(item.available for item in variants):
                return OptimizationVariant(
                    available=False,
                    exclusions=[reason for item in variants for reason in item.exclusions],
                )
            monthly = sum((item.monthly_total_usd or Decimal(0) for item in variants), Decimal(0))
            variant = _variant(
                baseline_monthly,
                monthly,
                list(dict.fromkeys(v for item in variants for v in item.pricing_versions)),
                assumptions=["Each workload line is calculated independently before aggregation."],
            )
            if field in {"meterline", "combined_with_meterline"}:
                eligible = sum(
                    (item.eligible_capacity_cost_monthly_usd or Decimal(0) for item in variants),
                    Decimal(0),
                )
                discount = sum(
                    (item.capacity_discount_monthly_usd or Decimal(0) for item in variants),
                    Decimal(0),
                )
                variant = variant.model_copy(
                    update={
                        "eligible_capacity_percentage": (
                            request.meterline.eligible_capacity_percentage
                        ),
                        "eligible_capacity_cost_monthly_usd": eligible,
                        "capacity_discount_percentage": Decimal("20"),
                        "capacity_discount_monthly_usd": discount,
                    }
                )
            return variant

        first = results[0]
        baseline = CostSummary(
            monthly_total_usd=_money(baseline_monthly),
            annual_total_usd=_money(baseline_monthly) * 12,
            pricing_versions=list(
                dict.fromkeys(v for item in results for v in item.baseline.pricing_versions)
            ),
        )
        return OptimizationResponse(
            baseline_provider_id=first.baseline_provider_id,
            baseline_model_id=first.baseline_model_id,
            baseline=baseline,
            prompt_caching=aggregate("prompt_caching"),
            batch_processing=aggregate("batch_processing"),
            model_routing=aggregate("model_routing"),
            combined=aggregate("combined"),
            meterline=aggregate("meterline"),
            combined_with_meterline=aggregate("combined_with_meterline"),
            capability_evidence="Per-line capability evidence is reported by each workload result.",
            workload_results=[
                {
                    "name": line.name,
                    "baseline": result.baseline,
                    "combined": result.combined,
                }
                for line, result in zip(request.workload_lines, results, strict=True)
            ],
        )
    assert request.workload is not None
    workload = request.workload
    baseline_raw, baseline_version = _one_cost(workload)
    baseline_monthly = _money(baseline_raw)
    baseline = CostSummary(
        monthly_total_usd=baseline_monthly,
        annual_total_usd=(baseline_monthly * 12).quantize(CENT),
        pricing_versions=[baseline_version],
    )
    unknown_capability = (
        "Task capability evidence is unknown for catalog models. This is a cost simulation, "
        "not a claim of equivalent model behavior or quality."
    )

    cache_workload = _cache_workload(workload, request.caching)
    cache_raw, cache_versions, cache_errors = _try_costs(
        [(cache_workload, Decimal(1))], [], [unknown_capability]
    )
    caching = _variant(
        baseline_monthly,
        cache_raw,
        cache_versions,
        [
            f"Cache eligibility is {request.caching.eligible_input_percentage}% of input tokens.",
            f"Cache hit rate is {request.caching.cache_hit_rate}% of eligible input tokens.",
            "Misses are charged as cache writes under the selected provider's strategy.",
        ]
        if request.caching.enabled
        else ["Prompt caching is disabled."],
        [unknown_capability],
        cache_errors,
    )

    batch_workload = _batch_workload(workload, request.batch)
    batch_raw, batch_versions, batch_errors = _try_costs(
        [(batch_workload, Decimal(1))], [], [unknown_capability]
    )
    batch_result = _variant(
        baseline_monthly,
        batch_raw,
        batch_versions,
        [f"{request.batch.batch_request_percentage}% of requests use catalogued batch rates."]
        if request.batch.enabled
        else ["Batch processing is disabled."],
        ["Processing latency can differ for provider batch jobs and is not estimated."],
        batch_errors,
    )

    route_assignments = _route_workloads(workload, request.routes, CacheScenario(), BatchScenario())
    route_raw, route_versions, route_errors = _try_costs(
        route_assignments,
        ["Unallocated traffic stays on the baseline model."],
        [unknown_capability],
    )
    routing = _variant(
        baseline_monthly,
        route_raw,
        route_versions,
        [
            f"Routed traffic is "
            f"{sum((item.traffic_percentage for item in request.routes), Decimal(0))}%.",
            "Each route uses the destination model's own provider pricing strategy.",
            "Unrouted traffic stays on the baseline model.",
        ],
        [unknown_capability],
        route_errors,
    )

    combined_assignments = _route_workloads(
        workload, request.routes, request.caching, request.batch
    )
    combined_raw, combined_versions, combined_errors = _try_costs(
        combined_assignments, [], [unknown_capability]
    )
    combined = _variant(
        baseline_monthly,
        combined_raw,
        combined_versions,
        [
            "Caching and batch assumptions are applied independently to each traffic assignment.",
            "Traffic allocations are applied once and cannot exceed 100%.",
            "Each assigned portion is priced by its destination model's provider strategy.",
        ],
        [unknown_capability],
        combined_errors,
    )

    eligible_percentage = request.meterline.eligible_capacity_percentage
    if request.meterline.enabled:
        eligible_cost = baseline_monthly * eligible_percentage / Decimal("100")
        capacity_discount = eligible_cost * Decimal("0.20")
        meterline_result = _variant(
            baseline_monthly,
            baseline_monthly - capacity_discount,
            [baseline_version],
            [
                "Meterline applies 20% only to the configured eligible capacity share.",
                f"Eligible capacity: {eligible_percentage}%.",
                "The commitment discount is applied once to the selected cost scenario.",
            ],
        ).model_copy(
            update={
                "eligible_capacity_percentage": eligible_percentage,
                "eligible_capacity_cost_monthly_usd": eligible_cost,
                "capacity_discount_percentage": Decimal("20"),
                "capacity_discount_monthly_usd": capacity_discount,
            }
        )
        combined_cost = combined.monthly_total_usd
        if combined.available and combined_cost is not None:
            combined_eligible_cost = combined_cost * eligible_percentage / Decimal("100")
            combined_capacity_discount = combined_eligible_cost * Decimal("0.20")
            discounted_combined = combined_cost - combined_capacity_discount
            combined_meterline = _variant(
                baseline_monthly,
                discounted_combined,
                combined.pricing_versions,
                [
                    "Cache, batch, and routing are priced first; capacity is discounted once.",
                    f"Eligible capacity: {eligible_percentage}%.",
                ],
                combined.limitations,
            ).model_copy(
                update={
                    "eligible_capacity_percentage": eligible_percentage,
                    "eligible_capacity_cost_monthly_usd": combined_eligible_cost,
                    "capacity_discount_percentage": Decimal("20"),
                    "capacity_discount_monthly_usd": combined_capacity_discount,
                }
            )
        else:
            combined_meterline = OptimizationVariant(
                available=False,
                exclusions=combined.exclusions or ["Combined scenario is unavailable."],
            )
    else:
        meterline_result = OptimizationVariant(
            available=False, exclusions=["Meterline committed capacity is disabled."]
        )
        combined_meterline = OptimizationVariant(
            available=False, exclusions=["Meterline committed capacity is disabled."]
        )

    return OptimizationResponse(
        baseline_provider_id=workload.provider_id,
        baseline_model_id=workload.model_id,
        baseline=baseline,
        prompt_caching=caching,
        batch_processing=batch_result,
        model_routing=routing,
        combined=combined,
        meterline=meterline_result,
        combined_with_meterline=combined_meterline,
        capability_evidence=unknown_capability,
        workload_results=[],
    )
