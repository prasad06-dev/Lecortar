import json
from datetime import date
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict


class CapabilityEvidence(BaseModel):
    model_config = ConfigDict(extra="forbid")

    capability: str
    status: Literal["supported", "unsupported", "unknown"]
    source_url: str | None
    verified_on: date | None
    note: str


class ModelCapabilityRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider_id: str
    model_id: str
    capabilities: list[CapabilityEvidence]


_DATA = json.loads(Path(__file__).with_name("capabilities.json").read_text(encoding="utf-8"))
_RECORDS = [ModelCapabilityRecord.model_validate(item) for item in _DATA["models"]]


def get_capabilities(provider_id: str, model_id: str) -> list[CapabilityEvidence]:
    record = next(
        (
            item
            for item in _RECORDS
            if item.provider_id == provider_id and item.model_id == model_id
        ),
        None,
    )
    return record.capabilities if record else []


def capability_summary() -> str:
    known = sum(
        evidence.status != "unknown" for record in _RECORDS for evidence in record.capabilities
    )
    if known == 0:
        return (
            "Task capability evidence is unknown for catalog models. No capability-based "
            "exclusions were applied, and recommendations make no quality-equivalence claims."
        )
    return "Verified records are present. Unknown capability records remain unverified."
