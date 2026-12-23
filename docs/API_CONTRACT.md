# API contract

FastAPI/Pydantic v2 owns the contract. Every application endpoint is under `/api/v1`. OpenAPI is exported from the backend and TypeScript types are generated from it; frontend consumers use `frontend/src/lib/api-client.ts`.

## Foundation endpoint

### `GET /api/v1/health`

Returns service liveness and a non-secret database configuration status.

```json
{
  "status": "ok",
  "service": "lecortar-api",
  "database": "configured"
}
```

`database` is `configured` when a PostgreSQL URL is set and `not_configured` otherwise. This liveness route does not claim to prove credentials or database reachability. A later readiness check may perform a bounded connectivity probe.

## Account routes

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/api/v1/auth/register` | Create an individual or business account, ready for immediate sign-in |
| POST | `/api/v1/auth/verify-email` | Deprecated compatibility route; verification is not required |
| POST | `/api/v1/auth/login` | Start a server-side session and set an HttpOnly cookie |
| POST | `/api/v1/auth/logout` | Revoke the current session and clear its cookie |
| GET | `/api/v1/auth/me` | Return the authenticated account projection |
| POST | `/api/v1/auth/forgot-password` | Request password reset with a non-enumerating response |
| POST | `/api/v1/auth/reset-password` | Set a new password and revoke existing sessions |
| GET | `/api/v1/organizations/workspace` | Read the current organization, members, and invitations |
| POST | `/api/v1/organizations/invitations` | Owner/admin creates an expiring email invitation |
| POST | `/api/v1/organizations/invitations/accept` | Accept an invitation from a signed-in account matching the invited email |
| POST | `/api/v1/organizations/invitations/reject` | Decline an invitation as the invited account |
| DELETE | `/api/v1/organizations/invitations/{id}` | Owner/admin revokes a pending invitation |
| PATCH | `/api/v1/organizations/members/{user_id}` | Owner changes an admin/member role |
| DELETE | `/api/v1/organizations/members/{user_id}` | Owner removes a non-owner member |

Authenticated routes derive ownership from the session cookie; clients cannot choose an owner ID. Individual data is scoped to the user. Business data is scoped to the user's organization. Full intake and report creation require sign-in, which is a deliberate deviation from the assignment PDF's no-login requirement. Public report retrieval remains anonymous and uses the report token.

## Workload, estimate, and report routes

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/v1/catalog` | Effective-dated models, rates, pricing provenance, and capabilities |
| GET/POST | `/api/v1/workloads` | List and create saved workloads |
| GET/PUT/DELETE | `/api/v1/workloads/{id}` | Retrieve, replace, and delete workloads |
| POST/GET | `/api/v1/workload-groups` | Create or list saved, ordered workload groups |
| GET/PUT/DELETE | `/api/v1/workload-groups/{group_id}` | Retrieve, replace, and delete a workload group |
| GET/POST | `/api/v1/workload-groups/{group_id}/lines` | List ordered group lines or add a line |
| GET/PUT/DELETE | `/api/v1/workload-groups/{group_id}/lines/{line_id}` | Retrieve, edit, or remove a line owned by a group |
| PUT | `/api/v1/workload-groups/{group_id}/lines/order` | Atomically update line ordering |
| POST | `/api/v1/estimates` | Calculate and persist an estimate from draft inputs |
| GET | `/api/v1/estimates` | List recent estimate snapshots, optionally filtered by workload |
| POST | `/api/v1/workloads/{id}/estimates` | Calculate and persist an estimate for a saved workload |
| GET | `/api/v1/estimates/{id}` | Retrieve an immutable estimate snapshot |
| POST | `/api/v1/intake/parse` | Authenticated natural-language extraction with explicit missing fields and clarification questions |
| POST | `/api/v1/recommendations` | Authenticated deterministic model alternatives and cost estimates |
| POST | `/api/v1/optimizations/simulate` | Authenticated request-time caching, batch, routing, and combined cost simulation |
| GET | `/api/v1/analytics/estimates` | Authenticated dated saved-estimate history; not provider billing data |
| GET | `/api/v1/analytics/dashboard` | Owner-scoped estimate/report distributions and dated daily/weekly/monthly series |
| GET | `/api/v1/public/demo` | Non-persistent, clearly illustrative catalog-backed sample calculation |
| POST | `/api/v1/reports` | Persist a single-workload or saved-group report and issue a public token |
| GET | `/api/v1/public/reports/{token}` | Read-only public report projection |
| POST | `/api/v1/reports/{report_id}/email` | Send a saved report through configured Resend delivery using its management token |

Report creation requires an authenticated session and stores an immutable cost and recommendation snapshot with owner IDs and a separate private lead row. The response returns a one-time management token and an unguessable public URL. The database stores SHA-256 digests of both tokens. Public report responses omit lead information and expire after 30 days. Email delivery requires the management token and uses Resend from the backend. The management token grants email-sending authority for one report and must be kept private by the browser session.

Intake extraction uses strict OpenRouter structured extraction when configured and available. Each populated field must include exact source text evidence. Invalid output and provider failures use the deterministic quantity parser. Unrecognized values remain null and are returned as missing fields with clarification questions. Clients must let users review and correct the draft before requesting recommendations. Recommendation input is validated with the same constraints as workload input before the provider pricing engine estimates it. Unsupported combinations are excluded with their validation reason. Recommendations and ordering are deterministic; the LLM is not asked to rank candidates. `reasoning_mode` indicates whether parsing used OpenRouter or deterministic fallback. Capability records are in `backend/app/pricing/capabilities.json`. Unknown evidence remains explicit and is not presented as verified.

Optimization simulations accept one baseline workload, cache and batch assumptions, and zero or more route allocations. Allocations cannot exceed 100 percent. Unallocated traffic remains on the baseline. The backend uses provider pricing strategies and reports unavailable scenarios when the requested combination is unsupported. Monthly totals are rounded to cents after combining unrounded routed portions. Annual totals equal the displayed monthly total multiplied by 12. Simulations are not persisted and do not route live provider traffic. Unknown task capability means model quality equivalence is not established.

## Contract rules

- Validate all inputs and outputs with typed Pydantic schemas; never silently fill missing workload quantities.
- Return stable error shapes via FastAPI's exception handling, without secrets or SQL details.
- Keep private lead data out of public report responses.
- Include currency, pricing effective date/version, assumptions, and unknown values in estimates. Persist the input workload, exact rate record, catalog/pricing versions, and calculated breakdown with each estimate; retrieval returns this snapshot without recalculation.
- Regenerate OpenAPI and frontend types after schema changes; update consumers and API tests in the same change.
- Configure CORS from explicit environment origins, not wildcard credentials.
