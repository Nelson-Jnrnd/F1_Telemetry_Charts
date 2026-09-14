"""Canonical serialization and fingerprint helpers for investigations."""

from __future__ import annotations

import hashlib
import json
import math
import os
from copy import deepcopy
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any
from uuid import uuid4

from pydantic import BaseModel

from .models import MAX_RECORD_BYTES


def opaque_id(prefix: str) -> str:
    if not prefix.isalpha() or not prefix.islower():
        raise ValueError("ID prefixes must contain lowercase ASCII letters")
    return f"{prefix}_{uuid4().hex}"


def canonical_json_bytes(value: Any) -> bytes:
    payload = _json_value(value)
    _reject_non_finite(payload)
    return json.dumps(
        payload,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")


def semantic_fingerprint(value: Any) -> str:
    return hashlib.sha256(canonical_json_bytes(value)).hexdigest()


def question_fingerprint(content: BaseModel | dict[str, Any]) -> str:
    payload = _json_value(content)
    for collection in ("sessions", "focal_subjects", "comparison_subjects"):
        for item in payload.get(collection, []):
            _strip_confirmation_metadata(item.get("provenance", {}))
        payload[collection] = _semantic_sort(payload.get(collection, []))
    for item in payload.get("intervals", []):
        item.pop("interval_id", None)
        _strip_confirmation_metadata(item.get("provenance", {}))
    payload["intervals"] = _semantic_sort(payload.get("intervals", []))
    for collection in ("assumptions", "known_unknowns", "exclusions", "constraints"):
        for item in payload.get(collection, []):
            item.pop("statement_id", None)
            _strip_confirmation_metadata(item.get("provenance", {}))
        payload[collection] = _semantic_sort(payload.get(collection, []))
    return semantic_fingerprint(payload)


def record_fingerprint(record: BaseModel | dict[str, Any]) -> str:
    payload = _json_value(record)
    payload.pop("record_fingerprint", None)
    for entry in payload.get("audit_entries", []):
        entry.pop("before_record_fingerprint", None)
        entry.pop("after_record_fingerprint", None)
    return semantic_fingerprint(payload)


def index_fingerprint(index: BaseModel | dict[str, Any]) -> str:
    payload = _json_value(index)
    payload.pop("index_fingerprint", None)
    payload["entries"] = sorted(
        payload.get("entries", []), key=lambda item: item["investigation_id"]
    )
    return semantic_fingerprint(payload)


def atomic_write_json(path: Path, value: Any, *, max_bytes: int = MAX_RECORD_BYTES) -> None:
    serialized = json.dumps(
        _json_value(value),
        ensure_ascii=False,
        allow_nan=False,
        indent=2,
        sort_keys=True,
    ).encode("utf-8")
    if len(serialized) > max_bytes:
        raise ValueError(f"serialized record exceeds {max_bytes} bytes")
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary: Path | None = None
    try:
        with NamedTemporaryFile("wb", dir=path.parent, delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(serialized)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()


def _json_value(value: Any) -> Any:
    if isinstance(value, BaseModel):
        return value.model_dump(mode="json")
    return deepcopy(value)


def _reject_non_finite(value: Any) -> None:
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError("non-finite numbers are not supported")
    if isinstance(value, dict):
        for child in value.values():
            _reject_non_finite(child)
    elif isinstance(value, (list, tuple)):
        for child in value:
            _reject_non_finite(child)


def _strip_confirmation_metadata(provenance: dict[str, Any]) -> None:
    provenance.pop("confirmed_by", None)
    provenance.pop("confirmed_at", None)
    if "source_fingerprints" in provenance:
        provenance["source_fingerprints"] = sorted(provenance["source_fingerprints"])


def _semantic_sort(values: list[Any]) -> list[Any]:
    return sorted(values, key=canonical_json_bytes)
