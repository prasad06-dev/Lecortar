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
| POST | `/api/v1/intake/parse` | Structured extraction with explicit missing fields |
| POST | `/api/v1/recommendations` | Capability-filtered explainable alternatives |
| POST | `/api/v1/reports` | Persist a report and issue a public token |
| GET | `/api/v1/public/reports/{token}` | Read-only public report projection |
| POST | `/api/v1/leads` | Persist private contact details and associate a report |

The Day 2 routes above are implemented. They are currently unauthenticated and must be treated as single-user/local development functionality; the API does not enforce user ownership or tenant isolation. Intake, recommendations, reports, and leads remain planned functionality.

## Contract rules

- Validate all inputs and outputs with typed Pydantic schemas; never silently fill missing workload quantities.
- Return stable error shapes via FastAPI's exception handling, without secrets or SQL details.
- Keep private lead data out of public report responses.
- Include currency, pricing effective date/version, assumptions, and unknown values in estimates. Persist the input workload, exact rate record, catalog/pricing versions, and calculated breakdown with each estimate; retrieval returns this snapshot without recalculation.
- Regenerate OpenAPI and frontend types after schema changes; update consumers and API tests in the same change.
- Configure CORS from explicit environment origins, not wildcard credentials.
