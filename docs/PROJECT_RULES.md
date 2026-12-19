# Shared project rules

Codex owns backend implementation, database, API schemas, and final integration. Claude owns frontend implementation and frontend review. Both must preserve the modular monolith and coordinate API changes through the contract owner.

## Stack and ownership

- Frontend: Next.js App Router, React, TypeScript, Tailwind CSS, shadcn/ui, Recharts.
- Backend: Python, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic.
- Data: Supabase-hosted PostgreSQL, accessed through SQLAlchemy; Alembic is the migration system.
- External services: structured LLM intake behind an adapter; Resend behind an email service.
- `frontend/` is UI-owned; `backend/`, `supabase/`, and API schemas are backend-owned. `docs/API_CONTRACT.md` is jointly followed and backend-owned.

## Conventions

- Use descriptive `snake_case` Python names and `PascalCase` TypeScript components/types.
- Add types at module boundaries and keep functions small and focused.
- Put provider-specific prices/rules in pricing/provider modules, never route handlers.
- Keep authoritative business logic in Python; frontend code formats and displays server results.
- Read existing files and current contracts before editing them.
- Keep secrets in local environment variables or hosting secret stores. Commit only safe placeholders in `.env.example`.

## API and type generation

FastAPI/Pydantic is the single contract source. All routes use `/api/v1`. Export OpenAPI from the backend and regenerate TypeScript types using the documented command. Frontend calls go through one central API client. Contract changes update schemas, OpenAPI snapshot, generated types, frontend consumers, and API tests together. Never invent endpoints in the UI.

## Database

Use SQLAlchemy 2 models and Alembic migrations. Do not change deployed schema outside migrations. Keep private lead/contact information separate from public report projection. Add constraints and indexes where they enforce product invariants. Supabase is the host for the one PostgreSQL database, not a second persistence abstraction.

## Testing and quality

Write focused backend and frontend tests for changed behavior. Run relevant tests, formatting, lint, and build checks before submitting. Do not claim checks passed unless they ran successfully. Networked/live-provider tests must be opt-in and must not spend money in default CI. Pricing tests include provider-specific cache/batch behavior and unknown prices.

## Security and errors

Validate input at API boundaries. Avoid logging secrets or private report data. Use explicit CORS origins, unguessable public tokens, read-only public report schemas, and consistent error responses. Never expose credentials to browser bundles.

## Collaboration and integration

Use a single Git repository and separate feature branches/worktrees for parallel work. Do not have Codex and Claude modify the same branch simultaneously. Review diffs and API compatibility before integration. `main` remains stable; Codex owns final integration. Document assumptions and incomplete work in the change summary.
