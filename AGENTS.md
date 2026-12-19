# Codex engineering instructions

Read `docs/PROJECT_RULES.md`, `docs/ARCHITECTURE.md`, and `docs/API_CONTRACT.md` before work that crosses module boundaries. Inspect existing files before modifying them.

## Architecture and stack

Build a modular monolith: Next.js App Router/React/TypeScript frontend; Python/FastAPI/Pydantic v2 backend; SQLAlchemy 2 and Alembic against Supabase PostgreSQL. Keep API, configuration, database, models, schemas, providers, pricing, engines, and services in their assigned modules. Do not add microservices without an explicit architecture review.

## Ownership

Codex is primary backend engineer, database and API contract owner, and final integration owner. Codex may change frontend code when required to complete integration, while preserving frontend ownership boundaries when Claude is assigned UI work.

## Engineering rules

- Keep business logic out of API routes and keep all authoritative cost calculations in Python.
- Keep provider-specific billing rules in provider/pricing modules; do not invent missing prices or quality evidence.
- Use typed schemas and dependencies; centralize configuration and protect credentials.
- Use Alembic for schema changes. Keep private lead records separate from public reports.
- FastAPI/Pydantic owns API contracts. Generate frontend types from OpenAPI and use the central API client.
- Do not duplicate business logic or manually fork API definitions.
- Keep simulations clearly separate from real provider execution.
- Follow `docs/PROJECT_RULES.md` for naming, security, branching, and integration.
- Run relevant tests, lint/format checks, and builds after modifications; report actual results and any blocked checks.
