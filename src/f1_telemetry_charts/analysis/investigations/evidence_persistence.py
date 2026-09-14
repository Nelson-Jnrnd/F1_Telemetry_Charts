"""Contained immutable child persistence and stale-safe SPEC-018 graph index."""

from __future__ import annotations

import json
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator, TypeVar

from pydantic import BaseModel, ValidationError

from .evidence_models import (
    EVIDENCE_GRAPH_SCHEMA_VERSION,
    EvidenceGap,
    EvidenceItem,
    EvidenceRelationshipRevision,
    EvidenceScopeRevision,
    GapProposalSet,
    GraphPointer,
    HypothesisEvaluationRevision,
    HypothesisEvaluationTarget,
    InvestigationEvidenceGraph,
    graph_payload,
)
from .persistence import (
    InvestigationConflictError,
    InvestigationIntegrityError,
    InvestigationNotFoundError,
    InvestigationStore,
)
from .serialization import atomic_write_json, canonical_json_bytes, semantic_fingerprint


EvidenceRecord = (
    EvidenceItem
    | HypothesisEvaluationTarget
    | EvidenceRelationshipRevision
    | HypothesisEvaluationRevision
    | EvidenceScopeRevision
    | EvidenceGap
    | GapProposalSet
)
T = TypeVar("T", bound=BaseModel)
MAX_EVIDENCE_RECORD_BYTES = 32 * 1024 * 1024


class UnsupportedEvidenceVersionError(InvestigationConflictError):
    pass


