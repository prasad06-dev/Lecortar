# Lecortar architecture

## Product boundary

Lecortar is an analysis and simulation platform. It accepts user-described workloads, calculates transparent estimates and compares compatible alternatives. It does not execute production LLM calls or claim equivalent quality without evidence.

## System shape

```mermaid
flowchart LR
  Browser[Next.js App Router] --> Client[Central typed API client]
  Client --> API[FastAPI /api/v1]
  API --> Services[Application services]
  Services --> Engine[Pricing, cost, recommendation, optimization]
  Services --> DB[SQLAlchemy 2]
  DB --> PG[Supabase PostgreSQL]
  Services --> External[LLM intake / Resend adapters]
```

One deployable Python API and one frontend form a modular monolith. Business rules belong in backend engines and services. API routers validate/serialize only. Frontend components collect inputs and render API results; they do not calculate costs.

## Backend module responsibilities

- `api/v1`: REST route definitions, dependency wiring, version prefix, consistent HTTP errors.
- `core`: settings, logging, security-sensitive configuration, CORS.
- `db` and `models`: SQLAlchemy session/base and persistence entities.
- `schemas`: Pydantic request/response models; source of truth for OpenAPI.
- `providers`: provider identifiers and future provider-facing adapters.
- `pricing`: sourced, effective-dated catalog and provider-specific billing rules.
- `engine`: pure cost and recommendation calculations, independently testable.
- `services`: application coordination for intake, estimates, reports, leads, and email.
- `alembic`: schema evolution; do not apply ad hoc production SQL.

## Frontend responsibilities

`frontend/src/app` owns routes and layouts. `components/workload`, `dashboard`, and `comparison` own product UI. `lib/api-client.ts` is the only HTTP boundary. Generated types live under `types`; do not edit generated contracts manually. API calls display backend results without reproducing calculations.

## Data and privacy

Use SQLAlchemy 2 with Alembic against the single Supabase PostgreSQL database. Workload and estimate routes currently have no authentication dependency or owner column; records are not isolated between users. Before multi-user access, add authenticated owner identity, persist owner IDs, and scope every workload and estimate query to that identity. Keep private contacts/leads in tables and APIs separate from public report snapshots. Public report URLs use cryptographically random tokens stored by hash where practical. Return only an explicit public report schema. Secrets are environment-provided and never serialized into frontend bundles.

## Pricing and recommendations

Each price record identifies provider/model, currency/unit, input/output and applicable cache/batch rates, source URL, effective date, and catalog version. Estimates select the effective record for their calculation date and retain its full values and provenance; catalog changes affect new estimates only. Provider strategies explicitly encode cache, batch, peak/off-peak, and cache-storage behavior. Missing rates produce an unknown estimate. First filter recommendations by task/capability requirements; then rank and explain eligible options with price, latency, reliability, and quality evidence kept distinct. Unsupported evidence is marked unavailable.

Optimization scenarios recalculate combined costs from traffic assignment and billing rules. They do not add independent savings percentages, which would double-count. Cache writes/reads, eligible batch traffic, and each routed model's traffic are priced under that provider's own rules.

## Integration boundaries

Day 2 exposes health, the versioned catalog, workload CRUD, and estimate create/retrieve routes under `docs/API_CONTRACT.md`. Each estimate stores immutable workload, pricing, catalog-version, and result snapshots. Workload deletion detaches linked estimates; it does not erase their snapshots. OpenAPI is exported from FastAPI and used to generate TypeScript types. Resend and LLM intake use provider-independent service interfaces. No live LLM execution is part of the MVP.
