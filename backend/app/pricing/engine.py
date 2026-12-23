from contextvars import ContextVar
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from app.schemas.workload import WorkloadInput

MILLION = Decimal(1_000_000)
CENT = Decimal("0.0001")
_LINE_PRECISION: ContextVar[Decimal] = ContextVar("pricing_line_precision", default=CENT)
_TRAFFIC_SHARE: ContextVar[Decimal] = ContextVar("pricing_traffic_share", default=Decimal(1))


def amount(tokens: Decimal | int, rate: Any) -> Decimal:
    return (Decimal(tokens) * Decimal(str(rate)) / MILLION).quantize(
        _LINE_PRECISION.get(), rounding=ROUND_HALF_UP
    )


def _line(name: str, tokens: Decimal | int, rate: Any, unit: str = "USD per 1M tokens"):
    value = Decimal(tokens)
    return {
        "component": name,
        "monthly_cost_usd": amount(value, rate),
        "unit": unit,
        "rate_per_million_usd": Decimal(str(rate)),
    }


def _totals(lines: list[dict[str, Any]], w: WorkloadInput, version: str) -> dict[str, Any]:
    monthly = sum((line["monthly_cost_usd"] for line in lines), Decimal(0)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    assumptions = [
        f"{w.monthly_requests:,} requests per month; usage repeats unchanged for 12 months.",
        "Token quantities are average per request; no provider calls are executed.",
        f"Batch applies to {w.batch_request_percentage}% of requests where supported.",
    ]
    if w.provider_id == "deepseek":
        assumptions.append(
            f"Peak pricing applies to {w.peak_request_percentage}% of monthly token usage."
        )
    if w.provider_id == "anthropic":
        assumptions.append(
            "Uses the <=100,000-token prompt tier; mixed prompt-size tiers are not modeled."
        )
    if w.provider_id == "openai":
        assumptions.append(
            "Uses the <=272,000-token prompt tier; mixed prompt-size tiers are not modeled."
        )
    return {
        "currency": "USD",
        "monthly_total_usd": monthly,
        "annual_total_usd": (monthly * 12).quantize(CENT),
        "breakdown": lines,
        "assumptions": assumptions,
        "pricing_version": version,
    }


def _usage(w: WorkloadInput):
    requests = Decimal(w.monthly_requests) * _TRAFFIC_SHARE.get()
    batch = w.batch_request_percentage / 100
    cached = Decimal(w.cached_input_tokens_per_request) * requests
    writes = Decimal(w.cache_write_tokens_per_request) * requests
    plain = Decimal(w.avg_input_tokens) * requests - cached - writes
    output = Decimal(w.avg_output_tokens) * requests
    return plain, cached, writes, output, batch


class OpenAIStrategy:
    def calculate(self, p: dict[str, Any], w: WorkloadInput):
        plain, cached, writes, out, batch = _usage(w)
        if w.avg_input_tokens > 272_000:
            raise ValueError(
                "OpenAI long-context tier pricing is not included in this catalog version"
            )
        lines = []
        for label, tokens, rate, batch_rate in (
            ("Input", plain, p["input"], p["batch_input"]),
            ("Cached input", cached, p["cached_input"], p["batch_cached_input"]),
            ("Output", out, p["output"], p["batch_output"]),
        ):
            if tokens:
                lines.append(_line(label, tokens * (1 - batch), rate))
                if batch:
                    lines.append(_line("Batch " + label.lower(), tokens * batch, batch_rate))
        if writes:
            key = "cache_write_" + str(w.cache_write_ttl)
            if key not in p:
                raise ValueError(f"Unsupported OpenAI cache write TTL: {w.cache_write_ttl}")
            batch_key = "batch_" + key
            if batch_key not in p and batch:
                raise ValueError("OpenAI batch cache writes are not priced by the catalog")
            lines.append(_line("Cache write", writes * (1 - batch), p[key]))
            if batch:
                lines.append(_line("Batch cache write", writes * batch, p[batch_key]))
        return _totals(lines, w, p["version"])


class AnthropicStrategy:
    def calculate(self, p, w):
        plain, cached, writes, out, batch = _usage(w)
        if w.avg_input_tokens > 100_000:
            raise ValueError(
                "Anthropic long-context tier pricing is not included in this catalog version"
            )
        lines = []
        multiplier = Decimal(str(p["batch_multiplier"]))

        def add(name, tokens, rate):
            if tokens:
                lines.extend(
                    [
                        _line(name + " standard", tokens * (1 - batch), rate),
                        _line(name + " batch", tokens * batch, Decimal(str(rate)) * multiplier),
                    ]
                    if batch
                    else [_line(name, tokens, rate)]
                )

        add("Input", plain, p["input"])
        add("Cached input", cached, p["cached_input"])
        add("Output", out, p["output"])
        if writes:
            key = "cache_write_" + str(w.cache_write_ttl)
            if key not in p:
                raise ValueError(f"Unsupported Anthropic cache write TTL: {w.cache_write_ttl}")
            if batch:
                lines.append(_line("Cache write standard", writes * (1 - batch), p[key]))
                lines.append(
                    _line(
                        "Cache write batch",
                        writes * batch,
                        Decimal(str(p[key])) * multiplier,
                    )
                )
            else:
                add("Cache write", writes, p[key])
        return _totals(lines, w, p["version"])


class GoogleStrategy:
    def calculate(self, p, w):
        plain, cached, writes, out, batch = _usage(w)
        if writes and batch:
            raise ValueError("Google cache-write and batch stacking is not modeled")
        lines = []
        mult = Decimal(str(p["batch_multiplier"]))
        for label, tokens, rate in (
            ("Input", plain, p["input"]),
            ("Cached input", cached, p["cached_input"]),
            ("Output", out, p["output"]),
        ):
            if tokens:
                lines.append(_line(label + " standard", tokens * (1 - batch), rate))
                if batch:
                    lines.append(_line(label + " batch", tokens * batch, Decimal(str(rate)) * mult))
        if writes:
            if w.average_cache_storage_hours is None:
                raise ValueError("average_cache_storage_hours is required for Google cache storage")
            lines.append(_line("Cache write input", writes, p["input"]))
            storage_rate = Decimal(str(p["cache_storage_per_million_token_hour"]))
            lines.append(
                _line(
                    "Cache storage",
                    writes * w.average_cache_storage_hours,
                    storage_rate,
                    "USD per 1M token-hours",
                )
            )
        return _totals(lines, w, p["version"])


class MistralStrategy:
    def calculate(self, p, w):
        plain, cached, writes, out, batch = _usage(w)
        lines = []
        if writes:
            raise ValueError("Mistral cache writes are unsupported")
        if cached and p.get("cached_input") is None:
            raise ValueError("Mistral cached-input pricing is not documented for this model")
        if batch and p.get("batch_multiplier") is None:
            raise ValueError("Mistral batch pricing is not documented for this model")
        if batch and cached:
            raise ValueError("Mistral batch and cached-input stacking is not documented")
        rate_lines = [("Input", plain, p["input"]), ("Output", out, p["output"])]
        if cached:
            rate_lines.append(("Cached input", cached, p["cached_input"]))
        for label, tokens, rate in rate_lines:
            if tokens:
                eligible = tokens * batch
                lines.append(_line(label + " standard", tokens - eligible, rate))
                if eligible:
                    lines.append(
                        _line(
                            label + " batch",
                            eligible,
                            Decimal(str(rate)) * Decimal(str(p["batch_multiplier"])),
                        )
                    )
        return _totals(lines, w, p["version"])


class DeepSeekStrategy:
    def calculate(self, p, w):
        plain, cached, writes, out, batch = _usage(w)
        lines = []
        if batch:
            raise ValueError("DeepSeek batch pricing is unavailable in the catalog")
        if writes:
            raise ValueError("DeepSeek cache writes are unsupported; cache is provider-managed")
        if w.peak_request_percentage is None:
            raise ValueError("peak_request_percentage is required for DeepSeek pricing")
        peak = w.peak_request_percentage / 100
        for label, tokens, key in (
            ("input", plain, "input"),
            ("cached input", cached, "cached_input"),
            ("output", out, "output"),
        ):
            if tokens:
                lines.append(_line("Peak " + label, tokens * peak, p["peak_" + key]))
                lines.append(_line("Off-peak " + label, tokens * (1 - peak), p["offpeak_" + key]))
        return _totals(lines, w, p["version"])


class FireworksStrategy:
    def calculate(self, p, w):
        plain, cached, writes, out, batch = _usage(w)
        lines = []
        if writes:
            raise ValueError("Fireworks cache writes are unsupported")
        if batch:
            raise ValueError("Fireworks batch pricing is unavailable in the verified catalog")
        rate_lines = [("Input", plain, p["input"]), ("Output", out, p["output"])]
        if cached:
            if p.get("cached_input") is None:
                raise ValueError("Fireworks cached-input pricing is not documented for this model")
            rate_lines.append(("Cached input", cached, p["cached_input"]))
        for label, tokens, rate in rate_lines:
            if tokens:
                lines.append(_line(label, tokens, rate))
        return _totals(lines, w, p["version"])


STRATEGIES = {
    "openai": OpenAIStrategy(),
    "anthropic": AnthropicStrategy(),
    "google": GoogleStrategy(),
    "mistral": MistralStrategy(),
    "deepseek": DeepSeekStrategy(),
    "fireworks": FireworksStrategy(),
}


def calculate(
    model: dict[str, Any],
    price: dict[str, Any],
    workload: WorkloadInput,
    *,
    traffic_share: Decimal = Decimal(1),
    line_precision: Decimal = CENT,
) -> dict[str, Any]:
    strategy = STRATEGIES.get(workload.provider_id)
    if strategy is None:
        raise ValueError(f"No pricing strategy for provider {workload.provider_id}")
    if workload.avg_input_tokens > model["context_limit"]:
        raise ValueError("Average input tokens exceed the model context limit")
    if traffic_share < 0 or traffic_share > 1:
        raise ValueError("traffic_share must be between 0 and 1")
    share_token = _TRAFFIC_SHARE.set(traffic_share)
    precision_token = _LINE_PRECISION.set(line_precision)
    try:
        return strategy.calculate(price, workload)
    finally:
        _TRAFFIC_SHARE.reset(share_token)
        _LINE_PRECISION.reset(precision_token)
