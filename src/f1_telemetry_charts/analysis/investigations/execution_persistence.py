"""Contained persistence for Runs, Attempts, results, quarantines, and leases."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from .execution_models import (
    ATTEMPT_SCHEMA_VERSION,
    LEASE_SCHEMA_VERSION,
    RESULT_ENVELOPE_SCHEMA_VERSION,
    RUN_SCHEMA_VERSION,
    CleanupPreview,
    InvestigationRun,
    SingleFlightLease,
    TaskAttemptRecord,
    TaskResultEnvelope,
)
from .persistence import (
    InvestigationConflictError,
    InvestigationError,
    InvestigationIntegrityError,
    InvestigationNotFoundError,
    InvestigationStore,
)
from .serialization import atomic_write_json, canonical_json_bytes, opaque_id, semantic_fingerprint


MAX_EXECUTION_RECORD_BYTES = 32 * 1024 * 1024
_TERMINAL_RUNS = {"succeeded", "partially_succeeded", "failed", "cancelled"}


class DeterminismViolationError(InvestigationIntegrityError):
    pass


class InvalidCacheEntryError(InvestigationIntegrityError):
    pass


class ExecutionStore:
    def __init__(self, analysis_root: Path | str):
        self.investigations = InvestigationStore(analysis_root)

    @property
    def root(self) -> Path:
        return self.investigations.analysis_root

    def run_path(self, investigation_id: str, run_id: str) -> Path:
        _validate_opaque(run_id, "run")
        self.investigations.record_path(investigation_id)
        return self.investigations._contained_path(
            f"investigations/{investigation_id}/runs/{run_id}/run.json"
        )

    def relative_run_path(self, investigation_id: str, run_id: str) -> str:
        return self.run_path(investigation_id, run_id).relative_to(self.root).as_posix()

    def attempt_path(self, investigation_id: str, run_id: str, attempt_id: str) -> Path:
        _validate_opaque(attempt_id, "attempt")
        return self.investigations._contained_path(
            f"investigations/{investigation_id}/runs/{run_id}/attempts/{attempt_id}.json"
        )

    def quarantine_path(self, investigation_id: str, run_id: str, candidate_id: str) -> Path:
        _validate_opaque(candidate_id, "candidate")
        return self.investigations._contained_path(
            f"investigations/{investigation_id}/runs/{run_id}/quarantine/{candidate_id}.json"
        )

    def result_path(self, reuse_key: str) -> Path:
        _validate_hash(reuse_key, "reuse key")
        return self.investigations._contained_path(
            f"investigation-results/{reuse_key}/result.json"
        )

    def lease_path(self, reuse_key: str) -> Path:
        _validate_hash(reuse_key, "reuse key")
        return self.investigations._contained_path(
            f"investigation-results/.leases/{reuse_key}.json"
        )

    def create_run(self, run: InvestigationRun) -> InvestigationRun:
        with self.investigations.mutation_lock():
            if run.request_token is not None:
                existing = self._run_for_request_token(
                    run.investigation_id, run.request_token
                )
                if existing is not None:
                    if _run_request_identity(existing) != _run_request_identity(run):
                        raise InvestigationConflictError(
                            "Run request token was already used for different execution semantics"
                        )
                    return existing
            path = self.run_path(run.investigation_id, run.run_id)
            if path.exists():
                raise InvestigationConflictError("Run ID already exists")
            atomic_write_json(path, run, max_bytes=MAX_EXECUTION_RECORD_BYTES)
            return self.load_run(run.investigation_id, run.run_id)

    def _run_for_request_token(
        self, investigation_id: str, request_token: str
    ) -> InvestigationRun | None:
        root = self.run_path(investigation_id, "run_" + "0" * 32).parents[1]
        if not root.exists():
            return None
        for path in sorted(root.glob("run_*/run.json")):
            existing = self.load_run(investigation_id, path.parent.name)
            if existing.request_token == request_token:
                return existing
        return None

    def update_run(self, run: InvestigationRun, *, expected_revision: int) -> InvestigationRun:
        with self.investigations.mutation_lock():
            current = self.load_run(run.investigation_id, run.run_id)
            if current.lifecycle in _TERMINAL_RUNS:
                raise InvestigationConflictError("Terminal Runs are immutable")
            if current.record_revision != expected_revision:
                raise InvestigationConflictError(
                    "Run changed; refresh before retrying", next_safe_action="refresh"
                )
            if run.record_revision != expected_revision + 1:
                raise InvestigationIntegrityError("Run revision must advance by one")
            atomic_write_json(
                self.run_path(run.investigation_id, run.run_id),
                run,
                max_bytes=MAX_EXECUTION_RECORD_BYTES,
            )
            return self.load_run(run.investigation_id, run.run_id)

    def load_run(self, investigation_id: str, run_id: str) -> InvestigationRun:
        return self._load_model(
            self.run_path(investigation_id, run_id),
            InvestigationRun,
            RUN_SCHEMA_VERSION,
            "Run",
        )

    def list_runs(
        self, investigation_id: str, *, cursor: str | None = None, limit: int = 50
    ) -> tuple[tuple[InvestigationRun, ...], str | None]:
        if limit < 1 or limit > 100:
            raise ValueError("Run page limit must be between 1 and 100")
        root = self.run_path(investigation_id, "run_" + "0" * 32).parents[1]
        ids = sorted(
            path.parent.name
            for path in root.glob("run_*/run.json")
            if cursor is None or path.parent.name > cursor
        ) if root.exists() else []
        page = ids[:limit]
        return tuple(self.load_run(investigation_id, item) for item in page), (
            page[-1] if len(ids) > limit else None
        )

    def count_runs(self, investigation_id: str) -> int:
        root = self.run_path(investigation_id, "run_" + "0" * 32).parents[1]
        if not root.exists():
            return 0
        return sum(1 for path in root.glob("run_*/run.json"))

    def save_attempt(
        self, investigation_id: str, record: TaskAttemptRecord
    ) -> TaskAttemptRecord:
        with self.investigations.mutation_lock():
            path = self.attempt_path(investigation_id, record.run_id, record.attempt_id)
            if path.exists():
                current = self.load_attempt(investigation_id, record.run_id, record.attempt_id)
                if canonical_json_bytes(current) != canonical_json_bytes(record):
                    raise InvestigationIntegrityError("Attempt ID collision")
                return current
            atomic_write_json(path, record, max_bytes=MAX_EXECUTION_RECORD_BYTES)
            return self.load_attempt(investigation_id, record.run_id, record.attempt_id)

    def load_attempt(
        self, investigation_id: str, run_id: str, attempt_id: str
    ) -> TaskAttemptRecord:
        return self._load_model(
            self.attempt_path(investigation_id, run_id, attempt_id),
            TaskAttemptRecord,
            ATTEMPT_SCHEMA_VERSION,
            "Task Attempt",
        )

    def save_result(self, envelope: TaskResultEnvelope) -> tuple[TaskResultEnvelope, bool]:
        with self.investigations.mutation_lock():
            path = self.result_path(envelope.reuse_key)
            if path.exists():
                current = self.load_result(envelope.reuse_key)
                if current.envelope_fingerprint != envelope.envelope_fingerprint:
                    raise DeterminismViolationError(
                        "A different valid result exists for the exact reuse key"
                    )
                return current, True
            atomic_write_json(path, envelope, max_bytes=MAX_EXECUTION_RECORD_BYTES)
            return self.load_result(envelope.reuse_key), False

    def load_result(self, reuse_key: str) -> TaskResultEnvelope:
        try:
            result = self._load_model(
                self.result_path(reuse_key),
                TaskResultEnvelope,
                RESULT_ENVELOPE_SCHEMA_VERSION,
                "result cache entry",
            )
        except InvestigationNotFoundError:
            raise
        except InvestigationError as exc:
            raise InvalidCacheEntryError(str(exc)) from exc
        if result.reuse_key != reuse_key:
            raise InvalidCacheEntryError("result cache path and identity differ")
        return result

    def quarantine(
        self, investigation_id: str, run_id: str, payload: dict[str, Any]
    ) -> str:
        candidate_id = opaque_id("candidate")
        path = self.quarantine_path(investigation_id, run_id, candidate_id)
        atomic_write_json(path, payload, max_bytes=MAX_EXECUTION_RECORD_BYTES)
        return candidate_id

    def acquire_lease(self, lease: SingleFlightLease) -> bool:
        with self.investigations.mutation_lock():
            path = self.lease_path(lease.reuse_key)
            if path.exists():
                current = self.load_lease(lease.reuse_key)
                return current == lease
            atomic_write_json(path, lease, max_bytes=MAX_EXECUTION_RECORD_BYTES)
            return True

    def waiting_run_ids(self, reuse_key: str) -> tuple[str, ...]:
        """Return stable active waiter order across all Investigations."""
        _validate_hash(reuse_key, "reuse key")
        values: set[str] = set()
        root = self.root / "investigations"
        if not root.exists():
            return ()
        for path in root.glob("inv_*/runs/run_*/run.json"):
            try:
                raw = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if raw.get("lifecycle") not in {"queued", "running", "cancelling"}:
                continue
            if any(
                isinstance(task, dict)
                and task.get("state") == "waiting_for_result"
                and task.get("reuse_key") == reuse_key
                for task in raw.get("tasks", [])
            ):
                run_id = raw.get("run_id")
                if isinstance(run_id, str):
                    values.add(run_id)
        return tuple(sorted(values))

    def load_lease(self, reuse_key: str) -> SingleFlightLease:
        return self._load_model(
            self.lease_path(reuse_key),
            SingleFlightLease,
            LEASE_SCHEMA_VERSION,
            "single-flight lease",
        )

    def release_lease(self, reuse_key: str, *, owner_run_id: str, owner_task_id: str) -> None:
        with self.investigations.mutation_lock():
            path = self.lease_path(reuse_key)
            if not path.exists():
                return
            lease = self.load_lease(reuse_key)
            if lease.owner_run_id != owner_run_id or lease.owner_task_id != owner_task_id:
                raise InvestigationConflictError("Only the exact lease owner may release it")
            path.unlink()

    def cleanup_preview(self, *, limit: int = 100) -> CleanupPreview:
        if limit < 1 or limit > 100:
            raise ValueError("cleanup preview limit must be between 1 and 100")
        referenced = self._referenced_reuse_keys()
        leased = {
            path.stem for path in (self.root / "investigation-results" / ".leases").glob("*.json")
        }
        result_root = self.root / "investigation-results"
        candidates: list[str] = []
        if result_root.exists():
            for path in result_root.iterdir():
                key = path.name
                if (
                    not path.is_dir()
                    or key.startswith(".")
                    or not _is_hash(key)
                    or key in referenced
                    or key in leased
                ):
                    continue
                try:
                    self.load_result(key)
                except InvestigationError:
                    # Invalid cache evidence is preserved for explicit repair.
                    continue
                candidates.append(key)
        candidates.sort()
        returned = tuple(candidates[:limit])
        payload = {
            "unreferenced_reuse_keys": returned,
            "total_unreferenced": len(candidates),
            "truncated": len(candidates) > len(returned),
        }
        return CleanupPreview(
            preview_id=opaque_id("cleanup"),
            **payload,
            preview_fingerprint=semantic_fingerprint(payload),
        )

    def confirm_cleanup(self, preview: CleanupPreview, reuse_keys: tuple[str, ...]) -> int:
        if tuple(sorted(set(reuse_keys))) != tuple(sorted(preview.unreferenced_reuse_keys)):
            raise InvestigationConflictError("Cleanup confirmation must name the exact previewed keys")
        current = self.cleanup_preview(limit=max(1, len(reuse_keys)))
        current_payload = {
            "unreferenced_reuse_keys": current.unreferenced_reuse_keys,
            "total_unreferenced": current.total_unreferenced,
            "truncated": current.truncated,
        }
        preview_payload = {
            "unreferenced_reuse_keys": preview.unreferenced_reuse_keys,
            "total_unreferenced": preview.total_unreferenced,
            "truncated": preview.truncated,
        }
        if semantic_fingerprint(current_payload) != semantic_fingerprint(preview_payload):
            raise InvestigationConflictError("Cleanup preview is stale; inspect again")
        deleted = 0
        with self.investigations.mutation_lock():
            for key in reuse_keys:
                path = self.result_path(key)
                if path.exists():
                    path.unlink()
                    try:
                        path.parent.rmdir()
                    except OSError:
                        pass
                    deleted += 1
        return deleted

    def _referenced_reuse_keys(self) -> set[str]:
        values: set[str] = set()
        root = self.root / "investigations"
        if not root.exists():
            return values
        for path in root.glob("inv_*/runs/run_*/run.json"):
            try:
                raw = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            for task in raw.get("tasks", []):
                key = task.get("reuse_key") if isinstance(task, dict) else None
                if isinstance(key, str) and _is_hash(key):
                    values.add(key)
        return values

    @staticmethod
    def _load_model(path: Path, model, schema_version: int, label: str):
        if not path.is_file():
            raise InvestigationNotFoundError(f"{label} does not exist")
        if path.stat().st_size > MAX_EXECUTION_RECORD_BYTES:
            raise InvestigationIntegrityError(f"{label} exceeds the size bound")
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise InvestigationIntegrityError(f"{label} is not valid JSON") from exc
        if raw.get("schema_version") != schema_version:
            raise InvestigationConflictError(
                f"Unsupported {label} schema version", next_safe_action="inspect_without_execution"
            )
        try:
            return model.model_validate(raw)
        except ValidationError as exc:
            raise InvestigationIntegrityError(f"Invalid {label}: {exc}") from exc


def _validate_opaque(value: str, prefix: str) -> None:
    if len(value) != len(prefix) + 33 or not value.startswith(prefix + "_"):
        raise InvestigationError(f"Invalid {prefix} ID")
    try:
        int(value[len(prefix) + 1 :], 16)
    except ValueError as exc:
        raise InvestigationError(f"Invalid {prefix} ID") from exc


def _run_request_identity(run: InvestigationRun) -> dict[str, Any]:
    return {
        "analysis_id": run.analysis_id,
        "investigation_id": run.investigation_id,
        "question_revision_id": run.question_revision_id,
        "plan_id": run.plan_id,
        "plan_fingerprint": run.plan_fingerprint,
        "mode": run.mode,
        "historical_replay": (
            run.historical_replay.model_dump(mode="json")
            if run.historical_replay is not None
            else None
        ),
        "force_recompute": run.force_recompute,
        "retry_of_run_id": run.retry_of_run_id,
        "retry_reason": run.retry_reason,
    }


def _validate_hash(value: str, label: str) -> None:
    if not _is_hash(value):
        raise InvestigationError(f"Invalid {label}")


def _is_hash(value: str) -> bool:
    if len(value) != 64:
        return False
    try:
        int(value, 16)
    except ValueError:
        return False
    return True
