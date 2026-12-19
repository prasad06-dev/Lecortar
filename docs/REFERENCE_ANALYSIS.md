# Reference repository analysis

Inspected the local clones in `Lecortar-research/` on 2026-12-19. Each clone was clean and on `main` at its locally tracked `origin/main` commit. No reference implementation files are copied into Lecortar. All three root licenses are MIT; retain notices if code is ever reused and review dependency licenses separately.

## Repository overview

| Repository | Commit | Stack | Main purpose |
| --- | --- | --- | --- |
| [llm-cost-optimizer](https://github.com/jt-mchorse/llm-cost-optimizer) | `cd85964` | Python 3.11+, dependency-free core; optional Anthropic, Redis and Streamlit | Runtime cache, batch, routing and savings telemetry |
| [CostOpt](https://github.com/khusshdesai/CostOpt) | `a9fe26c` | Python 3.10+, FastAPI, Pydantic, YAML; JavaScript console, TypeScript SDK, VS Code extension | Local-first SDK, optimization and observability |
| [llm-cost-simulator](https://github.com/jeanmalaquias/llm-cost-simulator) | `8f96b87` | Python 3.12+, Pydantic, FastAPI; Next.js 15 / React 19 frontend | Workload cost estimation, scenario composition and comparison |

The inspected local clones were clean. Their main branches pointed to the listed commits; no uncommitted edits were observed. The analysis describes those snapshots, not guarantees about future upstream revisions.

## Repository 1: llm-cost-optimizer

### Folder structure

```text
cost_optimizer/       cache, pricing, router, batch, telemetry
dashboard/           Streamlit savings dashboard
docs/                 architecture, benchmarks, savings artifacts
scripts/              benchmark, threshold tuning, demo helpers
tests/                hermetic unit suite and separately gated integration suite
.github/workflows/    CI and manual live-API integration
```

### Structure and relevant implementation

- `cost_optimizer/pricing.py`: validated model-specific prices and cache multipliers; unknown models do not receive invented rates.
- `cost_optimizer/cache_wrapper.py`: Anthropic prompt-cache wrapper and cache telemetry.
- `cost_optimizer/semantic_cache.py`: pluggable embedder and storage interfaces, TTL and invalidation.
- `cost_optimizer/router.py`: cheap-first fallback with explicit uncertainty signals and decisions.
- `cost_optimizer/batch.py`: backend protocol, idempotent batch jobs and result-cost comparison.
- `dashboard/app.py`, `scripts/bench_savings.py`, `docs/architecture.md`: offline savings dashboard and shared benchmark artifacts.
- `tests/`: extensive hermetic unit coverage; live Anthropic integration tests are separately gated.
- `.github/workflows/ci.yml`, `integration.yml`: separate hermetic and credentialed integration workflows.

There is no REST API route layer or frontend API contract in this repository. Its Python core has no runtime dependencies; Anthropic, Redis, and Streamlit are optional extras. No database or migration system was found.

### API, deployment, tests

There are no REST routes; `dashboard/app.py` is a Streamlit interface. Unit tests run without provider credentials; real Anthropic cache tests are isolated under `tests/integration/` and manually triggered in CI. CI is configured, but no application deployment target/configuration was found in the inspected tree.

### Strong patterns and limitations

Pricing is explicit, cache writes and reads are treated differently, malformed telemetry can abstain, batch submission supports idempotency, and routing records why it escalated. Protocol seams and hermetic tests make the core easy to exercise. Its pricing table and Anthropic-specific cache/batch mechanics are not a multi-provider product catalog. The toolkit does not provide persistent customer reports or a web application backend.

## Repository 2: CostOpt

### Folder structure

```text
src/costopt/           SDK, API, pricing, optimization, cache and telemetry
pricing/providers/     provider YAML catalogs (Anthropic, Google, Hugging Face, Ollama, OpenAI)
dashboard/             local browser dashboard assets
packages/node-sdk/     TypeScript client and tests
vscode-extension/      editor integration and client
tests/unit/            unit tests
benchmarks/            cache latency benchmark
docs/                  architecture, security, gaps and product notes
.github/workflows/     CI
```

### Structure and relevant implementation

- `src/costopt/api/routes.py`, `api/server.py`: local FastAPI routes and server entry point.
- `src/costopt/optimization/decision_engine.py`, `analyzer.py`, `model_registry.py`, `fallback_manager.py`: decisions, analysis, model registry and fallback.
- `src/costopt/pricing.py` and `pricing/providers/*.yaml`: provider pricing definitions and catalog inputs.
- `src/costopt/cache.py`, `semantic_cache.py`, `router.py`, `telemetry.py`, `alerts.py`, `anomaly.py`: runtime strategies and observability.
- `dashboard/`: browser dashboard; `packages/node-sdk/`: TypeScript client; `vscode-extension/`: editor interface.
- `tests/unit/`, `.github/workflows/ci.yml`: unit tests and CI.

The Python package declares OpenAI, FastAPI, Uvicorn, YAML, Pydantic, tiktoken and requests dependencies. The repository also includes a JavaScript dashboard, a TypeScript SDK, and a VS Code extension. API routes serve a local optimization console, rather than Lecortar's proposed report-analysis contract. No PostgreSQL/Alembic report-persistence subsystem was identified.

### API routes

`src/costopt/api/server.py` mounts `src/costopt/api/routes.py` under `/api`. The route file includes `GET /api/models`, `/api/overview`, `/api/optimizations/summary`, `/api/charts/savings`, `/api/charts/models`, `/api/recommendations`, `/api/anomalies`, `/api/telemetry/recent`, `/api/requests/summary`, `/api/requests/list`, `/api/config`, `/api/config/parsed`, `/api/vscode/health`, and additional simulation, strategy, reset, agent, feature, and telemetry-stream routes. `POST /api/telemetry/generate`, `/api/simulate`, `/api/strategy`, and `/api/config` are among its mutating/simulation operations. These endpoints are dashboard/SDK support, not direct workload-estimate contracts.

### Tests and deployment

The repository has `tests/unit/`, Node SDK tests under `packages/node-sdk/tests/`, and a CI workflow. The server and dashboard are designed to run locally; no hosted deployment configuration was identified in the inspected top-level tree.

### Strong patterns and limitations

Policy-oriented decision logic, a model registry, fallback seams, and telemetry provide useful design references. Provider pricing is organized as data rather than route code. The product is a local SDK/observability tool with a broad integration surface; that shape and its runtime gateway behavior are outside Lecortar's simulation-only MVP. Its local data and UI are not the public-report persistence design Lecortar needs.

## Repository 3: llm-cost-simulator

### Folder structure

```text
src/tokenomics/        Pydantic workload/catalog/scenario and estimator package
src/tokenomics/api/    FastAPI application
src/tokenomics/data/   bundled versioned catalog JSON
web/app/               Next.js App Router pages/components
web/lib/               browser-side cost helper
web/data/              frontend catalog copy
examples/              YAML scenario
tests/                 core, API and CLI tests
docs/                  architecture and methodology
.github/workflows/     CI and price-update workflow
```

### Structure and relevant implementation

- `src/tokenomics/workload.py`: Pydantic workload and optimization models.
- `src/tokenomics/data/catalog.json`, `catalog.py`: dated pricing snapshot with a source URL on each model.
- `src/tokenomics/estimator.py`: baseline, optimization, route-weighting, comparison and break-even calculations.
- `src/tokenomics/scenario.py`: scenario model and URL-safe encode/decode.
- `src/tokenomics/api/main.py`: FastAPI health, catalog, estimate, compare, break-even and scenario routes.
- `web/app/`, `web/lib/cost.ts`, `web/data/catalog.json`: Next.js/React calculator and a second copy of the catalog and cost formula.
- `tests/test_core.py`, `tests/test_api_cli.py`, `.github/workflows/ci.yml`: engine/API tests and CI.

The Python package uses Pydantic v2, FastAPI, Uvicorn, and PyYAML. Its web package uses Next.js 15.1 and React 19. The implementation has a clean workload/catalog/estimator/scenario separation and clear pricing provenance. It has no relational persistence, migrations, lead handling, or durable report tokens. Its share token is base64-encoded scenario state, not an unguessable persisted report. `web/lib/cost.ts` duplicates the backend formula, which can drift and conflicts with Lecortar's backend-only calculation rule. Routing and caching are simplified model assumptions; provider-specific cache and batch rules are not comprehensively represented.

### API routes, tests, deployment

`src/tokenomics/api/main.py` exposes `GET /healthz`, `GET /catalog`, `POST /estimate`, `POST /compare`, `POST /breakeven`, `POST /scenario/encode`, and `GET /scenario/decode`. The catalog is loaded at module startup. Tests cover core math plus API/CLI behavior; GitHub Actions runs the Python suite and the web build. README documents Vercel as a possible web deployment, but the inspected repository has no backend hosting or PostgreSQL deployment configuration.

## Licensing

Each reference root has an MIT license. This permits reuse subject to retaining the license and copyright notice. Lecortar will initially use architectural ideas and independently implement its code. Reusing snippets later requires recording source and attribution. Dependency and model-provider terms remain separate review items.

## Selected patterns for Lecortar

1. Use Repository 3's separation between workload schema, catalog, engine, scenario, and API, but expose only backend-generated results to the UI.
2. Store provider prices as dated, sourced data and represent unknown rates explicitly.
3. Take Repository 1's explicit cache write/read pricing, protocol seams, abstention behavior, and hermetic testing approach.
4. Take Repository 2's model registry, capability-first filtering, explainable decision records, and telemetry boundaries for later recommendations.
5. Use a modular monolith with FastAPI schemas as the API contract, PostgreSQL persistence for reports, and generated TypeScript API types.

## Rejected patterns and improvements

- Do not use URL-encoded state as the durable public report store; issue a high-entropy token referencing a persisted report and keep lead data in a separate private record.
- Do not mirror formulas or catalog data in TypeScript. The frontend displays typed API results only.
- Do not put provider billing rules in routes or collapse cache/batch prices into a universal discount.
- Do not adopt a live LLM gateway or runtime provider execution for this analysis/simulation MVP.
- Add Alembic-managed relational persistence, consistent `/api/v1` routes, central settings, CORS allowlists, and privacy-safe public schemas.
- Keep benchmark evidence separate from prices and mark quality/latency as unknown when unsupported.

## Unified architecture recommendation

Use a modular monolith with a Next.js App Router frontend and FastAPI backend. FastAPI/Pydantic v2 owns validation and OpenAPI. A central frontend API client consumes generated types. Backend routes delegate to services; services coordinate pricing/catalog, cost engine, recommendation/optimization engine, report, lead, and email modules. Provider adapters and pricing rules remain separated from generic calculations. SQLAlchemy 2 and Alembic connect to Supabase PostgreSQL. Reports contain public analysis snapshots and unguessable public tokens; private lead/contact records are stored separately. The MVP simulates strategies and does not execute customer LLM calls. Pricing source, effective date, and catalog version travel with estimates and reports.
