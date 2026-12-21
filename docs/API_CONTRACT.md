# API contract

FastAPI/Pydantic v2 owns the contract. Every application endpoint is under `/api/v1`. OpenAPI is exported from the backend and TypeScript types are generated from it; frontend consumers use `frontend/src/lib/api-client.ts`.

## Foundation endpoint

### `GET /api/v1/health`

Returns service liveness and a non-secret database configuration status.

```json
{
  "status": "ok",
  "service": "lecortar-api",
  "database": "configured"
}
```

`database` is `configured` when a PostgreSQL URL is set and `not_configured` otherwise. This liveness route does not claim to prove credentials or database reachability. A later readiness check may perform a bounded connectivity probe.

## Day 2 routes

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/v1/catalog` | Effective-dated models, rates, pricing provenance, and capabilities |
| GET/POST | `/api/v1/workloads` | List and create saved workloads |
| GET/PUT/DELETE | `/api/v1/workloads/{id}` | Retrieve, replace, and delete workloads |
| POST | `/api/v1/estimates` | Calculate and persist an estimate from draft inputs |
| GET | `/api/v1/estimates` | List recent estimate snapshots, optionally filtered by workload |
| POST | `/api/v1/workloads/{id}/estimates` | Calculate and persist an estimate for a saved workload |
| GET | `/api/v1/estimates/{id}` | Retrieve an immutable estimate snapshot |
| POST | `/api/v1/intake/parse` | Deterministic natural-language extraction with explicit missing fields and clarification questions |
| POST | `/api/v1/recommendations` | Pricing-compatible model alternatives and cost estimates from the shared pricing engine |
| POST | `/api/v1/optimizations/simulate` | Request-time caching, batch, routing, and combined cost simulation |
| POST | `/api/v1/reports` | Persist a report and issue a public token |
| GET | `/api/v1/public/reports/{token}` | Read-only public report projection |
| POST | `/api/v1/leads` | Persist private contact details and associate a report |

Health, catalog, workload CRUD, estimate, intake, and recommendation routes are implemented. They are currently unauthenticated and must be treated as single-user/local development functionality; the API does not enforce user ownership or tenant isolation. Reports and leads remain planned functionality.

Intake extraction uses strict OpenRouter structured extraction when configured and available. Each populated field must include exact source text evidence. Invalid output and provider failures use the deterministic quantity parser. Unrecognized values remain null and are returned as missing fields with clarification questions. Clients must let users review and correct the draft before requesting recommendations. Recommendation input is validated with the same constraints as workload input before the provider pricing engine estimates it. Unsupported combinations are excluded with their validation reason. OpenRouter ranks only backend-generated candidate IDs. `reasoning_mode` indicates `openrouter` or `deterministic_fallback`. Capability records are in `backend/app/pricing/capabilities.json`. Current records are unknown and do not filter candidates.

Optimization simulations accept one baseline workload, cache and batch assumptions, and zero or more route allocations. Allocations cannot exceed 100 percent. Unallocated traffic remains on the baseline. The backend uses provider pricing strategies and reports unavailable scenarios when the requested combination is unsupported. Monthly totals are rounded to cents after combining unrounded routed portions. Annual totals equal the displayed monthly total multiplied by 12. Simulations are not persisted and do not route live provider traffic. Unknown task capability means model quality equivalence is not established.

## Contract rules

- Validate all inputs and outputs with typed Pydantic schemas; never silently fill missing workload quantities.
- Return stable error shapes via FastAPI's exception handling, without secrets or SQL details.
- Keep private lead data out of public report responses.
- Include currency, pricing effective date/version, assumptions, and unknown values in estimates. Persist the input workload, exact rate record, catalog/pricing versions, and calculated breakdown with each estimate; retrieval returns this snapshot without recalculation.
- Regenerate OpenAPI and frontend types after schema changes; update consumers and API tests in the same change.
- Configure CORS from explicit environment origins, not wildcard credentials.
