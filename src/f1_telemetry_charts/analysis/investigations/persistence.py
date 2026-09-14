"""Contained sidecar persistence for Investigation records."""

from __future__ import annotations

import json
import os
import threading
from collections.abc import Callable
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any

from pydantic import ValidationError

from .models import (
    INDEX_SCHEMA_VERSION,
    MAX_RECORD_BYTES,
    RECORD_SCHEMA_VERSION,
    IntegrityIssue,
    IntegrityReport,
    InvestigationIndex,
    InvestigationIndexEntry,
    InvestigationRecord,
    RepairPreview,
)
from .serialization import (
    atomic_write_json,
    index_fingerprint,
    opaque_id,
    record_fingerprint,
    semantic_fingerprint,
)


class InvestigationError(ValueError):
    """Base error for investigation operations."""


class InvestigationNotFoundError(InvestigationError):
    pass


class InvestigationConflictError(InvestigationError):
    def __init__(
        self,
        message: str,
        *,
        current_revision: int | None = None,
        current_fingerprint: str | None = None,
        next_safe_action: str = "refresh",
    ):
        super().__init__(message)
        self.current_revision = current_revision
        self.current_fingerprint = current_fingerprint
        self.next_safe_action = next_safe_action


class UnsupportedInvestigationVersionError(InvestigationConflictError):
    pass


class InvestigationIntegrityError(InvestigationConflictError):
    pass


@dataclass(frozen=True)
class AnalysisIdentity:
    analysis_id: str
    session_ids: frozenset[str]
    chart_ids: frozenset[str]
    driver_ids: frozenset[str]
    team_ids: frozenset[str]
    session_metadata: dict[str, tuple[int, str, str]]


