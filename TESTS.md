# Tests and Verification

## Run commands

```powershell
Set-Location backend
python -m pytest -v -p no:cacheprovider
python -m ruff check --no-cache .
python -m ruff format --check .
python -m alembic heads
```

```powershell
Set-Location frontend
npm.cmd test -- --run
npm.cmd run lint
npm.cmd run typecheck
npm.cmd run build
```

PostgreSQL-only tests are selected with `python -m pytest -m postgres -v -p no:cacheprovider` from `backend`. They require `LECORTAR_TEST_DATABASE_URL` to point to the dedicated local `lecortar_test` database. SQLite results are not a substitute. The live OpenRouter smoke test is opt-in and is not run in the ordinary offline suite.

## Backend test files

| File | Coverage and notable assertions |
|---|---|
| `backend/tests/test_abuse_controls.py` | Atomic rate-limit behavior, budget reservation/settlement/release, UTC reset, rollback, bounded cleanup, definite versus ambiguous provider outcomes. |
| `backend/tests/test_analytics_api.py` | Saved estimate/report aggregation, account scope, provider/workload filters, snapshot-derived distributions. |
| `backend/tests/test_auth_api.py` | Individual/business registration and immediate sign-in, legacy verified/unverified accounts, production Secure cookie, no verification mail, reset, session revoke, ownership isolation. |
| `backend/tests/test_catalog_recommendations.py` | Catalog validation, six providers/21 entries, quality classification availability, deterministic top-three eligibility, unsupported levers, Mistral summarisation, no eligible downgrade. |
| `backend/tests/test_database_config.py` | Missing database configuration fails explicitly and PostgreSQL URLs use the expected driver. |
| `backend/tests/test_health.py` | Health response and honest database-configuration state. |
| `backend/tests/test_intake_api.py` | Manual parsing, missing/ambiguous fields, validation, shared price calculations, unsupported combinations and optimization API wiring. |
| `backend/tests/test_llm_recommendations.py` | Structured output/schema validation, candidate allowlist/fallback, evidence validation, request errors, timeout/rate-limit behavior, deterministic ranking. One optional live smoke test is skipped by default. |
| `backend/tests/test_optimization.py` | Cache, batch, routing, combined optimization, six-workload aggregation and Meterline. Explicit anti-double-count tests include `test_combined_uses_one_traffic_allocation_and_applies_batch_and_cache_once` and `test_meterline_combines_after_other_optimization_levers_without_double_counting`. |
| `backend/tests/test_organizations_api.py` | Invitations, roles, organization scoping, revocation/rejection/expiry, unverified invitee access, and manual link fallback. |
| `backend/tests/test_pricing_engine.py` | Provider-specific rate calculations, effective dates, cache/batch arithmetic, unsupported combinations, DeepSeek behavior and exact Decimal totals. Anti-double-count coverage includes `test_openai_batch_splits_usage_without_double_counting`. |
| `backend/tests/test_public_demo.py` | Public demo is labeled illustrative and uses catalog-calculated costs. |
| `backend/tests/test_reports_api.py` | Report snapshots, private lead isolation, public access/expiry, deterministic ordering, grouped report behavior and Resend adapter responses. |
| `backend/tests/test_workload_api.py` | Saved-workload CRUD, validation, group line CRUD/order, numeric metadata JSON types and route resolution. |
| `backend/tests/test_postgres_abuse_concurrency.py` | Three independent-session PostgreSQL concurrency cases: same-IP first use, existing window exact limit, and shared $5 budget ceiling. **Skipped in the latest local run.** |
| `backend/tests/test_postgres_grouped_reports.py` | Full PostgreSQL group/report lifecycle, independent per-line calculations, public privacy, and immutable report snapshot. **Skipped in the latest local run.** |
| `backend/tests/test_postgres_integration.py` | PostgreSQL workload/estimate/report lifecycle and immutable snapshot. **Skipped in the latest local run.** |
| `backend/tests/test_postgres_organizations.py` | PostgreSQL membership migration and constraints. **Skipped in the latest local run.** |

The cost-engine minimum is met by the actual pricing and optimization suites: `test_pricing_engine.py` and `test_optimization.py` contain numerous provider/scenario tests, including the three named no-double-count assertions above. LLM-output validation is exercised by `test_model_response_schema_rejects_extra_fields_and_duplicate_ids`, `test_openrouter_client_rejects_unsupported_content_shapes`, and `test_openrouter_malformed_or_schema_invalid_response_is_rejected` in `test_llm_recommendations.py`.

## Frontend test files

| File | Coverage |
|---|---|
| `frontend/src/app/intake/page.test.tsx` | Review/edit intake values and recommendation/optimization results. |
| `frontend/src/app/workloads/page.test.tsx` | Saved workload and workload-group interaction. |
| `frontend/src/components/auth/auth-forms.test.tsx` | Registration success message is immediate and does not ask for verification email. |
| `frontend/src/components/dashboard/analytics-dashboard.test.tsx` | API-driven analytics loading and displayed snapshot totals. |
| `frontend/src/components/dashboard/public-demo.test.tsx` | Illustrative demo and backend-priced output. |
| `frontend/src/components/dashboard/results-dashboard.test.tsx` | Results presentation, comparison, and lead/report actions. |

## Latest local evidence (2026-12-24)

- Backend: **141 passed, 7 skipped**, one Starlette/httpx deprecation warning. Six skips are PostgreSQL integration tests because `LECORTAR_TEST_DATABASE_URL` was unavailable; the seventh is the optional live OpenRouter smoke test. Therefore PostgreSQL behavior is not verified by this result.
- Frontend: **13 passed** across six test files; ESLint, TypeScript typecheck, and production build passed.
- Ruff lint and `ruff format --check` passed.
- `git diff --check` passed with line-ending warnings.
- `python -m alembic heads` reported `20261226_0007`. This confirms the local migration source head, not that migration was applied to PostgreSQL.

## CI and remote evidence

`.github/workflows/ci.yml` is present at the required path. It runs backend Ruff and pytest, Alembic heads and OpenAPI consistency, then frontend lint, tests, typecheck and build on pushes to `main` and pull requests targeting `main`. It does not run Ruff formatting check or PostgreSQL-marked integration tests. No authenticated latest-commit green-check evidence is available in the local repository. Remote GitHub read access was intermittent in this audit and the latest remote tree could not be compared.

## Remaining verification

Run the six PostgreSQL tests against the dedicated local database and record output; inspect/verify the exact current pricing/model evidence; verify live Resend and OpenRouter only with operator configuration; capture real browser/mobile results and Lighthouse scores after deployment. Never present mocked HTTP, skipped tests, or source migration head as live integration verification.
