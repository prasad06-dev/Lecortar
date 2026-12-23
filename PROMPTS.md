# Prompts and Structured Output

This document records the prompts and backend validation used by the current application. Code remains authoritative; update this file in the same change whenever an active prompt or response schema changes.

## Active OpenRouter workload extraction

Implementation: `backend/app/services/intake.py`, `parse_description_with_llm`. The user message is the workload description. The exact system instruction is:

> Extract only workload values explicitly stated in the user's description. Do not infer, calculate, normalize from context, or fill missing values. For every non-null value include a short exact evidence quote copied from the description in evidence under the same field name. Return null when ambiguous. Allowed workload_type values are conversational, embeddings, summarization, classification, and translation.

The response is validated by strict Pydantic model `IntakeExtractionResponse` in `backend/app/llm/schemas.py`. Extra keys are forbidden. Its JSON object has this shape (nullable values may be `null`; `evidence` defaults to an empty object):

```json
{
  "application_purpose": null,
  "workload_type": null,
  "monthly_requests": null,
  "avg_input_tokens": null,
  "avg_output_tokens": null,
  "cached_input_tokens_per_request": null,
  "cache_write_tokens_per_request": null,
  "cache_write_ttl": null,
  "batch_request_percentage": null,
  "peak_request_percentage": null,
  "average_cache_storage_hours": null,
  "evidence": {}
}
```

All fields are optional/null-capable. `monthly_requests` must be an integer from 1 to 1,000,000,000; token fields must be integers from 0 to 10,000,000; percentages must be decimals from 0 to 100; storage hours must be a decimal from 0 to 744. `workload_type` is limited to the five listed values; TTL is limited to `5m`, `30m`, `1h`, or `12h`. `application_purpose` and evidence values are strings.

The backend additionally requires a non-empty exact quote for each returned field, rejects evidence for absent fields, and validates the TTL allowlist. Invalid output and supported provider failures fall back to deterministic quantity parsing. The user reviews and edits the draft before requesting a calculation. The extraction schema is single-workload; it does not extract the assignment's six task types or a multi-line workload group. That remains a documented assignment gap.

The prompt is intentionally narrow: evidence quotes make each extracted value reviewable, while nulls preserve ambiguity for manual completion. Strict bounds and an explicit workload-type allowlist keep malformed or invented values from reaching pricing. A preserved early prompt/input pair was not found, so this file does not invent a failed-example history. The ranking prompt below was explored in the codebase but is retired from the active path because the assignment requires deterministic recommendations.

## Recommendation policy

Model recommendations and ordering are deterministic backend behavior. The active path is in `backend/app/services/recommendations.py`; it filters and calculates with catalog and pricing rules. It does not ask the LLM to rank candidates. This follows the assignment requirement that model recommendations use deterministic code.

An older ranking prompt remains in `backend/app/llm/prompts.py`, but is not used by the active recommendation path. For completeness, its exact system instruction is:

> You rank a fixed set of AI model candidates for a workload cost analysis tool. Use only the supplied workload and candidate metadata. Do not invent or assert model abilities, quality, latency, reliability, benchmark results, prices, or provider behavior. The catalog has no verified task-capability evidence. Return every supplied candidate ID exactly once, ordered by your recommendation, as JSON matching the required schema. Prefer clear fit to the workload and transparent cost trade-offs using only the supplied facts. The backend calculates all costs.

Its response model, `RankingResponse`, is strict and accepts only:

```json
{"ranked_model_ids": ["candidate-id"]}
```

The list must contain 1–50 unique strings. This legacy prompt and schema must not be represented as an active production ranking feature.

## Provenance and limitations

The extraction response includes exact evidence quotes and a parser mode. The UI exposes editable values. There is no durable field-by-field record that distinguishes later user-confirmed values from original extraction, and no LLM output currently creates workload lines. Do not claim either behavior is implemented.
