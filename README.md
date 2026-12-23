# Lecortar

Lecortar is a workload-shaped LLM cost comparison and optimization simulator for engineering leaders and founders who need to review token spend across model providers. It produces deterministic estimates and immutable shareable reports; it is not a production inference gateway and does not report provider billing as actual spend.

**Deployment:** [DEPLOYMENT URL — TO BE ADDED]

## Submission media

- **Application screenshots:** PENDING. Add at least three genuine screenshots from a running build, or one genuine 30-second-or-longer screen recording. No screenshot is claimed in this repository; the current `frontend/public` assets are icons and a logo, not application screenshots.
- **Demo video:** PENDING USER INPUT. Add a public YouTube or Loom URL after recording the real application.
- **Public repository:** PENDING. The configured GitHub repository is private; public visibility and submission access have not been verified.

## Quick start

### Requirements

- Node.js 20.9+ and npm.
- Python 3.12+.
- PostgreSQL for persistent local integration. Unit/API tests have their own SQLite fixtures; these do not prove PostgreSQL behavior.

### Run locally

1. Copy root `.env.example` to an untracked `.env` and set local values. Do not commit it. Copy `frontend/.env.example` to `frontend/.env.local` and set `NEXT_PUBLIC_API_BASE_URL`.
2. In `backend`, create a virtual environment, install `python -m pip install -e ".[dev]"`, apply migrations with `python -m alembic upgrade head` against the intended local database, then run `python -m uvicorn app.main:app --reload --port 8000`.
3. In `frontend`, run `npm ci` and `npm run dev`.
4. Open `http://localhost:3000`; API docs are at `http://localhost:8000/docs`.
5. For PostgreSQL tests, use a separate local database named `lecortar_test` through `LECORTAR_TEST_DATABASE_URL`. Never point the test suite at production or a development database.

### Environment variable names

Backend settings are documented in `.env.example`: `DATABASE_URL`, `CORS_ORIGINS`, `ENVIRONMENT`, `LLM_PROVIDER`, `LLM_ENABLED`, `OPENROUTER_API_KEY`, `OPENROUTER_MODEL`, `OPENROUTER_BASE_URL`, `LLM_TIMEOUT_SECONDS`, `LLM_INPUT_USD_PER_MILLION_TOKENS`, `LLM_OUTPUT_USD_PER_MILLION_TOKENS`, `LLM_OUTPUT_TOKEN_LIMIT`, `LLM_DAILY_BUDGET_USD`, `LLM_RATE_LIMIT_REQUESTS`, `LEAD_RATE_LIMIT_REQUESTS`, `RATE_LIMIT_WINDOW_SECONDS`, `RATE_LIMIT_HASH_SECRET`, `TRUSTED_PROXY_IPS`, `OPENAI_API_KEY`, `RESEND_API_KEY`, `RESEND_FROM_EMAIL`, and `PUBLIC_APP_URL`. Frontend uses `NEXT_PUBLIC_API_BASE_URL`. Values are intentionally omitted here.

### Intended deployment

Deployment has not been completed. Intended topology: Next.js on Vercel, FastAPI on Render, and managed PostgreSQL. Create separate production secrets in each host, set the backend CORS origin to the Vercel domain, set the frontend API base URL to the Render API, configure trusted proxy addresses and HTTPS cookies, then apply Alembic migrations to a new production database before opening traffic. Verify a backup/restore plan, health/readiness, email delivery, browser behavior, and Lighthouse mobile scores before submission.

## Decisions

1. **Mandatory sign-in for full audits and private workspaces:** the assignment describes an anonymous visitor journey. Lecortar deliberately requires authentication for intake, saved workloads, estimates, optimization and report creation so records have enforceable owner or organization scopes. The public landing and illustrative demo remain accessible. This is an explicit departure from the assignment's “No login is required” requirement; Lecortar does not claim strict compliance with that item.
2. **LLM for extraction, deterministic code for recommendations and math:** model output is schema-validated, reviewable and allowed to fall back to manual parsing. Ranking and costs use catalog-backed backend logic so the LLM cannot invent prices or change authoritative totals.
3. **PostgreSQL and Alembic for shared state:** report snapshots, invitations, budget reservations and IP windows need durable cross-worker state and constraints. SQLite fixtures remain useful for fast tests but are not evidence for PostgreSQL locking.
4. **Decimal-based money and string JSON representation:** exact decimal arithmetic avoids binary-float currency drift. Monetary decimals serialize as strings where the contract requires exact precision; visual chart consumers explicitly convert them to numbers.
5. **Shared database controls instead of process-local counters:** atomic reservations and rate-window upserts coordinate backend workers. The trade-off is database contention and fail-closed behavior when the database is unavailable.

## Main workflows and evidence

- Anonymous visitors can view the public landing and catalog-backed illustrative demo.
- Signed-in users can parse and edit workload data, manage ordered workload groups, receive deterministic comparisons, simulate caching/batch/routing and eligible Meterline capacity, and create reports.
- Reports preserve input and calculation snapshots; public report endpoints omit private lead contact data. Report links have expiration and generated Open Graph/Twitter metadata.
- Resend is used for configured reset, invitation, and report emails. Registration does not send verification mail; email verification is not a workspace prerequisite.
- OpenRouter is optional and used for plain-English intake parsing only. A database-backed $5/day UTC reservation cap and distributed rate limits fail closed; a missing/invalid configuration falls back or rejects before provider execution according to the endpoint.
- The catalog contains 21 entries across six providers, with only two distinct DeepSeek API offerings. Catalog evidence and unresolved pricing discrepancies are documented in `PRICING_SOURCES.md` and `MODEL_TIERS.md`.

## Checks

Commands and exact latest recorded outcomes are in [`TESTS.md`](TESTS.md). The local backend suite recently reported 141 passed and 7 skipped; PostgreSQL integration and the opt-in live OpenRouter test were not run in that process. Frontend reported 13 tests passing, with lint, typecheck and production build passing. These results do not establish deployment, live Resend delivery, Lighthouse scores, or PostgreSQL migration application.
