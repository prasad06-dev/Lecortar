import json
from datetime import date
from pathlib import Path
from typing import Any

CATALOG = json.loads(Path(__file__).with_name("catalog.json").read_text(encoding="utf-8"))
CATALOG_VERSION = CATALOG["catalog_version"]


def models() -> list[dict[str, Any]]:
    return CATALOG["models"]


def get_model(
    provider_id: str, model_id: str, as_of: date | None = None
) -> tuple[dict[str, Any], dict[str, Any]]:
    selected_date = as_of or date.today()
    model = next(
        (
            item
            for item in models()
            if item["provider_id"] == provider_id and item["model_id"] == model_id
        ),
        None,
    )
    if model is None:
        raise ValueError("Unknown provider/model combination")
    records = [
        record
        for record in model["pricing"]
        if date.fromisoformat(record["effective_from"]) <= selected_date
        and (
            record.get("effective_to") is None
            or selected_date <= date.fromisoformat(record["effective_to"])
        )
    ]
    if not records:
        raise ValueError("No pricing record is effective for the requested calculation date")
    return model, records[-1]
