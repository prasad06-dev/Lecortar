# Architecture

## System diagram and data flow

```mermaid
flowchart TD
  Visitor[Public landing and illustrative demo] --> Auth[Register / sign in]
  Auth --> Intake[Plain-English description or manual workload lines]
  Intake --> Parse[OpenRouter structured extraction when enabled]
  Parse --> Review[Schema validation, deterministic fallback, user review/edit]
  Review --> Group[Ordered persisted workload group]
  Group --> Recommend[Deterministic task / quality eligibility and top-three ranking]
  Recommend --> Price[Provider-specific Decimal pricing and optimization]
  Price --> Report[Authenticated report snapshot and separate private lead row]
  Report --> Public[Anonymous token-scoped report, OG image and X card]
  Price --> Analytics[Owner-scoped dated snapshot analytics]
  Parse --> Budget[Atomic shared UTC-day LLM reservation and IP controls]
  Budget --> Parse
  Report --> Email[Resend transactional report link]
  Auth --> DB[(PostgreSQL via SQLAlchemy / Alembic)]
  Group --> DB
  Report --> DB
  Budget --> DB
```

The visitor can see the public landing page and illustrative sample without signing in. The complete analysis is currently behind mandatory sign-in. After authentication, the browser submits a description or workload lines to FastAPI. Intake uses OpenRouter only when enabled and safely configured; each extracted field must be a strict schema value with matching source-text evidence. Failed, timed-out, malformed, or unavailable LLM parsing returns the deterministic/manual path. The user reviews and edits data before requesting recommendations. Workload lines are persisted in order. Python filters the catalog by task, quality requirement, pricing support, and workload assumptions; it ranks by calculated cost. Provider strategies price standard/cache/batch/routing interactions. A report copies the complete input and calculated result into an immutable snapshot and stores lead details separately. Public retrieval returns only the public projection using the report token.

## Stack choice

- **Next.js App Router, React, TypeScript:** one typed client and route tree for landing, account, intake, results, analytics, team, and public reports. TypeScript contracts are generated from FastAPI OpenAPI.
- **FastAPI and Pydantic v2:** explicit request/response validation, generated OpenAPI, dependency-based session ownership, and testable services.
- **SQLAlchemy 2 and Alembic:** explicit transactions, additive schema evolution, and database-backed state needed by report snapshots, organizations, invitation tokens, rate windows, and LLM reservations.
- **PostgreSQL:** shared durable concurrency state for multiple backend workers. SQLite is used in quick unit/API fixtures, not as proof of PostgreSQL concurrency.
- **Recharts:** existing chart dependency renders API-backed estimate snapshots and comparisons; the app labels estimates separately from actual provider billing.

## Identity, privacy, and the assignment deviation

The assignment says no login is required and that email is asked for only after results are shown. Lecortar deliberately keeps mandatory sign-in for full intake, saved workloads, recommendations/optimization, private analytics, and report creation. This is a material product/security decision to make ownership and private account/organization data enforceable; it does **not** satisfy the no-login MVP requirement. Public landing, illustrative sample, and token-based public reports remain anonymous. Individual rows are owner-scoped; business data is organization-scoped through membership. Sessions are opaque random values, stored by digest, HttpOnly, same-site, and Secure in production. Public report tokens are also random and stored as hashes. Private leads are stored separately and omitted from public report schemas.

Email verification is not required for any account or invitation action. Existing nullable `email_verified_at` values are preserved; no synthetic timestamps are generated. Resend remains for password reset, invitation, and report delivery.

## LLM cost and latency controls

LLM use is restricted to optional intake parsing; it does not calculate costs or rank candidates. A bounded request contains a description length cap, configured output token limit, HTTP timeout, strict schema and a reserved maximum request cost. A durable atomic reservation prevents the shared UTC-day spending ceiling from being exceeded across workers; actual provider usage reconciles the reservation. Definite rejection releases it, uncertain outcomes keep it reserved. Provider/model pricing that cannot be verified fails closed; deterministic/manual parsing remains available when LLM parsing is disabled. IP rate limits use atomic database operations and HMAC-protected IP identifiers. Expired windows are removed with a bounded maintenance command. Normal tests mock the HTTP adapter; this does not establish live provider delivery.

## What would change at 10,000 reports/day

Ten thousand reports/day averages about 0.116 reports/second; even a 10× burst is about 1.16/second. That average alone is not a capacity guarantee. First measure p95 API/database latency and peak concurrency with load tests, then size Render workers and PostgreSQL connections based on measured behavior. Keep expensive LLM parsing optional and bounded: at a $5/day ceiling, 10,000 maximum-priced calls could average no more than $0.0005 each, so many workloads must use deterministic/manual fallback or the budget would reject requests. Do not silently raise the cap.

For sustained growth, queue transactional email and other noninteractive work, use a managed connection pooler, add indexes from measured query plans, partition or archive old rate windows and analytics snapshots, and keep immutable report reads on a read replica if consistency needs permit. Protect the one-row daily budget transaction from long locks by keeping reservation transactions short. Add request tracing without logging prompt content or secrets, per-endpoint SLOs, rate-limit and budget saturation alerts, backup/restore drills, and concurrent PostgreSQL load tests. If the single shared budget row becomes a bottleneck, preserve an atomic global ceiling with a carefully designed reservation allocator; do not replace it with independent worker counters.

## External and migration evidence

OpenRouter and Resend calls are backend-only. Mocked tests cover request construction and failure handling; live credentials and delivery remain unverified. The source migration graph reports `20261226_0007` as head, but the migration has not been applied to the dedicated PostgreSQL test database in the last documented environment. No production deployment is recorded.
