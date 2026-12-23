# Pricing Sources

All figures below are the exact values stored in `backend/app/pricing/catalog.json` at catalog version `lecortar-2026-12-23.5`, captured 2026-12-23. The catalog marks each listed rate `verified_on: 2026-12-23`. Values are USD per 1 million tokens except Google cache storage (USD per 1 million token-hours). This document distinguishes the catalog's recorded evidence from the independent source-page review performed 2026-12-24; a date in JSON is not by itself proof that a page supports every exact model identifier and price.

| Provider | Official URL recorded in catalog |
|---|---|
| OpenAI | [API pricing](https://developers.openai.com/api/docs/pricing) |
| Anthropic | [Claude API pricing](https://platform.claude.com/docs/en/about-claude/pricing) |
| Google | [Gemini API pricing](https://ai.google.dev/gemini-api/docs/pricing) |
| Mistral | [Mistral inference pricing](https://docs.mistral.ai/inference/pricing) |
| DeepSeek | [Models and pricing](https://api-docs.deepseek.com/quick_start/pricing/) |
| Fireworks | [Serverless pricing](https://fireworks.ai/pricing) |

## Exact catalog price records

`cache read` is cached input. A missing field is not priced by this record. Batch values are only the values represented by the selected catalog strategy; no discount is inferred for an unlisted combination.

| Provider / model | Version; effective interval | Input / output | Cache read | Cache writes | Batch pricing | Catalog checked |
|---|---|---|---|---|---|---|
| OpenAI `gpt-6-luna` | `openai-gpt-6-luna-2026-12`; 2026-12-20 onward | $0.10 / $0.50 | $0.01 | 30m $0.125; 12h $0.25 | input $0.05; output $0.25; cached input $0.005; batch writes 30m $0.0625 / 12h $0.125 | 2026-12-23 |
| OpenAI `gpt-6.3-astra` | `openai-gpt-6.3-astra-2026-12`; 2026-12-23 onward | $8 / $40 | $0.40 | 30m $10; 12h $20 | input $4; output $20; cached input $0.20 | 2026-12-23 |
| OpenAI `gpt-6.2-sol` | `openai-gpt-6.2-sol-2026-12`; 2026-12-23 onward | $2 / $10 | $0.10 | 30m $2.50; 12h $5 | input $1; output $5; cached input $0.05 | 2026-12-23 |
| Anthropic `claude-haiku-5-5` | `anthropic-haiku-5-5-2026-12`; 2026-12-20 onward | $0.10 / $0.50 | $0.01 | 5m $0.125; 1h $0.20 | 50% multiplier | 2026-12-23 |
| Anthropic `claude-opus-5-5` | `anthropic-claude-opus-5-5-2026-12`; 2026-12-23 onward | $4 / $20 | $0.20 | 5m $5; 1h $8 | 50% multiplier | 2026-12-23 |
| Anthropic `claude-sonnet-5-5` | `anthropic-claude-sonnet-5-5-2026-12`; 2026-12-23 onward | $2 / $10 | $0.10 | 5m $2.50; 1h $4 | 50% multiplier | 2026-12-23 |
| Google `gemini-3.8-flash` | `google-gemini-3.8-flash-2026`; 2026-12-20 through 2026-12-31 | $0.75 / $3.75 | $0.075 | Not recorded | 50% multiplier; storage $0.50 / million token-hours | 2026-12-23 |
| Google `gemini-3.8-flash` | `google-gemini-3.8-flash-2027`; 2027-01-01 onward | $1.50 / $7.50 | $0.15 | Not recorded | 50% multiplier; storage $1 / million token-hours | 2026-12-23 |
| Google `gemini-4-carbon` | `google-gemini-4-carbon-2026-12`; 2026-12-23 onward | $4 / $20 | $0.20 | Not recorded | 50% multiplier | 2026-12-23 |
| Google `gemini-4-neon` | `google-gemini-4-neon-2026-12`; 2026-12-23 onward | $3 / $15 | $0.15 | Not recorded | 50% multiplier | 2026-12-23 |
| Google `gemini-3.5-flash-lite` | `google-gemini-3.5-flash-lite-2026-12`; 2026-12-23 onward | $0.30 / $2.50 | $0.03 | Not recorded | 50% multiplier; storage $1 / million token-hours | 2026-12-23 |
| Mistral `mistral-5-flash` | `mistral-5-flash-2026-12`; 2026-12-20 onward | $0.21 / $0.60 | $0.025 | Not recorded | 50% multiplier | 2026-12-23 |
| Mistral `mistral-5-nano` | `mistral-mistral-5-nano-2026-12`; 2026-12-23 onward | $0.105 / $0.30 | $0.0125 | Not recorded | Not configured | 2026-12-23 |
| Mistral `mistral-large-4-0` | `mistral-mistral-large-4-0-2026-12`; 2026-12-23 onward | $0.70 / $2.10 | $0.07 | Not recorded | Not configured | 2026-12-23 |
| Mistral `mistral-small-2603` | `mistral-mistral-small-2603-2026-12`; 2026-12-23 onward | $0.15 / $0.60 | Not recorded | Not recorded | Not configured | 2026-12-23 |
| DeepSeek `deepseek-flash` | `deepseek-v4.1-flash-2026-12`; 2026-12-20 onward | peak $0.30 / $1.20; off-peak $0.15 / $0.60 | peak $0.006; off-peak $0.003 | Not recorded | Not configured | 2026-12-23 |
| DeepSeek `deepseek-v4-pro` | `deepseek-deepseek-v4-pro-2026-12`; 2026-12-23 onward | catalog: peak $0.30 / $1.20; off-peak $0.15 / $0.60 | peak $0.006; off-peak $0.003 | Not recorded | Not configured | 2026-12-23 |
| Fireworks `accounts/fireworks/models/gpt-oss-120b` | `fireworks-gpt-oss-120b-2026-12`; 2026-12-20 onward | $0.15 / $0.60 | $0.015 | No write fee/rate recorded | Not configured | 2026-12-23 |
| Fireworks `accounts/fireworks/models/gpt-oss-20b` | `fireworks-gpt-oss-20b-2026-12`; 2026-12-23 onward | $0.50 / $0.50 | Not recorded | No write fee/rate recorded | Not configured | 2026-12-23 |
| Fireworks `accounts/fireworks/models/nemotron-lightning-3p5-30b-a3b` | `fireworks-nemotron-lightning-3p5-30b-a3b-2026-12`; 2026-12-23 onward | $0.05 / $0.20 | $0.01 | No write fee/rate recorded | Not configured | 2026-12-23 |
| Fireworks `accounts/fireworks/models/glm-5p3-flash` | `fireworks-glm-5p3-flash-2026-12`; 2026-12-23 onward | $0.15 / $0.50 | $0.03 | No write fee/rate recorded | Not configured | 2026-12-23 |
| Fireworks `accounts/fireworks/models/nemotron-3-ultra-nvfp4` | `fireworks-nemotron-3-ultra-nvfp4-2026-12`; 2026-12-23 onward | $0.60 / $2.40 | $0.12 | No write fee/rate recorded | Not configured | 2026-12-23 |

## Evidence gaps found during this audit

- **DeepSeek V4 Pro:** the current catalog assigns Flash rates to `deepseek-v4-pro` and its `availability_note` says it is routed to Flash. The official DeepSeek pricing page currently lists `deepseek-v4-pro` separately at peak $1.32 input, $0.044 cached input, and $3.96 output; off-peak $0.66, $0.022, and $1.98 respectively. The catalog's documented $0.30/$0.006/$1.20 peak and $0.15/$0.003/$0.60 off-peak figures therefore conflict with the current official table. The code/data needs a separate pricing review before these rates can be called verified. This docs-only audit does not change pricing code.
- **Google evidence:** the source is a broad official pricing page, which now redirects to AI Studio pricing. Exact current model pages exist for Gemini 3.8 Flash, Gemini 4 Carbon/Neon and Gemini 3.5 Flash-Lite, but the documentation needs to cite model-specific anchors and revalidate each effective date and cache/storage/batch interaction.
- **Anthropic and Mistral model identifiers:** provider pricing pages are official, but the catalog's exact Opus/Sonnet `5-5`, Mistral Large `4-0`, and Mistral Small `2603` IDs must be reconciled with current provider model IDs and dates. Provider-wide pricing URLs alone do not establish that the engine's exact ID is accepted.
- Some records have no cache write rates or batch rates. The engine should keep those combinations unsupported; no missing rates are inferred in this document.
- Catalog rows mark `verified_on: 2026-12-23`, but this audit is not a line-by-line invoice check and does not certify every recorded value. Reconfirm links and exact pages immediately before submission.

DeepSeek remains limited to two distinct verified API offerings in the catalog. The legacy Flash name is an alias for the current Flash serving version, not a third model. `docs/PRICING_RESEARCH.md` is an older six-model working note and is not a replacement for this root-level inventory.
