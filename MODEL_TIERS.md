# Model Tiers and Task Capability Evidence

## Catalog as stored

The catalog currently has 21 entries: OpenAI 3, Anthropic 3, Google 4, Mistral 4, DeepSeek 2, and Fireworks 5. `quality_tier` is stored per model, not per task. The current labels are provider-role classifications, not cross-provider benchmark scores or guarantees that a cheaper model preserves a user's quality.

| Provider | Flagship | Mid-tier | Smallest / budget | Limitation |
|---|---|---|---|---|
| OpenAI | `gpt-6.3-astra` | `gpt-6.2-sol` | `gpt-6-luna` | Tier labels use provider model positioning; no workload-specific equivalence benchmark is stored. |
| Anthropic | `claude-opus-5-5` | `claude-sonnet-5-5` | `claude-haiku-5-5` | Pricing page/source version and model IDs need a current exact-ID check; public comparison now names newer model versions. |
| Google | `gemini-4-carbon` | `gemini-3.8-flash`, `gemini-4-neon` | `gemini-3.5-flash-lite` | Official docs describe task roles, but this catalog does not map measured benchmark scores to tiers. |
| Mistral | `mistral-5-flash`, `mistral-large-4-0` | `mistral-small-2603` | `mistral-5-nano` | Exact Large/Small model IDs should be checked against current API identifiers. |
| DeepSeek | Not assigned | `deepseek-flash` | Not assigned | `deepseek-v4-pro` is `unclassified`. Two distinct catalog API IDs are present; no third is invented. Official status/rate evidence for V4 Pro conflicts with the catalog; see `PRICING_SOURCES.md`. |
| Fireworks | `accounts/fireworks/models/nemotron-3-ultra-nvfp4` | `accounts/fireworks/models/gpt-oss-120b`, `accounts/fireworks/models/nemotron-lightning-3p5-30b-a3b`, `accounts/fireworks/models/glm-5p3-flash` | `accounts/fireworks/models/gpt-oss-20b` | Provider pricing/model pages do not establish cross-task quality equivalence. |

## Quality requirement behavior in code

| User requirement | Deterministic filter in `backend/app/services/recommendations.py` | Evidence limitation |
|---|---|---|
| `frontier` (“must stay frontier” in the assignment) | Only `flagship` models continue to task and pricing checks. | A provider-role `flagship` label is not evidence of equivalence to a particular current model. |
| `good_enough` | `flagship` and `mid_tier` continue; `smallest` and `unclassified` are excluded. | “Good enough” is not empirically measured by this code. User testing/evaluations are absent. |
| `cheapest` | All models with compatible task metadata and valid pricing may compete, including `smallest` and `unclassified`. | Lowest calculated price does not establish acceptable quality. The UI must show the limitation. |

This filter is applied consistently across the six supported task types; the implementation does **not** have a separate per-task tier table. That is a gap against the assignment's request for quality tiers per task type. The supported task list is a separate metadata filter; it does not imply measured performance.

## Six task types and present evidence

The catalog task values are `chat`, `classification_extraction`, `summarisation`, `code_generation`, `rag_qa`, and `agentic`. For a given task, `recommend_deterministic` checks whether the exact value appears in a model's `supported_tasks`. Source URLs/date are held in each catalog row and in `backend/app/pricing/capabilities.json`; unknown evidence should remain unknown. The current behavior is:

- **Chat:** a catalog-listed task only when the model row includes `chat`; no chat benchmark score or evaluator dataset is stored.
- **Classification/extraction:** catalog-listed separately from chat; no exact extraction/classification accuracy dataset is stored.
- **Summarisation:** catalog-listed separately; no factuality/recall evaluation is stored.
- **Code generation:** catalog-listed separately; no HumanEval/SWE-bench or other model-specific score is stored in the repo.
- **RAG/Q&A:** catalog-listed separately; no retrieval-grounded answer-quality evaluation is stored.
- **Agentic/multi-step:** catalog-listed separately; no tool-use success or task-completion benchmark is stored.

Official provider documentation cited by current capability records includes:

- OpenAI model pages: [GPT-6 Luna](https://developers.openai.com/api/docs/models/gpt-6-luna); the catalog currently uses provider pricing/model links for other rows and records `verified_on: 2026-12-23`.
- Anthropic model/pricing documentation: [model overview](https://platform.claude.com/docs/en/models/overview) and [pricing](https://platform.claude.com/docs/en/about-claude/pricing).
- Google model/pricing documentation: [Gemini API pricing and model sections](https://ai.google.dev/gemini-api/docs/pricing).
- Mistral model and pricing docs: [models](https://docs.mistral.ai/models/) and [pricing](https://docs.mistral.ai/inference/pricing).
- DeepSeek [model/pricing table](https://api-docs.deepseek.com/quick_start/pricing/), which lists `deepseek-flash` and `deepseek-v4-pro`; the catalog's V4 Pro rate/status needs reconciliation.
- Fireworks [model recommendations](https://docs.fireworks.ai/guides/recommended-models), [model library](https://fireworks.ai/models), and [pricing](https://fireworks.ai/pricing).

## Judgment and missing proof

Current tier placement is explicitly judgment-based on provider role/name/positioning and does not show a reproducible scoring method or external benchmark threshold. Several capability rows cite pricing pages as evidence for supported tasks, which is weaker than model-specific capability documentation. Some task/tier combinations have no source beyond the generic provider page. The repository contains no public benchmark/leaderboard link and date for every individual task-tier placement, no Lecortar evaluation set, no human quality review, and no measured latency/reliability comparisons. Therefore this document is an accurate disclosure of current metadata, **not** a complete evidence-backed tier analysis as requested by the assignment. Resolve model-ID/pricing mismatches, add model-specific task evidence, and either cite appropriate benchmark results or clearly retain unknowns before claiming full compliance. DeepSeek remains at two distinct verified API offerings; do not add an alias as a third.