class EvidenceStore:
    def __init__(self, analysis_root: Path | str):
        self.investigations = InvestigationStore(analysis_root)

    @property
    def root(self) -> Path:
        return self.investigations.analysis_root

    @contextmanager
    def mutation_lock(self) -> Iterator[None]:
        with self.investigations.mutation_lock():
            yield

    def graph_path(self, investigation_id: str) -> Path:
        self.investigations.record_path(investigation_id)
        return self.investigations._contained_path(
            f"investigations/{investigation_id}/evidence/graph.json"
        )

    def create_graph(
        self,
        investigation_id: str,
        question_revision_id: str,
    ) -> InvestigationEvidenceGraph:
        with self.mutation_lock():
            path = self.graph_path(investigation_id)
            if path.exists():
                graph = self.load_graph(investigation_id)
                if graph.question_revision_id != question_revision_id:
                    raise InvestigationConflictError(
                        "Evidence graph already belongs to another Question revision"
                    )
                return graph
            investigation = self.investigations.load_record(investigation_id)
            question = next(
                (
                    item
                    for item in investigation.question_revisions
                    if item.question_revision_id == question_revision_id
                ),
                None,
            )
            if question is None:
                raise InvestigationNotFoundError("Question revision does not exist")
            payload = {
                "analysis_id": investigation.analysis_id,
                "investigation_id": investigation_id,
                "question_revision_id": question_revision_id,
                "question_fingerprint": question.question_fingerprint,
                "record_revision": 1,
                "pointers": (),
                "current_target_ids": (),
                "current_relationship_revision_ids": (),
                "current_evaluation_ids": (),
                "current_gap_ids": (),
                "active_gap_ids": (),
                "current_proposal_set_ids": (),
                "candidate_sets": (),
                "integrity_status": "valid",
                "integrity_diagnostics": (),
            }
            graph = _make_graph(payload)
            atomic_write_json(path, graph, max_bytes=MAX_EVIDENCE_RECORD_BYTES)
            return self.load_graph(investigation_id)

    def load_graph(self, investigation_id: str) -> InvestigationEvidenceGraph:
        return self._load_model(
            self.graph_path(investigation_id),
            InvestigationEvidenceGraph,
            EVIDENCE_GRAPH_SCHEMA_VERSION,
            "Evidence graph",
        )

    def commit(
        self,
        graph: InvestigationEvidenceGraph,
        *,
        expected_revision: int,
        expected_fingerprint: str,
        children: tuple[EvidenceRecord, ...] = (),
    ) -> InvestigationEvidenceGraph:
        """Write immutable children first, then advance the sole mutable index."""
        with self.mutation_lock():
            current = self.load_graph(graph.investigation_id)
            if (
                current.record_revision != expected_revision
                or current.graph_fingerprint != expected_fingerprint
            ):
                raise InvestigationConflictError(
                    "Evidence graph changed; refresh before retrying",
                    current_revision=current.record_revision,
                    current_fingerprint=current.graph_fingerprint,
                    next_safe_action="refresh_evidence_graph",
                )
            if graph.record_revision != expected_revision + 1:
                raise InvestigationIntegrityError("Evidence graph revision must advance by one")
            if (
                graph.analysis_id != current.analysis_id
                or graph.investigation_id != current.investigation_id
                or graph.question_revision_id != current.question_revision_id
                or graph.question_fingerprint != current.question_fingerprint
            ):
                raise InvestigationIntegrityError("Evidence graph ownership is immutable")
            for child in children:
                self._write_immutable(child)
            atomic_write_json(
                self.graph_path(graph.investigation_id),
                graph,
                max_bytes=MAX_EVIDENCE_RECORD_BYTES,
            )
            return self.load_graph(graph.investigation_id)

    def pointer_for(self, record: EvidenceRecord) -> GraphPointer:
        kind, record_id, fingerprint, path = self._record_identity(record)
        return GraphPointer(
            record_kind=kind,
            record_id=record_id,
            relative_path=path.relative_to(self.root).as_posix(),
            record_fingerprint=fingerprint,
        )

    def load_pointer(self, graph: InvestigationEvidenceGraph, pointer: GraphPointer) -> EvidenceRecord:
        path = self.investigations._contained_path(pointer.relative_path)
        model = {
            "item": EvidenceItem,
            "target": HypothesisEvaluationTarget,
            "relationship": EvidenceRelationshipRevision,
            "evaluation": HypothesisEvaluationRevision,
            "scope": EvidenceScopeRevision,
            "gap": EvidenceGap,
            "proposal_set": GapProposalSet,
        }[pointer.record_kind]
        record = self._load_model(path, model, 1, pointer.record_kind)
        kind, record_id, fingerprint, _ = self._record_identity(record)
        if kind != pointer.record_kind or record_id != pointer.record_id:
            raise InvestigationIntegrityError("graph pointer identity does not match child")
        if fingerprint != pointer.record_fingerprint:
            raise InvestigationIntegrityError("graph pointer fingerprint does not match child")
        if getattr(record, "analysis_id", graph.analysis_id) != graph.analysis_id or getattr(
            record, "investigation_id", graph.investigation_id
        ) != graph.investigation_id:
            raise InvestigationIntegrityError("graph child belongs to another owner")
        return record

    def load_record(
        self, graph: InvestigationEvidenceGraph, record_kind: str, record_id: str
    ) -> EvidenceRecord:
        pointer = next(
            (
                item
                for item in graph.pointers
                if item.record_kind == record_kind and item.record_id == record_id
            ),
            None,
        )
        if pointer is None:
            raise InvestigationNotFoundError(f"Evidence {record_kind} does not exist")
        return self.load_pointer(graph, pointer)

    def inspect_integrity(
        self, graph: InvestigationEvidenceGraph
    ) -> tuple[str, tuple[str, ...]]:
        diagnostics: list[str] = []
        pointed_paths = {item.relative_path for item in graph.pointers}
        for pointer in graph.pointers:
            try:
                self.load_pointer(graph, pointer)
            except Exception as exc:  # diagnostics must retain every invalid pointer
                diagnostics.append(f"{pointer.record_kind}:{pointer.record_id}:{exc}")
        evidence_root = self.graph_path(graph.investigation_id).parent
        if evidence_root.exists():
            for path in sorted(evidence_root.rglob("*.json")):
                if path.name == "graph.json":
                    continue
                relative = path.relative_to(self.root).as_posix()
                if relative not in pointed_paths:
                    diagnostics.append(f"orphan:{relative}")
        diagnostics = diagnostics[:100]
        if any(item.startswith("orphan:") for item in diagnostics):
            status = "orphaned_children"
        elif diagnostics:
            status = "missing_children"
        else:
            status = "valid"
        return status, tuple(diagnostics)

    def _write_immutable(self, record: EvidenceRecord) -> None:
        _, _, _, path = self._record_identity(record)
        if path.exists():
            try:
                existing = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as exc:
                raise InvestigationIntegrityError(
                    f"immutable evidence record is unreadable: {exc}"
                ) from exc
            if canonical_json_bytes(existing) != canonical_json_bytes(record):
                raise InvestigationConflictError("immutable evidence record already exists with different content")
            return
        atomic_write_json(path, record, max_bytes=MAX_EVIDENCE_RECORD_BYTES)

    def _record_identity(
        self, record: EvidenceRecord
    ) -> tuple[str, str, str, Path]:
        investigation_id = getattr(record, "investigation_id", None)
        if not isinstance(investigation_id, str):
            raise InvestigationIntegrityError("evidence child is missing Investigation ownership")
        base = f"investigations/{investigation_id}/evidence"
        if isinstance(record, EvidenceItem):
            return "item", record.evidence_item_id, record.item_fingerprint, self.investigations._contained_path(f"{base}/items/{record.evidence_item_id}.json")
        if isinstance(record, HypothesisEvaluationTarget):
            return "target", record.target_id, record.target_fingerprint, self.investigations._contained_path(f"{base}/targets/{record.target_id}.json")
        if isinstance(record, EvidenceRelationshipRevision):
            return "relationship", record.relationship_revision_id, record.revision_fingerprint, self.investigations._contained_path(f"{base}/relationships/{record.relationship_id}/{record.relationship_revision_id}.json")
        if isinstance(record, HypothesisEvaluationRevision):
            return "evaluation", record.evaluation_id, record.evaluation_fingerprint, self.investigations._contained_path(f"{base}/evaluations/{record.evaluation_id}.json")
        if isinstance(record, EvidenceScopeRevision):
            return "scope", record.scope_revision_id, record.scope_fingerprint, self.investigations._contained_path(f"{base}/scopes/{record.scope_revision_id}.json")
        if isinstance(record, EvidenceGap):
            return "gap", record.gap_id, record.gap_fingerprint, self.investigations._contained_path(f"{base}/gaps/{record.gap_id}/gap.json")
        if isinstance(record, GapProposalSet):
            return "proposal_set", record.proposal_set_id, record.proposal_set_fingerprint, self.investigations._contained_path(f"{base}/gaps/{record.gap_id}/{record.proposal_set_id}.json")
        raise TypeError(f"unsupported evidence record: {type(record)!r}")

    @staticmethod
    def _load_model(path: Path, model: type[T], schema_version: int, label: str) -> T:
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError as exc:
            raise InvestigationNotFoundError(f"{label} does not exist") from exc
        except (OSError, json.JSONDecodeError) as exc:
            raise InvestigationIntegrityError(f"{label} is unreadable: {exc}") from exc
        if raw.get("schema_version") != schema_version:
            raise UnsupportedEvidenceVersionError(f"Unsupported {label} schema version")
        try:
            return model.model_validate(raw)
        except ValidationError as exc:
            raise InvestigationIntegrityError(f"{label} is invalid: {exc}") from exc


def _make_graph(payload: dict) -> InvestigationEvidenceGraph:
    payload = dict(payload)
    payload["graph_fingerprint"] = semantic_fingerprint(graph_payload(payload))
    return InvestigationEvidenceGraph.model_validate(payload)


def advance_graph(graph: InvestigationEvidenceGraph, **changes) -> InvestigationEvidenceGraph:
    payload = graph.model_dump(mode="json")
    payload.update(changes)
    payload["record_revision"] = graph.record_revision + 1
    payload.pop("graph_fingerprint", None)
    return _make_graph(payload)
