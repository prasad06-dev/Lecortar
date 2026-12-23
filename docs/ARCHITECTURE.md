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
- `llm`: optional OpenRouter client, structured response schema, prompts, and recommendation orchestration. It cannot calculate costs or create recommendation candidates.
- `alembic`: schema evolution; do not apply ad hoc production SQL.

## Frontend responsibilities

`frontend/src/app` owns routes and layouts. `components/workload`, `dashboard`, and `comparison` own product UI. `lib/api-client.ts` is the only HTTP boundary. Generated types live under `types`; do not edit generated contracts manually. API calls display backend results without reproducing calculations.

## Data and privacy

Use SQLAlchemy 2 with Alembic against PostgreSQL. Intake, workload, estimate, optimization and private report operations require a session and derive ownership from the authenticated account or organization. Reports store immutable public snapshot data separately from private lead records. Public and management report tokens are cryptographically random and stored by hash. Public reads use an explicit schema that excludes lead data. Email delivery uses Resend with backend environment credentials. Mandatory sign-in is a deliberate product decision that deviates from the assignment's anonymous visitor flow.

## Pricing and recommendations

Each price record identifies provider/model, currency/unit, input/output and applicable cache/batch rates, source URL, effective date, and catalog version. Estimates select the effective record for their calculation date and retain its full values and provenance; catalog changes affect new estimates only. Provider strategies explicitly encode cache, batch, peak/off-peak, and cache-storage behavior. Recommendations use deterministic backend candidate filtering and ranking through the provider pricing engine; the active recommendation path does not ask OpenRouter to rank candidates. Lecortar calculates candidate costs and generates factual trade-offs. Capability evidence is maintained in `pricing/capabilities.json`, validated with Pydantic, and remains `unknown` until model-specific official evidence is recorded. Unknown evidence does not remove a candidate.

Optimization scenarios recalculate combined costs from traffic assignment and billing rules. They do not add independent savings percentages, which would double-count. Cache writes/reads, eligible batch traffic, and each routed model's traffic are priced under that provider's own rules.

## Integration boundaries

The versioned API exposes workload CRUD, immutable estimate snapshots, intake, recommendation, request-time optimization, report persistence, lead capture, email delivery, and public read-only reports. Intake can use strict OpenRouter extraction when configured and falls back to deterministic parsing. Optimization scenarios do not execute provider requests. OpenAPI is exported from FastAPI and used to generate TypeScript types.
