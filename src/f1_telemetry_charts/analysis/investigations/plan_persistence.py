"""Contained immutable persistence and local service for Analysis plans."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from pydantic import ValidationError

from .capabilities import AnalyticalCapabilityRegistry, built_in_capability_registry
from .models import Actor, AuthorityReference, MutationResult, MutationToken
from .persistence import (
    AnalysisIdentity,
    InvestigationConflictError,
    InvestigationError,
    InvestigationIntegrityError,
    InvestigationNotFoundError,
    InvestigationStore,
)
from .planner import DeterministicPlanner, compare_plan_currency
from .planning_models import AnalysisPlan, PLAN_SCHEMA_VERSION, PlanCurrency, PlanningRequest
from .serialization import atomic_write_json, canonical_json_bytes, opaque_id
from .service import InvestigationService


MAX_PLAN_BYTES = 32 * 1024 * 1024
_SESSION_DATASET_FIELDS = frozenset(
    {
        "metadata",
        "drivers",
        "laps",
        "telemetry",
        "timing",
        "timing_app",
        "weather",
        "session_status",
        "qualifying_segments",
        "practice_classification",
        "style",
        "track_geometry",
        "circuit_info",
        "provenance",
        "missing_data",
    }
)


class UnsupportedPlanVersionError(InvestigationConflictError):
    pass


class PlanStore:
    def __init__(
        self,
        analysis_root: Path | str,
        *,
        writer: Callable[[Path, Any], None] | None = None,
    ):
        self.investigations = InvestigationStore(analysis_root)
        self._writer = writer

    def relative_path(self, investigation_id: str, plan_id: str) -> str:
        _validate_plan_id(plan_id)
        self.investigations.record_path(investigation_id)
        return f"investigations/{investigation_id}/plans/{plan_id}/plan.json"

    def path(self, investigation_id: str, plan_id: str) -> Path:
        return self.investigations._contained_path(self.relative_path(investigation_id, plan_id))

    def save(self, plan: AnalysisPlan) -> AnalysisPlan:
        with self.investigations.mutation_lock():
            return self._save_locked(plan)

    def _save_locked(self, plan: AnalysisPlan) -> AnalysisPlan:
        identity = self.investigations.analysis_identity()
        if plan.analysis_id != identity.analysis_id:
            raise InvestigationIntegrityError("Plan belongs to another Analysis")
        record = self.investigations.load_record(plan.investigation_id)
        if record.analysis_id != plan.analysis_id:
            raise InvestigationIntegrityError("Plan belongs to another Investigation owner")
        question = next(
            (
                item
                for item in record.question_revisions
                if item.question_revision_id == plan.question_revision_id
            ),
            None,
        )
        if question is None or question.question_fingerprint != plan.question_fingerprint:
            raise InvestigationIntegrityError("Plan Question authority does not resolve exactly")
        target = self.path(plan.investigation_id, plan.plan_id)
        payload = plan.model_dump(mode="json")
        if target.exists():
            existing = self.load(plan.investigation_id, plan.plan_id)
            if canonical_json_bytes(existing) != canonical_json_bytes(plan):
                raise InvestigationIntegrityError("Plan ID collision or content-address mismatch")
            return existing
        if self._writer is None:
            atomic_write_json(target, payload, max_bytes=MAX_PLAN_BYTES)
        else:
            self._writer(target, payload)
        persisted = self.load(plan.investigation_id, plan.plan_id)
        if persisted != plan:
            raise InvestigationIntegrityError("Persisted plan changed on write")
        return persisted

    def load(self, investigation_id: str, plan_id: str) -> AnalysisPlan:
        path = self.path(investigation_id, plan_id)
        if not path.is_file():
            raise InvestigationNotFoundError(f"Plan does not exist: {plan_id}")
        if path.stat().st_size > MAX_PLAN_BYTES:
            raise InvestigationIntegrityError("Plan exceeds the configured size bound")
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise InvestigationIntegrityError("Plan is not valid JSON") from exc
        if raw.get("schema_version") != PLAN_SCHEMA_VERSION:
            raise UnsupportedPlanVersionError(
                f"Unsupported plan schema version: {raw.get('schema_version')!r}",
                next_safe_action="inspect_without_execution",
            )
        try:
            plan = AnalysisPlan.model_validate(raw)
        except ValidationError as exc:
            raise InvestigationIntegrityError(f"Invalid Analysis plan: {exc}") from exc
        if plan.investigation_id != investigation_id or plan.plan_id != plan_id:
            raise InvestigationIntegrityError("Plan path ownership does not match its content")
        return plan

    def list(
        self,
        investigation_id: str,
        *,
        cursor: str | None = None,
        limit: int = 50,
    ) -> tuple[tuple[AnalysisPlan, ...], str | None, int]:
        if limit < 1 or limit > 200:
            raise ValueError("Plan page limit must be between 1 and 200")
        root = self.investigations.record_path(investigation_id).parent / "plans"
        all_ids = sorted(
            path.parent.name for path in root.glob("plan-*/plan.json")
        ) if root.exists() else []
        ids = [plan_id for plan_id in all_ids if cursor is None or plan_id > cursor]
        page = ids[:limit]
        return (
            tuple(self.load(investigation_id, plan_id) for plan_id in page),
            page[-1] if len(ids) > limit else None,
            len(all_ids),
        )


class PlanAuthorityResolver:
    def __init__(self, store: PlanStore):
        self.store = store

    def validate_reference(self, reference: AuthorityReference, analysis_id: str) -> bool:
        if reference.authority_kind != "plan" or reference.relative_path is None:
            return False
        try:
            parts = Path(reference.relative_path).parts
            if len(parts) != 5 or parts[0] != "investigations" or parts[2] != "plans":
                return False
            plan = self.store.load(parts[1], reference.record_id)
        except (InvestigationError, OSError):
            return False
        return (
            parts[3] == plan.plan_id
            and parts[4] == "plan.json"
            and plan.analysis_id == analysis_id
            and plan.plan_fingerprint == reference.semantic_fingerprint
            and str(plan.schema_version) == reference.governing_version
            and plan.question_revision_id == reference.question_revision_id
        )

    def dependent_investigations(
        self, object_kind: str, object_id: str, analysis_id: str
    ) -> tuple[str, ...]:
        return ()


class PlanningService:
    def __init__(
        self,
        analysis_root: Path | str,
        *,
        registry: AnalyticalCapabilityRegistry | None = None,
        store: PlanStore | None = None,
        clock: Callable[[], datetime] | None = None,
    ):
        self.store = store or PlanStore(analysis_root)
        self.registry = registry or built_in_capability_registry()
        self.planner = DeterministicPlanner(self.registry)
        self._clock = clock or (lambda: datetime.now(timezone.utc))

    def inspect_capabilities(self, *, cursor: str | None = None, limit: int = 50):
        return self.registry.page(cursor=cursor, limit=limit)

    def preflight(self, request: PlanningRequest) -> AnalysisPlan:
        self._validate_ownership(request)
        return self.planner.preflight(request)

    def create_or_retrieve(self, request: PlanningRequest) -> AnalysisPlan:
        self._validate_ownership(request)
        return self.store.save(self.planner.create_plan(request))

    def retrieve(self, investigation_id: str, plan_id: str) -> AnalysisPlan:
        return self.store.load(investigation_id, plan_id)

    def currency(self, plan: AnalysisPlan, request: PlanningRequest) -> PlanCurrency:
        self._validate_ownership(request)
        return compare_plan_currency(plan, request, self.registry)

    def attach(
        self,
        investigation_id: str,
        plan_id: str,
        *,
        actor: Actor,
        token: MutationToken,
        reason: str,
    ) -> MutationResult:
        plan = self.store.load(investigation_id, plan_id)
        reference = AuthorityReference(
            authority_reference_id=opaque_id("aref"),
            authority_kind="plan",
            record_id=plan.plan_id,
            governing_version=str(plan.schema_version),
            semantic_fingerprint=plan.plan_fingerprint,
            question_revision_id=plan.question_revision_id,
            relative_path=self.store.relative_path(investigation_id, plan_id),
            attached_at=self._clock(),
            attached_by=actor,
        )
        service = InvestigationService(
            self.store.investigations.analysis_root,
            store=self.store.investigations,
            authority_resolver=PlanAuthorityResolver(self.store),
            clock=self._clock,
        )
        return service.attach_reference(
            investigation_id,
            reference=reference,
            actor=actor,
            token=token,
            reason=reason,
        )

    def _validate_ownership(self, request: PlanningRequest) -> None:
        identity = self.store.investigations.analysis_identity()
        if request.analysis_id != identity.analysis_id:
            raise InvestigationIntegrityError("Planning request belongs to another Analysis")
        record = self.store.investigations.load_record(request.investigation_id)
        question = next(
            (
                item
                for item in record.question_revisions
                if item.question_revision_id == request.question_revision_id
            ),
            None,
        )
        if question is None or question.question_fingerprint != request.question_fingerprint:
            raise InvestigationIntegrityError("Planning request Question authority is stale or foreign")
        if any(item.session_id not in identity.session_ids for item in request.snapshots):
            raise InvestigationIntegrityError("Planning request references a foreign session")
        if frozenset(request.enabled_extension_ids) != self.registry.enabled_extension_ids:
            raise InvestigationIntegrityError(
                "Planning request extension enablement does not match the registry"
            )
        analysis_path = self.store.investigations.analysis_root / "analysis.json"
        raw = json.loads(analysis_path.read_text(encoding="utf-8"))
        sessions = {
            item.get("session_id"): item
            for item in raw.get("sessions", [])
            if isinstance(item, dict)
        }
        schema_fields = _SESSION_DATASET_FIELDS
        for supplied in request.snapshots:
            session = sessions.get(supplied.session_id)
            persisted = session.get("snapshot") if isinstance(session, dict) else None
            if not isinstance(persisted, dict):
                if supplied.snapshot_id is not None or supplied.dataset_hash is not None:
                    raise InvestigationIntegrityError("Snapshot reference is not current")
                continue
            if (
                supplied.snapshot_id != persisted.get("snapshot_id")
                or supplied.dataset_hash != persisted.get("dataset_hash")
            ):
                raise InvestigationIntegrityError("Snapshot identity or dataset hash is stale")
            if not set(supplied.dataset_fields).issubset(schema_fields):
                raise InvestigationIntegrityError("Snapshot field inventory is invalid")
            persisted_coverage = persisted.get("coverage") or {}
            if supplied.coverage != persisted_coverage:
                raise InvestigationIntegrityError("Snapshot coverage summary is stale")
            session_config = session.get("session") or {}
            expected_metadata = {
                "session": session_config.get("session"),
                "event": session_config.get("event"),
                "season": session_config.get("season"),
                "source_type": persisted.get("source_type"),
                "cache_mode": persisted.get("cache_mode"),
                "framework_version": persisted.get("framework_version"),
            }
            if any(
                key not in expected_metadata or value != expected_metadata[key]
                for key, value in supplied.metadata.items()
            ) or supplied.metadata.get("session") != expected_metadata["session"]:
                raise InvestigationIntegrityError("Snapshot session metadata is stale")
            if supplied.quality != (persisted.get("quality") or {}):
                raise InvestigationIntegrityError("Snapshot quality summary is stale")


def _validate_plan_id(plan_id: str) -> None:
    if len(plan_id) != 69 or not plan_id.startswith("plan-"):
        raise InvestigationError("Invalid plan ID")
    try:
        int(plan_id[5:], 16)
    except ValueError as exc:
        raise InvestigationError("Invalid plan ID") from exc