class InvestigationStore:
    def __init__(
        self,
        analysis_root: Path | str,
        *,
        writer: Callable[[Path, Any], None] | None = None,
    ):
        self.analysis_root = Path(analysis_root).expanduser().resolve()
        self.sidecar_root = self.analysis_root / "investigations"
        self.index_path = self.sidecar_root / "index.json"
        self._writer = writer or atomic_write_json

    @contextmanager
    def mutation_lock(self):
        """Serialize token checks and sidecar writes across threads and processes."""
        key = str(self.analysis_root)
        with _LOCKS_GUARD:
            thread_lock = _LOCKS.setdefault(key, threading.RLock())
        with thread_lock:
            lock_path = self._contained_path("investigations/.mutation.lock")
            lock_path.parent.mkdir(parents=True, exist_ok=True)
            with lock_path.open("a+b") as stream:
                stream.seek(0, os.SEEK_END)
                if stream.tell() == 0:
                    stream.write(b"\0")
                    stream.flush()
                stream.seek(0)
                _lock_stream(stream)
                try:
                    yield
                finally:
                    stream.seek(0)
                    _unlock_stream(stream)

    def analysis_identity(self) -> AnalysisIdentity:
        path = self.analysis_root / "analysis.json"
        if not path.is_file():
            raise InvestigationNotFoundError(f"Analysis file does not exist: {path}")
        raw = _read_json(path)
        analysis_id = raw.get("analysis_id")
        if not isinstance(analysis_id, str) or not analysis_id:
            raise InvestigationIntegrityError("Analysis has no valid analysis_id")
        return AnalysisIdentity(
            analysis_id=analysis_id,
            session_ids=frozenset(
                item["session_id"]
                for item in raw.get("sessions", [])
                if isinstance(item, dict) and isinstance(item.get("session_id"), str)
            ),
            chart_ids=frozenset(
                item["chart_instance_id"]
                for item in raw.get("charts", [])
                if isinstance(item, dict)
                and isinstance(item.get("chart_instance_id"), str)
            ),
            driver_ids=frozenset(
                driver
                for item in raw.get("sessions", [])
                if isinstance(item, dict)
                for driver in item.get("drivers", [])
                if isinstance(driver, str)
            ),
            team_ids=frozenset(
                team
                for item in raw.get("sessions", [])
                if isinstance(item, dict)
                for team in item.get("available_teams", [])
                if isinstance(team, str)
            ),
            session_metadata={
                item["session_id"]: (
                    item["session"]["season"],
                    item["session"]["event"],
                    item["session"]["session"],
                )
                for item in raw.get("sessions", [])
                if isinstance(item, dict)
                and isinstance(item.get("session_id"), str)
                and isinstance(item.get("session"), dict)
                and isinstance(item["session"].get("season"), int)
                and isinstance(item["session"].get("event"), str)
                and isinstance(item["session"].get("session"), str)
            },
        )

    def virtual_empty_index(self, analysis_id: str | None = None) -> InvestigationIndex:
        owner = analysis_id or self.analysis_identity().analysis_id
        payload: dict[str, Any] = {
            "schema_version": INDEX_SCHEMA_VERSION,
            "analysis_id": owner,
            "index_revision": 0,
            "index_fingerprint": "0" * 64,
            "focused_investigation_id": None,
            "entries": [],
        }
        payload["index_fingerprint"] = index_fingerprint(payload)
        return InvestigationIndex.model_validate(payload)

    def load_index(self) -> InvestigationIndex:
        identity = self.analysis_identity()
        index_path = self._contained_path("investigations/index.json")
        if not index_path.exists():
            return self.virtual_empty_index(identity.analysis_id)
        raw = _read_json(index_path)
        if raw.get("schema_version") != INDEX_SCHEMA_VERSION:
            raise UnsupportedInvestigationVersionError(
                f"Unsupported Investigation index schema version: {raw.get('schema_version')!r}",
                next_safe_action="review_integrity",
            )
        try:
            index = InvestigationIndex.model_validate(raw)
        except ValidationError as exc:
            raise InvestigationIntegrityError(
                f"Invalid Investigation index: {exc}",
                next_safe_action="review_integrity",
            ) from exc
        if index.analysis_id != identity.analysis_id:
            raise InvestigationIntegrityError(
                "Investigation index belongs to another Analysis",
                current_revision=index.index_revision,
                current_fingerprint=index.index_fingerprint,
                next_safe_action="review_integrity",
            )
        calculated = index_fingerprint(index)
        if calculated != index.index_fingerprint:
            raise InvestigationIntegrityError(
                "Investigation index fingerprint does not match its content",
                current_revision=index.index_revision,
                current_fingerprint=index.index_fingerprint,
                next_safe_action="review_integrity",
            )
        if index.focused_investigation_id is not None:
            focused_entry = next(
                entry
                for entry in index.entries
                if entry.investigation_id == index.focused_investigation_id
            )
            focused_record = self._load_record_path(focused_entry.record_path)
            if focused_record.lifecycle == "archived":
                raise InvestigationIntegrityError(
                    "The focused Investigation is archived",
                    current_revision=index.index_revision,
                    current_fingerprint=index.index_fingerprint,
                    next_safe_action="review_integrity",
                )
        return index

    def assert_index_token(
        self, index: InvestigationIndex, expected_revision: int, expected_fingerprint: str
    ) -> None:
        if (
            index.index_revision != expected_revision
            or index.index_fingerprint != expected_fingerprint
        ):
            raise InvestigationConflictError(
                "The Investigation index changed; refresh before retrying",
                current_revision=index.index_revision,
                current_fingerprint=index.index_fingerprint,
            )

    def load_record(
        self,
        investigation_id: str,
        *,
        index: InvestigationIndex | None = None,
        require_consistent_entry: bool = True,
    ) -> InvestigationRecord:
        current_index = index or self.load_index()
        entry = next(
            (item for item in current_index.entries if item.investigation_id == investigation_id),
            None,
        )
        if entry is None:
            raise InvestigationNotFoundError(f"Unknown Investigation: {investigation_id}")
        if entry.record_path != self.relative_record_path(investigation_id):
            raise InvestigationIntegrityError(
                "Investigation index record path does not match its identity",
                next_safe_action="review_integrity",
            )
        record = self._load_record_path(entry.record_path)
        if record.investigation_id != investigation_id:
            raise InvestigationIntegrityError(
                "Investigation record identity does not match its index entry",
                next_safe_action="review_integrity",
            )
        if require_consistent_entry and (
            entry.record_revision != record.record_revision
            or entry.record_fingerprint != record.record_fingerprint
            or entry.record_schema_version != record.schema_version
        ):
            raise InvestigationIntegrityError(
                "Investigation index metadata does not match its record",
                current_revision=record.record_revision,
                current_fingerprint=record.record_fingerprint,
                next_safe_action="review_integrity",
            )
        return record

    def load_orphan(self, relative_path: str) -> InvestigationRecord:
        return self._load_record_path(relative_path)

    def write_new_record(self, record: InvestigationRecord) -> None:
        path = self.record_path(record.investigation_id)
        if path.exists():
            raise InvestigationConflictError("Investigation record already exists")
        self._validate_record(record)
        self._writer(path, record.model_dump(mode="json"))
        persisted = self._load_record_path(self.relative_record_path(record.investigation_id))
        if persisted != record:
            raise InvestigationIntegrityError("Persisted Investigation record changed on write")

    def write_record(self, record: InvestigationRecord) -> None:
        path = self.record_path(record.investigation_id)
        self._validate_record(record)
        self._writer(path, record.model_dump(mode="json"))
        persisted = self._load_record_path(self.relative_record_path(record.investigation_id))
        if persisted != record:
            raise InvestigationIntegrityError("Persisted Investigation record changed on write")

    def write_index(self, index: InvestigationIndex) -> None:
        calculated = index_fingerprint(index)
        if calculated != index.index_fingerprint:
            raise InvestigationIntegrityError("Refusing to write an invalid index fingerprint")
        self._writer(
            self._contained_path("investigations/index.json"),
            index.model_dump(mode="json"),
        )

    def record_path(self, investigation_id: str) -> Path:
        if not _is_identifier(investigation_id, "inv"):
            raise InvestigationError("Invalid Investigation ID")
        return self._contained_path(
            f"investigations/{investigation_id}/investigation.json"
        )

    def relative_record_path(self, investigation_id: str) -> str:
        return f"investigations/{investigation_id}/investigation.json"

    def inspect_integrity(self) -> IntegrityReport:
        try:
            index = self.load_index()
        except UnsupportedInvestigationVersionError:
            virtual = self.virtual_empty_index()
            return IntegrityReport(
                status="unsupported",
                index_revision=virtual.index_revision,
                index_fingerprint=virtual.index_fingerprint,
                issues=(
                    IntegrityIssue(
                        code="unsupported_version",
                        relative_path="investigations/index.json",
                        detail="The Investigation index uses an unsupported schema version.",
                    ),
                ),
            )
        except InvestigationIntegrityError as exc:
            virtual = self.virtual_empty_index()
            return IntegrityReport(
                status="conflict",
                index_revision=virtual.index_revision,
                index_fingerprint=virtual.index_fingerprint,
                issues=(
                    IntegrityIssue(
                        code="record_fingerprint_mismatch",
                        relative_path="investigations/index.json",
                        detail=str(exc),
                    ),
                ),
            )
        issues: list[IntegrityIssue] = []
        indexed_paths = {entry.record_path for entry in index.entries}
        for entry in index.entries:
            expected_path = self.relative_record_path(entry.investigation_id)
            if entry.record_path != expected_path:
                issues.append(
                    IntegrityIssue(
                        code="record_path_mismatch",
                        investigation_id=entry.investigation_id,
                        relative_path=entry.record_path,
                        detail=f"Expected contained path {expected_path}.",
                    )
                )
                continue
            try:
                record = self._load_record_path(entry.record_path)
            except InvestigationNotFoundError:
                issues.append(
                    IntegrityIssue(
                        code="missing_record",
                        investigation_id=entry.investigation_id,
                        relative_path=entry.record_path,
                        detail="The indexed Investigation record is missing.",
                    )
                )
                continue
            except UnsupportedInvestigationVersionError as exc:
                issues.append(
                    IntegrityIssue(
                        code="unsupported_version",
                        investigation_id=entry.investigation_id,
                        relative_path=entry.record_path,
                        detail=str(exc),
                    )
                )
                continue
            except InvestigationIntegrityError as exc:
                issues.append(
                    IntegrityIssue(
                        code="record_fingerprint_mismatch",
                        investigation_id=entry.investigation_id,
                        relative_path=entry.record_path,
                        detail=str(exc),
                    )
                )
                continue
            if record.analysis_id != index.analysis_id:
                issues.append(
                    IntegrityIssue(
                        code="ownership_mismatch",
                        investigation_id=entry.investigation_id,
                        relative_path=entry.record_path,
                        detail="The record belongs to another Analysis.",
                    )
                )
            if entry.record_revision != record.record_revision:
                issues.append(
                    IntegrityIssue(
                        code="record_revision_mismatch",
                        investigation_id=entry.investigation_id,
                        relative_path=entry.record_path,
                        detail="The index and record revisions differ.",
                    )
                )
            if entry.record_fingerprint != record.record_fingerprint:
                issues.append(
                    IntegrityIssue(
                        code="record_fingerprint_mismatch",
                        investigation_id=entry.investigation_id,
                        relative_path=entry.record_path,
                        detail="The index and record fingerprints differ.",
                    )
                )
        for path in self._record_files():
            relative = path.relative_to(self.analysis_root).as_posix()
            if relative not in indexed_paths:
                investigation_id = path.parent.name
                issues.append(
                    IntegrityIssue(
                        code="orphan_record",
                        investigation_id=investigation_id,
                        relative_path=relative,
                        detail="A valid-looking record exists without an index entry.",
                    )
                )
        issues.sort(key=lambda item: (item.code, item.investigation_id or "", item.relative_path or ""))
        return IntegrityReport(
            status="conflict" if issues else "valid",
            index_revision=index.index_revision,
            index_fingerprint=index.index_fingerprint,
            issues=tuple(issues),
        )

    def preview_repairs(self) -> tuple[RepairPreview, ...]:
        report = self.inspect_integrity()
        if report.status == "unsupported":
            return ()
        index = self.load_index()
        previews: list[RepairPreview] = []
        for issue in report.issues:
            if issue.investigation_id is None or issue.relative_path is None:
                continue
            action: str | None = None
            record: InvestigationRecord | None = None
            if issue.code == "orphan_record":
                action = "adopt_orphan"
                record = self.load_orphan(issue.relative_path)
                if record.analysis_id != index.analysis_id:
                    continue
            elif issue.code in {"record_revision_mismatch", "record_fingerprint_mismatch"}:
                action = "refresh_index_entry"
                try:
                    record = self.load_orphan(issue.relative_path)
                except InvestigationError:
                    continue
            elif issue.code == "missing_record":
                action = "remove_missing_entry"
            if action is None:
                continue
            payload = {
                "repair_id": opaque_id("repair"),
                "action": action,
                "investigation_id": issue.investigation_id,
                "relative_path": issue.relative_path,
                "expected_index_revision": index.index_revision,
                "expected_index_fingerprint": index.index_fingerprint,
                "candidate_record_revision": record.record_revision if record else None,
                "candidate_record_fingerprint": record.record_fingerprint if record else None,
                "preview_fingerprint": "0" * 64,
            }
            payload["preview_fingerprint"] = _repair_fingerprint(payload)
            previews.append(RepairPreview.model_validate(payload))
        return tuple(previews)

    def apply_repair(self, preview: RepairPreview, *, confirmed: bool) -> InvestigationIndex:
        if not confirmed:
            raise InvestigationError("Repair requires explicit confirmation")
        if _repair_fingerprint(preview.model_dump(mode="json")) != preview.preview_fingerprint:
            raise InvestigationConflictError("Repair preview has changed")
        index = self.load_index()
        self.assert_index_token(
            index, preview.expected_index_revision, preview.expected_index_fingerprint
        )
        entries = list(index.entries)
        position = next(
            (
                index_value
                for index_value, entry in enumerate(entries)
                if entry.investigation_id == preview.investigation_id
            ),
            None,
        )
        if preview.action in {"adopt_orphan", "refresh_index_entry"}:
            record = self.load_orphan(preview.relative_path)
            if (
                record.record_revision != preview.candidate_record_revision
                or record.record_fingerprint != preview.candidate_record_fingerprint
            ):
                raise InvestigationConflictError("Repair candidate changed; inspect again")
            if record.analysis_id != index.analysis_id:
                raise InvestigationIntegrityError("Repair candidate belongs to another Analysis")
            replacement = InvestigationIndexEntry(
                investigation_id=record.investigation_id,
                record_path=self.relative_record_path(record.investigation_id),
                record_schema_version=record.schema_version,
                record_revision=record.record_revision,
                record_fingerprint=record.record_fingerprint,
            )
            if preview.action == "adopt_orphan":
                if position is not None:
                    raise InvestigationConflictError("The orphan is already indexed")
                entries.append(replacement)
            else:
                if position is None:
                    raise InvestigationConflictError("The index entry no longer exists")
                entries[position] = replacement
        else:
            if position is None:
                raise InvestigationConflictError("The missing entry no longer exists")
            entries.pop(position)
        updated = _updated_index(
            index,
            entries=entries,
            focused_id=(
                None
                if index.focused_investigation_id == preview.investigation_id
                and preview.action == "remove_missing_entry"
                else index.focused_investigation_id
            ),
        )
        self.write_index(updated)
        return updated

    def _load_record_path(self, relative_path: str) -> InvestigationRecord:
        path = self._contained_path(relative_path)
        if not path.is_file():
            raise InvestigationNotFoundError(f"Investigation record does not exist: {relative_path}")
        raw = _read_json(path)
        if raw.get("schema_version") != RECORD_SCHEMA_VERSION:
            raise UnsupportedInvestigationVersionError(
                f"Unsupported Investigation record schema version: {raw.get('schema_version')!r}",
                next_safe_action="review_integrity",
            )
        try:
            record = InvestigationRecord.model_validate(raw)
        except ValidationError as exc:
            raise InvestigationIntegrityError(
                f"Invalid Investigation record: {exc}",
                next_safe_action="review_integrity",
            ) from exc
        self._validate_record(record)
        return record

    def _validate_record(self, record: InvestigationRecord) -> None:
        identity = self.analysis_identity()
        if record.analysis_id != identity.analysis_id:
            raise InvestigationIntegrityError("Investigation belongs to another Analysis")
        calculated = record_fingerprint(record)
        if calculated != record.record_fingerprint:
            raise InvestigationIntegrityError(
                "Investigation record fingerprint does not match its content",
                current_revision=record.record_revision,
                current_fingerprint=record.record_fingerprint,
                next_safe_action="review_integrity",
            )
        if record.audit_entries[-1].after_record_fingerprint != record.record_fingerprint:
            raise InvestigationIntegrityError("Latest audit fingerprint does not match the record")
        for reference in record.authority_references:
            if reference.relative_path is not None:
                self._contained_path(reference.relative_path)
        if len(record.model_dump_json().encode("utf-8")) > MAX_RECORD_BYTES:
            raise InvestigationError("Investigation record exceeds the configured size bound")

    def _contained_path(self, relative_path: str) -> Path:
        if "\\" in relative_path:
            raise InvestigationError("Contained paths must use forward slashes")
        pure = PurePosixPath(relative_path)
        if pure.is_absolute() or not pure.parts or any(part in {"", ".", ".."} for part in pure.parts):
            raise InvestigationError("Path is not a contained relative path")
        candidate = self.analysis_root.joinpath(*pure.parts).resolve(strict=False)
        try:
            candidate.relative_to(self.analysis_root)
        except ValueError as exc:
            raise InvestigationError("Path escapes the owning Analysis") from exc
        return candidate

    def _record_files(self) -> tuple[Path, ...]:
        if not self.sidecar_root.is_dir():
            return ()
        resolved_sidecar = self.sidecar_root.resolve()
        try:
            resolved_sidecar.relative_to(self.analysis_root)
        except ValueError:
            return ()
        paths: list[Path] = []
        for child in resolved_sidecar.iterdir():
            if not child.is_dir() or not _is_identifier(child.name, "inv"):
                continue
            candidate = child / "investigation.json"
            if candidate.is_file():
                resolved = candidate.resolve()
                try:
                    resolved.relative_to(self.analysis_root)
                except ValueError:
                    continue
                paths.append(resolved)
        return tuple(sorted(paths, key=lambda item: item.as_posix()))


