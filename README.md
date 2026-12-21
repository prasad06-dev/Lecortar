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

The API exposes workload and estimate routes, natural-language intake, pricing-compatible recommendations, and request-time optimization simulations. Intake uses strict OpenRouter extraction when configured and available, with deterministic parsing as fallback. Recommendation ranking uses OpenRouter when configured and otherwise falls back to deterministic pricing order. The LLM may reorder only backend-validated candidate IDs. All prices come from the shared pricing engine. Current capability records are explicitly unknown, so recommendations do not claim task-quality fit. Database health indicates configuration only and does not claim successful live connectivity.

### Optimization simulations

The intake workflow lets users select a baseline and compare caching, batch, model-routing, and combined cost scenarios. Cache and batch assumptions are priced using each provider's catalogued billing strategy. Unsupported provider combinations are shown as unavailable. Traffic routing is simulation-only and does not send requests to model providers. Annual values assume the displayed monthly workload repeats unchanged for 12 months. Capability evidence remains unknown where model-specific verification has not been recorded.

### OpenRouter recommendations

Copy the root `.env.example` to an untracked `.env` and set `OPENROUTER_API_KEY` from your [OpenRouter API keys page](https://openrouter.ai/settings/keys). Set `OPENROUTER_MODEL` to a currently served Qwen model from the [OpenRouter model catalog](https://openrouter.ai/api/v1/models). The OpenRouter catalog currently lists `qwen/qwen3.8-27b:free`, but its model endpoint listing returned no serving endpoints during verification, so the example leaves the model blank instead of selecting an unavailable endpoint. Active Qwen model variants may be paid; check current pricing before selecting one. Configure `OPENROUTER_BASE_URL`, `LLM_TIMEOUT_SECONDS`, `LLM_ENABLED`, and `LLM_PROVIDER` there when needed. The key stays in the backend environment and is never sent to the browser. An empty key/model or provider failure keeps the recommendation endpoint available through deterministic fallback.

To run the normal offline tests, use `cd backend && python -m pytest tests/test_llm_recommendations.py`. For an opt-in live smoke test, set an active `OPENROUTER_MODEL` and `OPENROUTER_API_KEY` in the untracked root `.env`, then from `backend` run:

```powershell
$env:LECORTAR_OPENROUTER_SMOKE = "1"
python -m pytest tests/test_llm_recommendations.py -k live_smoke
Remove-Item Env:LECORTAR_OPENROUTER_SMOKE
```

Do not put keys in commands, source files, or committed environment files.

See `docs/REFERENCE_ANALYSIS.md` for inspected references and `docs/ARCHITECTURE.md` for the selected design.
