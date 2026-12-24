import re
from decimal import Decimal

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.llm.client import OpenRouterClient, OpenRouterError
from app.llm.config import openrouter_config
from app.llm.schemas import IntakeExtractionResponse
from app.schemas.intake import IntakeDraft, IntakeParseResponse
from app.services.abuse_controls import (
    reconcile_llm_budget,
    release_llm_reservation,
    reserve_llm_budget,
)

_NUMBER = r"([\d,]+(?:\.\d+)?)\s*([kKmMbB]?)"


def _quantity(pattern: str, description: str) -> int | None:
    match = re.search(pattern.format(number=_NUMBER), description, re.IGNORECASE)
    if not match:
        return None
    raw, suffix = match.groups()
    multiplier = {"k": 1_000, "m": 1_000_000, "b": 1_000_000_000}.get(suffix.lower(), 1)
    value = Decimal(raw.replace(",", "")) * multiplier
    if value != value.to_integral_value():
        return None
    return int(value)


def _percentage(pattern: str, description: str) -> Decimal | None:
    match = re.search(pattern, description, re.IGNORECASE)
    return Decimal(match.group(1)) if match else None


def parse_description(description: str) -> IntakeParseResponse:
    monthly = _quantity(
        r"{number}\s*(?:requests?|reqs?)(?:\s+per\s+month|\s*/\s*month|\s+monthly)?", description
    )
    input_tokens = _quantity(
        r"{number}\s*(?:input|prompt)(?:\s+tokens?)?(?:\s+per\s+request)?", description
    )
    output_tokens = _quantity(
        r"{number}\s*(?:output|completion)(?:\s+tokens?)?(?:\s+per\s+request)?", description
    )
    batch = _percentage(r"([\d.]+)\s*%\s*(?:of\s+)?(?:requests?\s+)?(?:in\s+)?batch", description)
    peak = _percentage(r"([\d.]+)\s*%\s*(?:of\s+)?(?:requests?\s+)?(?:at\s+)?peak", description)
    purpose_match = re.search(
        r"(?:for|use case(?:\s+is)?|application purpose(?:\s+is)?)\s*[:]?\s*"
        r"(?:(?:a|an)\s+)?([^.;,\n]{3,100})",
        description,
        re.I,
    ) or re.search(
        r"(?:building|developing|creating)\s+(?:a|an)\s+([^.;,\n]{3,100})",
        description,
        re.I,
    )
    purpose = purpose_match.group(1).strip() if purpose_match else None
    workload_type = next(
        (
            label
            for label, pattern in (
                ("conversational", r"\b(?:chatbot|chat assistant|conversational)\b"),
                ("embeddings", r"\bembeddings?\b"),
                ("summarization", r"\bsummar(?:y|ization|isation)\b"),
                ("classification", r"\bclassification\b"),
                ("translation", r"\btranslation\b"),
            )
            if re.search(pattern, description, re.I)
        ),
        None,
    )
    cached_tokens = _quantity(
        r"{number}\s*(?:cached|cache hit)(?:\s+input)?\s+tokens?(?:\s+per\s+request)?",
        description,
    )
    cache_write_tokens = _quantity(
        r"{number}\s*cache[- ]write\s+tokens?(?:\s+per\s+request)?", description
    )
    ttl_match = re.search(
        r"(?:cache\s+)?(?:write\s+)?ttl\s*(?:of|is|:)?\s*(5m|30m|1h|12h)",
        description,
        re.I,
    )
    storage_hours = _quantity(
        r"{number}\s*(?:hours?|hrs?)\s+(?:of\s+)?(?:average\s+)?cache storage",
        description,
    )
    storage_hours = storage_hours or _quantity(
        r"cache storage for\s*{number}\s*(?:hours?|hrs?)", description
    )
    validation_issues = []
    for field, value, minimum, maximum in (
        ("monthly_requests", monthly, 1, 1_000_000_000),
        ("avg_input_tokens", input_tokens, 0, 10_000_000),
        ("avg_output_tokens", output_tokens, 0, 10_000_000),
    ):
        if value is not None and not minimum <= value <= maximum:
            validation_issues.append(
                f"{field} value {value:,} is outside the supported range "
                f"{minimum:,} to {maximum:,}. Enter a corrected value."
            )
            if field == "monthly_requests":
                monthly = None
            elif field == "avg_input_tokens":
                input_tokens = None
            else:
                output_tokens = None
    if batch is not None and not Decimal(0) <= batch <= Decimal(100):
        validation_issues.append("batch_request_percentage must be between 0 and 100.")
        batch = None
    if peak is not None and not Decimal(0) <= peak <= Decimal(100):
        validation_issues.append("peak_request_percentage must be between 0 and 100.")
        peak = None
    for field, value, maximum in (
        ("cached_input_tokens_per_request", cached_tokens, 10_000_000),
        ("cache_write_tokens_per_request", cache_write_tokens, 10_000_000),
        ("average_cache_storage_hours", storage_hours, 744),
    ):
        if value is not None and value > maximum:
            validation_issues.append(f"{field} exceeds its supported maximum of {maximum:,}.")
            if field == "cached_input_tokens_per_request":
                cached_tokens = None
            elif field == "cache_write_tokens_per_request":
                cache_write_tokens = None
            else:
                storage_hours = None
    if (
        input_tokens is not None
        and cached_tokens is not None
        and cache_write_tokens is not None
        and cached_tokens + cache_write_tokens > input_tokens
    ):
        validation_issues.append(
            "Cached and cache-write tokens exceed input tokens; "
            "correct the values before estimating."
        )
        cached_tokens = None
        cache_write_tokens = None

    draft = IntakeDraft(
        name=purpose[:120] if purpose else None,
        application_purpose=purpose,
        workload_type=workload_type,
        monthly_requests=monthly,
        avg_input_tokens=input_tokens,
        avg_output_tokens=output_tokens,
        cached_input_tokens_per_request=cached_tokens,
        cache_write_tokens_per_request=cache_write_tokens,
        cache_write_ttl=ttl_match.group(1).lower() if ttl_match else None,
        batch_request_percentage=batch,
        peak_request_percentage=peak,
        average_cache_storage_hours=Decimal(storage_hours) if storage_hours is not None else None,
    )
    required = ["monthly_requests", "avg_input_tokens", "avg_output_tokens"]
    missing = [field for field in required if getattr(draft, field) is None]
    questions = {
        "monthly_requests": "How many requests do you expect each month?",
        "avg_input_tokens": "What is the average number of input tokens per request?",
        "avg_output_tokens": "What is the average number of output tokens per request?",
    }
    return IntakeParseResponse(
        workload=draft,
        missing_fields=missing,
        clarification_questions=[questions[field] for field in missing],
        validation_issues=validation_issues,
        inferred_fields=(
            (["name"] if purpose else []) + (["workload_type"] if workload_type else [])
        ),
        extraction_method="deterministic",
        notice=(
            "Review and correct extracted values. Unrecognized or ambiguous quantities "
            "are left blank."
        ),
    )


