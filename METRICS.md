# Product Metrics

**These are proposed definitions and decision thresholds, not measured results.** There is no deployed product event dataset in the repository. This is an infrequently used lead-generation and cost-review tool; daily active users would not describe its value.

## North Star

**Monthly useful completed audits**: the number of distinct authenticated workspaces in a 30-day period that complete a valid workload comparison, view the result, and either save a report or explicitly mark the result useful. Count one audit per workspace/report snapshot, not every page view. This measures delivered analysis value while keeping an auditable link to a result; it does not equate modeled savings with realized savings or a sales lead with a customer. Public-demo visits should be a separate funnel and not counted as completed private audits.

## Three input metrics

1. **Audit completion rate:** valid result views divided by started intake sessions, segmented by individual/business and whether input began with prose or manual fields. This exposes sign-in and form friction.
2. **Report-save/share rate:** saved report snapshots or user-initiated public-link shares divided by valid result views. Do not infer that a link was actually opened by someone else.
3. **Actionable opportunity rate:** reports with a positive, supported optimization scenario divided by completed reports. Preserve separate cohorts for savings above $1,000/month and below $50/month; never optimize the metric by manufacturing savings or hiding unsupported combinations.

## First instrumentation

Instrument privacy-safe events for landing view, demo view, register/login completion, intake start, parse mode (LLM or deterministic, without prompt content), validation failure category, result view, report save, public-link open, price-drop opt-in, and consultation CTA click. Store timestamp, coarse source/campaign, workload count, and status; omit raw prompts, email, company, tokens, and secrets. Join through an internal account/report identifier with access control and a documented retention policy. Add backend latency/error rate, LLM budget rejection/timeout rate, rate-limit outcome, email provider outcome, and public-report expiry metrics. Do not log bearer tokens, management tokens, or raw IP addresses. Ensure analytics follows privacy and consent obligations before enabling event collection.

## Direction-change threshold

Proposed test after at least 100 completed audits across at least four weeks: if fewer than 10% of results contain a supported positive opportunity, and fewer than 5% of completed audits produce an explicit price-drop signup or consultation intent, interview users and consider changing from broad model comparison toward price-change monitoring, workload-specific consulting, or a narrower segment. This is a decision threshold to test, not a result. Do not use this sample threshold before the minimum observation period, and do not treat authentication-gated completion as representative of anonymous visitors. Current owner-scoped analytics counts saved estimates/reports only; it is not a complete product-event or provider-billing system.
