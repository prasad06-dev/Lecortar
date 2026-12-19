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

## Planned routes (not implemented by the foundation)

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/v1/catalog` | Versioned models, pricing provenance, and capabilities |
| POST | `/api/v1/intake/parse` | Structured extraction with explicit missing fields |
| POST | `/api/v1/estimates` | Backend-authored scenario cost estimate |
| POST | `/api/v1/recommendations` | Capability-filtered explainable alternatives |
| POST | `/api/v1/reports` | Persist a report and issue a public token |
| GET | `/api/v1/public/reports/{token}` | Read-only public report projection |
| POST | `/api/v1/leads` | Persist private contact details and associate a report |

The planned routes are documentation only until their implementation phase. No placeholder endpoints should imply functionality exists.

## Contract rules

- Validate all inputs and outputs with typed Pydantic schemas; never silently fill missing workload quantities.
- Return stable error shapes via FastAPI's exception handling, without secrets or SQL details.
- Keep private lead data out of public report responses.
- Include currency, pricing effective date/version, assumptions, and unknown values in estimates.
- Regenerate OpenAPI and frontend types after schema changes; update consumers and API tests in the same change.
- Configure CORS from explicit environment origins, not wildcard credentials.