def _read_json(path: Path) -> dict[str, Any]:
    if path.stat().st_size > MAX_RECORD_BYTES:
        raise InvestigationIntegrityError(f"JSON file exceeds {MAX_RECORD_BYTES} bytes")
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise InvestigationIntegrityError(f"Cannot read valid JSON from {path.name}: {exc}") from exc
    if not isinstance(payload, dict):
        raise InvestigationIntegrityError(f"Expected a JSON object in {path.name}")
    return payload


def _updated_index(
    index: InvestigationIndex,
    *,
    entries: list[InvestigationIndexEntry],
    focused_id: str | None,
) -> InvestigationIndex:
    payload = index.model_dump(mode="json")
    payload.update(
        {
            "index_revision": index.index_revision + 1,
            "index_fingerprint": "0" * 64,
            "focused_investigation_id": focused_id,
            "entries": [
                entry.model_dump(mode="json")
                for entry in sorted(entries, key=lambda item: item.investigation_id)
            ],
        }
    )
    payload["index_fingerprint"] = index_fingerprint(payload)
    return InvestigationIndex.model_validate(payload)


def _repair_fingerprint(value: dict[str, Any]) -> str:
    payload = dict(value)
    payload.pop("preview_fingerprint", None)
    return semantic_fingerprint(payload)


def _is_identifier(value: str, prefix: str) -> bool:
    expected_prefix = f"{prefix}_"
    suffix = value[len(expected_prefix) :] if value.startswith(expected_prefix) else ""
    return len(suffix) == 32 and all(character in "0123456789abcdef" for character in suffix)


_LOCKS: dict[str, threading.RLock] = {}
_LOCKS_GUARD = threading.Lock()


def _lock_stream(stream) -> None:
    if os.name == "nt":
        import msvcrt

        msvcrt.locking(stream.fileno(), msvcrt.LK_LOCK, 1)
    else:
        import fcntl

        fcntl.flock(stream.fileno(), fcntl.LOCK_EX)


def _unlock_stream(stream) -> None:
    if os.name == "nt":
        import msvcrt

        msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
    else:
        import fcntl

        fcntl.flock(stream.fileno(), fcntl.LOCK_UN)


__all__ = [
    "AnalysisIdentity",
    "InvestigationConflictError",
    "InvestigationError",
    "InvestigationIntegrityError",
    "InvestigationNotFoundError",
    "InvestigationStore",
    "UnsupportedInvestigationVersionError",
]