def parse_description_with_llm(
    description: str, client: OpenRouterClient | None = None, session: Session | None = None
) -> IntakeParseResponse:
    """Use strict extraction when configured and fall back to the deterministic parser."""
    deterministic = parse_description(description)
    config = openrouter_config(get_settings())
    if not config.enabled or config.provider != "openrouter":
        return deterministic
    settings = get_settings()
    if settings.openrouter_model == "openrouter/free":
        # OpenRouter documents this router as zero-cost; arbitrary/paid model rates
        # remain fail-closed until the operator configures verified exact rates.
        input_rate = output_rate = Decimal(0)
    elif (
        settings.llm_input_usd_per_million_tokens is None
        or settings.llm_output_usd_per_million_tokens is None
    ):
        raise RuntimeError(
            "Verified OpenRouter model pricing must be configured for budget enforcement"
        )
    else:
        input_rate = Decimal(str(settings.llm_input_usd_per_million_tokens))
        output_rate = Decimal(str(settings.llm_output_usd_per_million_tokens))
    input_bound = len(description.encode("utf-8")) + 4096
    output_bound = settings.llm_output_token_limit
    reservation = Decimal(input_bound) * input_rate / 1_000_000
    reservation += Decimal(output_bound) * output_rate / 1_000_000
    reservation_id = reserve_llm_budget(session, reservation)
    client = client or OpenRouterClient(config)
    prompt = [
        {
            "role": "system",
            "content": (
                "Extract only workload values explicitly stated in the user's description. "
                "Do not infer, calculate, normalize from context, or fill missing values. "
                "For every non-null value include a short exact evidence quote copied from the "
                "description in evidence under the same field name. Return null when ambiguous. "
                "Allowed workload_type values are conversational, embeddings, summarization, "
                "classification, and translation."
            ),
        },
        {"role": "user", "content": description},
    ]
    try:
        extracted = client.complete(prompt, IntakeExtractionResponse, "workload_intake")
        actual_cost = getattr(client, "last_cost_usd", None)
        if actual_cost is not None:
            reconcile_llm_budget(session, reservation_id, Decimal(str(actual_cost)))
        values = extracted.model_dump(exclude={"evidence"}, exclude_none=True)
        for field in values:
            quote = extracted.evidence.get(field)
            if not quote or quote not in description:
                raise ValueError("extracted field has no exact source evidence")
        if set(extracted.evidence) - set(values):
            raise ValueError("evidence contains an unrecognized field")
        if extracted.cache_write_ttl not in {None, "5m", "30m", "1h", "12h"}:
            raise ValueError("unsupported cache-write TTL")
        draft = IntakeDraft(
            name=(extracted.application_purpose[:120] if extracted.application_purpose else None),
            **values,
        )
    except (OpenRouterError, ValueError, TypeError) as exc:
        if isinstance(exc, OpenRouterError) and exc.definitely_not_processed:
            release_llm_reservation(session, reservation_id)
        return deterministic

    required = ["monthly_requests", "avg_input_tokens", "avg_output_tokens"]
    missing = [field for field in required if getattr(draft, field) is None]
    questions = {
        "monthly_requests": "How many requests do you expect each month?",
        "avg_input_tokens": "What is the average number of input tokens per request?",
        "avg_output_tokens": "What is the average number of output tokens per request?",
    }
    return IntakeParseResponse(
        workload=draft,
        missing_fields=missing,
        clarification_questions=[questions[field] for field in missing],
        validation_issues=[],
        inferred_fields=["name"] if extracted.application_purpose else [],
        extraction_method="openrouter",
        notice=(
            "Values were extracted from the supplied description. Review and edit them "
            "before requesting recommendations."
        ),
    )
