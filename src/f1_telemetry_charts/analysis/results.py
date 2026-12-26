"""Typed results shared by the qualifying and practice chart recipes."""

from __future__ import annotations

import hashlib
import json
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

MeasurementCategory = Literal["measured", "derived", "descriptive", "estimated"]


def canonical_fingerprint(value: Any) -> str:
    """Hash JSON-compatible semantic content with stable key and number output."""

    encoded = json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def stable_id(prefix: str, *parts: str) -> str:
    return f"{prefix}-{canonical_fingerprint(list(parts))[:20]}"


class AnalyticalResultRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: int = 1
    result_id: str
    result_type: str
    result_schema_version: int
    target_session_id: str
    result_fingerprint: str
    analytical_status: str
    value_category: str | None = None
    measurement_category: MeasurementCategory = "derived"
    subjects: list[str] = Field(default_factory=list)
    boundaries: dict[str, Any] = Field(default_factory=dict)
    provenance: dict[str, Any] = Field(default_factory=dict)
    coverage: dict[str, Any] = Field(default_factory=dict)
    quality: dict[str, Any] = Field(default_factory=dict)
    payload: dict[str, Any]
    analytical_basis: dict[str, Any] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
