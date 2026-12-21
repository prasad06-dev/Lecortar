import json
from typing import Any

SYSTEM_PROMPT = """You rank a fixed set of AI model candidates for a workload cost analysis tool.
Use only the supplied workload and candidate metadata. Do not invent or assert model abilities,
quality, latency, reliability, benchmark results, prices, or provider behavior. The catalog has no
verified task-capability evidence. Return every supplied candidate ID exactly once, ordered by
your recommendation, as JSON matching the required schema. Prefer clear fit to the workload and
transparent cost trade-offs using only the supplied facts. The backend calculates all costs."""


def build_messages(
    workload: dict[str, Any], candidates: list[dict[str, Any]]
) -> list[dict[str, str]]:
    safe_workload = {
        key: workload.get(key)
        for key in (
            "workload_type",
            "monthly_requests",
            "avg_input_tokens",
            "avg_output_tokens",
            "cached_input_tokens_per_request",
            "cache_write_tokens_per_request",
            "batch_request_percentage",
            "peak_request_percentage",
            "average_cache_storage_hours",
        )
    }
    content = {
        "workload": safe_workload,
        "task_capability_evidence": "unavailable in the verified catalog",
        "candidates": candidates,
    }
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": "Rank all candidates using only these supplied facts:\n"
            + json.dumps(content, separators=(",", ":"), sort_keys=True),
        },
    ]
