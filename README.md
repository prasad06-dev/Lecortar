# Lecortar

Lecortar analyzes LLM workloads and simulates cost optimization opportunities. The MVP is an estimate and recommendation platform, not a live LLM gateway.

## Repository layout

- `frontend/`: Next.js App Router application.
- `backend/`: FastAPI application and calculation/service modules.
- `docs/`: reference research, architecture, API contract, and shared rules.
- `supabase/migrations/`: database migration artifacts; Alembic owns schema migrations under `backend/alembic/`.
- `Lecortar-research/`: local reference clones, kept outside production application code.

## Prerequisites

- Node.js 20.9 or newer and npm.
- Python 3.12 or newer (the local environment currently has Python 3.14.6).
- PostgreSQL URL for live database connectivity; Supabase PostgreSQL is the intended host.

## Local setup

1. Copy the root `.env.example` to `.env` and set `DATABASE_URL` when a PostgreSQL instance is available. Copy `frontend/.env.example` to `frontend/.env.local`. Keep credentials private.
2. Backend: `cd backend`, create/activate a virtual environment, install `python -m pip install -e ".[dev]"`, then run `python -m uvicorn app.main:app --reload --port 8000`.
3. Frontend: `cd frontend`, run `npm ci`, then `npm run dev`.
4. Open `http://localhost:3000`. FastAPI docs are at `http://localhost:8000/docs`.

Frontend calls the backend at `NEXT_PUBLIC_API_BASE_URL` (default `http://localhost:8000`). Configure `CORS_ORIGINS` in the backend environment for the frontend origin.

On Windows PowerShell systems where script execution policy blocks `npm.ps1`, use `npm.cmd` in place of `npm`.

## Checks

- Backend tests: `cd backend && python -m pytest`
- PostgreSQL integration tests: see `docs/DATABASE_TESTING.md`; they require a dedicated local `lecortar_test` database URL
- Backend lint: `cd backend && python -m ruff check .`
- Frontend tests: `cd frontend && npm test`
- Frontend lint: `cd frontend && npm run lint`
- Frontend type check: `cd frontend && npm run typecheck`
- Frontend production build: `cd frontend && npm run build`
- Alembic history: from `backend`, `python -m alembic heads`
- Export OpenAPI: from `backend`, `python scripts/export_openapi.py`
- Generate frontend API types: from `frontend`, `npm run generate:api`

The current API foundation exposes `GET /api/v1/health`. Other product routes are planned in `docs/API_CONTRACT.md` and are not yet implemented. Database health indicates configuration only; it does not claim successful live connectivity.

See `docs/REFERENCE_ANALYSIS.md` for inspected references and `docs/ARCHITECTURE.md` for the selected design.
