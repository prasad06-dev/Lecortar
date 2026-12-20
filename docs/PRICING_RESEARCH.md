# Day 2 pricing catalog research

Catalog snapshot: `lecortar-2026-12-20.1`, captured 2026-12-20. Prices are USD per million tokens unless the source and catalog specify token-hours. The catalog is bundled in `backend/app/pricing/catalog.json`; it does not call provider APIs at runtime. Check the linked official pricing pages before refreshing it. Every changed rate must receive a new price version and effective interval. Existing estimates retain a complete rate and result snapshot.

| Provider/model | Official pricing source | Catalog dimensions and limits |
|---|---|---|
| OpenAI GPT-6 Luna | [OpenAI API pricing](https://developers.openai.com/api/docs/pricing) | Standard and batch input/output, cached input, 5m/1h cache writes. Batch traffic is split from standard traffic. |
| Anthropic Claude Haiku 5.5 | [Anthropic API pricing](https://platform.claude.com/docs/en/about-claude/pricing) | Input/output, cached input, TTL cache writes and 50% batch multiplier. Long-context tier differences are not modeled in this snapshot; requests with a pricing-sensitive context tier require future explicit tier support. Batch/cache-write stacking is rejected. |
| Google Gemini 3.8 Flash | [Gemini API pricing](https://ai.google.dev/gemini-api/docs/pricing) | Input/output, cached input, cache storage per million token-hours, batch multiplier. Current record ends 2026-12-31; published next record begins 2027-01-01. |
| Mistral 5 Flash | [Mistral pricing](https://docs.mistral.ai/inference/pricing?currency=usd) | Input/output, cached input, 50% batch multiplier. Cache-write pricing is unavailable; cached-input plus batch stacking is rejected. |
| DeepSeek V4.1 Flash (`deepseek-flash`) | [DeepSeek pricing](https://api-docs.deepseek.com/quick_start/pricing/) | Peak/off-peak input, cache-hit input, output. Peak request percentage is required; cache is automatic and cache writes are not modeled. |
| Fireworks hosted OpenAI gpt-oss-120b | [Fireworks pricing](https://fireworks.ai/pricing); [OpenAI gpt-oss model information](https://openai.com/index/introducing-gpt-oss/) | Input/output and cached input. Cache writes and batch pricing are not listed in the selected catalog record. |

Provider model labels, rates, and availability can change. The source page is the authority; the bundled catalog is a dated snapshot, not a live statement. The model identifiers and supported dimensions should be revalidated during each catalog refresh. This initial slice deliberately omits volume discounts, taxes, currency conversion, context-tier mix, account-specific negotiated prices, and provider fees beyond listed token/cache-storage rates.
