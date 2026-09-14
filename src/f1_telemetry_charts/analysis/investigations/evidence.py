"""Deterministic SPEC-018 evidence normalization and human-review services."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Iterable

from pydantic import BaseModel

from .evidence_models import (
    MAX_ACTIVE_GAPS,
    MAX_PAGE_SIZE,
    MAX_PROPOSALS_PER_EVALUATION,
    MAX_PROPOSALS_PER_GAP,
    CandidateEntry,
    CandidateSet,
    CompatibilityOutcome,
    Disposition,
    EvidenceAvailability,
    EvidenceComparisonBasis,
    EvidenceGap,
    EvidenceItem,
    EvidenceItemKind,
    EvidencePage,
    EvidenceRelationshipRevision,
    EvidenceRole,
    EvidenceScopeRevision,
    EvidenceScopeConfirmation,
    EvidenceScopeSelection,
    ExpectedObservationPredicate,
    GapKind,
    GapProposal,
    GapProposalSet,
    GapStopState,
    GraphInspection,
    HumanReviewDecision,
    HypothesisEvaluationRevision,
    HypothesisEvaluationTarget,
    InvestigationEvidenceGraph,
    Materiality,
    ProposalAcceptance,
    candidate_set_payload,
    evidence_item_payload,
    evaluation_payload,
    evaluation_target_payload,
    gap_payload,
    gap_proposal_payload,
    proposal_set_payload,
    relationship_identity_payload,
    relationship_revision_payload,
    scope_payload,
)
from .evidence_persistence import EvidenceRecord, EvidenceStore, advance_graph
from .execution_models import InvestigationRun, TaskResultEnvelope
from .execution_persistence import ExecutionStore
from .models import Actor
from .persistence import (
    InvestigationConflictError,
    InvestigationError,
    InvestigationIntegrityError,
    InvestigationNotFoundError,
)
from .planning_models import AnalysisPlan, FeasibilityDiagnostic, PlanningGoal, PlanningRequest
from .serialization import semantic_fingerprint


_DIRECTIONAL_ROLES = {"supports", "challenges", "contradicts"}
_CAUSAL_CLAIMS = {"causal", "intent", "counterfactual"}


class EvidenceEligibilityError(InvestigationError):
    def __init__(self, reasons: Iterable[str]):
        self.reasons = tuple(sorted(set(reasons)))
        super().__init__("Evidence action is not eligible: " + ", ".join(self.reasons))


@dataclass(frozen=True)
class RelationshipRule:
    rule_id: str
    rule_version: int
    item_kinds: tuple[EvidenceItemKind, ...]
    claim_kinds: tuple[str, ...]
    role: EvidenceRole
    materiality: Materiality
    reason_codes: tuple[str, ...]
    measurement_categories: tuple[str, ...] = ()
    requires_expected_observation: bool = False
    identification_capable_claim_kinds: tuple[str, ...] = ()
    availabilities: tuple[EvidenceAvailability, ...] = ()
    source_statuses: tuple[str, ...] = ()
    required_source_reason_codes: tuple[str, ...] = ()
    precedence: int = 100

    def applies(self, item: EvidenceItem, target: HypothesisEvaluationTarget) -> bool:
        return (
            item.item_kind in self.item_kinds
            and target.claim_kind in self.claim_kinds
            and (
                not self.measurement_categories
                or item.measurement_category in self.measurement_categories
            )
            and (
                not self.requires_expected_observation or bool(target.expected_observations)
            )
            and (not self.availabilities or item.availability in self.availabilities)
            and (not self.source_statuses or item.source.source_status in self.source_statuses)
            and (
                not self.required_source_reason_codes
                or bool(
                    set(self.required_source_reason_codes)
                    & set(item.source.source_reason_codes)
                )
            )
        )


class RelationshipRuleRegistry:
    def __init__(self, rules: Iterable[RelationshipRule] = ()):
        ordered = sorted(rules, key=lambda item: (item.precedence, item.rule_id, item.rule_version))
        identities = [(item.rule_id, item.rule_version) for item in ordered]
        if len(identities) != len(set(identities)):
            raise ValueError("relationship rule identities must be unique")
        self._rules = tuple(ordered)

    @property
    def rules(self) -> tuple[RelationshipRule, ...]:
        return self._rules


def built_in_f1_relationship_rule_registry() -> RelationshipRuleRegistry:
    """Finite safe proposal rules for the SPEC-019 catalogue.

    Directional rules are deliberately limited to available observations with
    an explicit expected observation. Provider confounders and unavailable
    evidence take separate non-directional paths and remain human reviewed.
    """
    all_claims = (
        "factual", "descriptive", "comparative", "causal", "intent", "counterfactual", "prediction"
    )
    return RelationshipRuleRegistry(
        (
            RelationshipRule(
                rule_id="f1.authoritative-fact-match", rule_version=1,
                item_kinds=("analytical_result",), claim_kinds=("factual",),
                role="supports", materiality="material", reason_codes=("authoritative_fact_match",),
                measurement_categories=("measured", "derived"), requires_expected_observation=True,
                availabilities=("available",),
                required_source_reason_codes=("exact_fact_match",),
                precedence=1,
            ),
            RelationshipRule(
                rule_id="f1.bounded-delta-direction", rule_version=1,
                item_kinds=("analytical_result",), claim_kinds=("comparative",),
                role="supports", materiality="material", reason_codes=("bounded_delta_direction",),
                measurement_categories=("measured", "derived"), requires_expected_observation=True,
                availabilities=("available",),
                required_source_reason_codes=("expected_direction_match",),
                precedence=2,
            ),
            RelationshipRule(
                rule_id="f1.descriptive-sample-alignment", rule_version=1,
                item_kinds=("analytical_result",), claim_kinds=("descriptive",),
                role="supports", materiality="material", reason_codes=("descriptive_sample_alignment",),
                measurement_categories=("descriptive", "derived"), requires_expected_observation=True,
                availabilities=("available",),
                required_source_reason_codes=("descriptive_alignment_match",),
                precedence=3,
            ),
            RelationshipRule(
                rule_id="f1.recorded-context-intersection", rule_version=1,
                item_kinds=("analytical_result",), claim_kinds=all_claims,
                role="contextualizes", materiality="supplementary", reason_codes=("recorded_context_intersection",),
                measurement_categories=("measured",), availabilities=("available", "partial"),
                precedence=4,
            ),
            RelationshipRule(
                rule_id="f1.provider-confounder", rule_version=1,
                item_kinds=("analytical_result",), claim_kinds=all_claims,
                role="confounds", materiality="material", reason_codes=("provider_confounder",),
                source_statuses=("confounded", "source_conflict"),
                precedence=5,
            ),
            RelationshipRule(
                rule_id="f1.required-evidence-insufficient", rule_version=1,
                item_kinds=("analytical_result", "availability_record", "operational_record"),
                claim_kinds=all_claims, role="insufficient", materiality="material",
                reason_codes=("required_evidence_insufficient",),
                availabilities=("partial", "unavailable", "not_identifiable", "operationally_missing"),
                precedence=6,
            ),
            RelationshipRule(
                rule_id="f1.causal-restraint", rule_version=1,
                item_kinds=("analytical_result", "availability_record"),
                claim_kinds=("causal", "intent", "counterfactual", "prediction"),
                role="insufficient", materiality="material", reason_codes=("causal_restraint",),
                precedence=7,
            ),
        )
    )


@dataclass(frozen=True)
class GapProposalRule:
    rule_id: str
    rule_version: int
    gap_kinds: tuple[GapKind, ...]
    capability_id: str
    capability_version: int
    result_type: str
    result_schema_version: int
    expected_observations: tuple[str, ...]
    directional_bearing: tuple[str, ...]
    resource_expectation: str
    required_inputs: tuple[str, ...] = ()
    limitations: tuple[str, ...] = ()


class GapProposalRuleRegistry:
    def __init__(self, rules: Iterable[GapProposalRule] = ()):
        ordered = sorted(
            rules,
            key=lambda item: (
                item.rule_id,
                item.rule_version,
                item.capability_id,
                item.capability_version,
            ),
        )
        identities = [
            (item.rule_id, item.rule_version, item.capability_id, item.capability_version)
            for item in ordered
        ]
        if len(identities) != len(set(identities)):
            raise ValueError("gap proposal rule identities must be unique")
        self._rules = tuple(ordered)

    @property
    def rules(self) -> tuple[GapProposalRule, ...]:
        return self._rules


class EvidenceService:
    def __init__(
        self,
        analysis_root: Path | str,
        *,
        relationship_rules: RelationshipRuleRegistry | None = None,
        gap_rules: GapProposalRuleRegistry | None = None,
        clock: Callable[[], datetime] | None = None,
    ):
        self.store = EvidenceStore(analysis_root)
        self.executions = ExecutionStore(analysis_root)
        self._configured_relationship_rules = relationship_rules
        self.relationship_rules = relationship_rules or RelationshipRuleRegistry()
        self.gap_rules = gap_rules or GapProposalRuleRegistry()
        self._clock = clock or (lambda: datetime.now(timezone.utc))

    def create_graph(
        self, investigation_id: str, question_revision_id: str
    ) -> InvestigationEvidenceGraph:
        return self.store.create_graph(investigation_id, question_revision_id)

    def normalize_result(
        self,
        investigation_id: str,
        question_revision_id: str,
        envelope: TaskResultEnvelope,
        comparison_basis: EvidenceComparisonBasis,
        *,
        source_relative_path: str,
    ) -> EvidenceItem:
        graph = self._graph(investigation_id, question_revision_id)
        if envelope.analysis_id != graph.analysis_id:
            raise InvestigationIntegrityError("result belongs to another Analysis")
        if envelope.session_id not in comparison_basis.session_ids:
            raise InvestigationIntegrityError("result session is outside its comparison basis")
        self._assert_source_fingerprint(
            source_relative_path, "envelope_fingerprint", envelope.envelope_fingerprint
        )
        availability = _result_availability(envelope.result.analytical_status)
        return self._normalize(
            graph,
            item_kind="analytical_result",
            availability=availability,
            source_type="result_envelope",
            source_id=envelope.result_id,
            source_fingerprint=envelope.envelope_fingerprint,
            source_schema_version=envelope.schema_version,
            source_status=envelope.result.analytical_status,
            source_reason_codes=(),
            source_relative_path=source_relative_path,
            comparison_basis=comparison_basis,
            measurement_category=envelope.result.measurement_category,
            limitations=tuple(envelope.result.limitations),
        )

    def normalize_feasibility(
        self,
        investigation_id: str,
        question_revision_id: str,
        plan: AnalysisPlan,
        diagnostic: FeasibilityDiagnostic,
        comparison_basis: EvidenceComparisonBasis,
        *,
        source_relative_path: str,
    ) -> EvidenceItem:
        graph = self._graph(investigation_id, question_revision_id)
        if (
            plan.analysis_id != graph.analysis_id
            or plan.investigation_id != investigation_id
            or plan.question_revision_id != question_revision_id
        ):
            raise InvestigationIntegrityError("feasibility record belongs to another authority")
        self._assert_source_fingerprint(
            source_relative_path, "plan_fingerprint", plan.plan_fingerprint
        )
        availability: EvidenceAvailability = (
            "not_identifiable"
            if diagnostic.state == "not_identifiable"
            else "unavailable"
            if diagnostic.state in {"unavailable", "needs_input"}
            else "partial"
        )
        return self._normalize(
            graph,
            item_kind="availability_record",
            availability=availability,
            source_type=(
                "non_identifiable_record"
                if diagnostic.state == "not_identifiable"
                else "feasibility_record"
            ),
            source_id=f"{plan.plan_id}:{diagnostic.affected_path}",
            source_fingerprint=semantic_fingerprint(
                {
                    "plan_fingerprint": plan.plan_fingerprint,
                    "diagnostic": diagnostic.model_dump(mode="json"),
                }
            ),
            source_schema_version=diagnostic.schema_version,
            source_status=diagnostic.state,
            source_reason_codes=(diagnostic.reason_code,),
            source_relative_path=source_relative_path,
            comparison_basis=comparison_basis,
            measurement_category="not_applicable",
            limitations=tuple(
                item for item in (diagnostic.limitation, diagnostic.detail) if item
            ),
        )

    def normalize_operational(
        self,
        investigation_id: str,
        question_revision_id: str,
        run: InvestigationRun,
        task_id: str,
        comparison_basis: EvidenceComparisonBasis,
        *,
        source_relative_path: str,
    ) -> EvidenceItem:
        graph = self._graph(investigation_id, question_revision_id)
        if (
            run.analysis_id != graph.analysis_id
            or run.investigation_id != investigation_id
            or run.question_revision_id != question_revision_id
        ):
            raise InvestigationIntegrityError("Run belongs to another evidence graph")
        task = next((item for item in run.tasks if item.task_id == task_id), None)
        if task is None:
            raise InvestigationNotFoundError("Run task does not exist")
        self._assert_source_fingerprint(
            source_relative_path, "record_fingerprint", run.record_fingerprint
        )
        if task.state in {"reused", "succeeded"}:
            raise EvidenceEligibilityError(("task_has_analytical_result",))
        reasons = tuple(
            item for item in (task.failure_code, *task.blocked_by_task_ids) if item
        ) or (f"task_{task.state}",)
        return self._normalize(
            graph,
            item_kind="operational_record",
            availability="operationally_missing",
            source_type="run_record",
            source_id=f"{run.run_id}:{task_id}",
            source_fingerprint=run.record_fingerprint,
            source_schema_version=run.schema_version,
            source_status=task.state,
            source_reason_codes=reasons,
            source_relative_path=source_relative_path,
            comparison_basis=comparison_basis,
            measurement_category="not_applicable",
            limitations=tuple(task.limitations),
        )

    def refresh_attached_runs(
        self,
        investigation_id: str,
        comparison_bases: dict[str, EvidenceComparisonBasis],
    ) -> InvestigationEvidenceGraph:
        """Normalize attached Run outcomes without making any review decision."""
        investigation = self.store.investigations.load_record(investigation_id)
        if investigation.current_question_revision_id is None:
            raise EvidenceEligibilityError(("missing_current_question",))
        graph = self._graph(investigation_id, investigation.current_question_revision_id)
        for reference in sorted(
            (
                item
                for item in investigation.authority_references
                if item.authority_kind == "run" and item.attachment_state == "active"
            ),
            key=lambda item: item.record_id,
        ):
            run = self.executions.load_run(investigation_id, reference.record_id)
            if run.terminal_fingerprint != reference.semantic_fingerprint:
                continue
            for task in sorted(run.tasks, key=lambda item: item.task_id):
                basis = comparison_bases.get(task.task_id)
                if basis is None:
                    continue
                if task.state in {"reused", "succeeded"} and task.reuse_key:
                    envelope = self.executions.load_result(task.reuse_key)
                    self.normalize_result(
                        investigation_id,
                        graph.question_revision_id,
                        envelope,
                        basis,
                        source_relative_path=self.executions.result_path(task.reuse_key)
                        .relative_to(self.store.root)
                        .as_posix(),
                    )
                else:
                    self.normalize_operational(
                        investigation_id,
                        graph.question_revision_id,
                        run,
                        task.task_id,
                        basis,
                        source_relative_path=self.executions.relative_run_path(
                            investigation_id, run.run_id
                        ),
                    )
        return self.store.load_graph(investigation_id)

    def confirm_target(
        self,
        investigation_id: str,
        question_revision_id: str,
        hypothesis_id: str,
        hypothesis_revision_id: str,
        *,
        claim_kind: str,
        comparison_basis: EvidenceComparisonBasis,
        expected_observations: tuple[ExpectedObservationPredicate, ...] = (),
        alternative_hypothesis_revision_ids: tuple[str, ...] = (),
        assumptions: tuple[str, ...] = (),
        known_unknowns: tuple[str, ...] = (),
        conditions: tuple[str, ...] = (),
        actor: Actor,
    ) -> HypothesisEvaluationTarget:
        _require_human(actor)
        graph = self._graph(investigation_id, question_revision_id)
        investigation = self.store.investigations.load_record(investigation_id)
        hypothesis = next(
            (item for item in investigation.hypotheses if item.hypothesis_id == hypothesis_id),
            None,
        )
        if hypothesis is None or not any(
            item.hypothesis_revision_id == hypothesis_revision_id
            for item in hypothesis.revisions
        ):
            raise InvestigationNotFoundError("Hypothesis revision does not exist")
        known_revisions = {
            revision.hypothesis_revision_id
            for item in investigation.hypotheses
            for revision in item.revisions
        }
        if not set(alternative_hypothesis_revision_ids).issubset(known_revisions):
            raise InvestigationIntegrityError("target references a foreign alternative")
        payload = {
            "analysis_id": graph.analysis_id,
            "investigation_id": investigation_id,
            "question_revision_id": graph.question_revision_id,
            "question_fingerprint": graph.question_fingerprint,
            "hypothesis_id": hypothesis_id,
            "hypothesis_revision_id": hypothesis_revision_id,
            "claim_kind": claim_kind,
            "comparison_basis": comparison_basis,
            "expected_observations": expected_observations,
            "alternative_hypothesis_revision_ids": tuple(sorted(alternative_hypothesis_revision_ids)),
            "assumptions": assumptions,
            "known_unknowns": known_unknowns,
            "conditions": conditions,
            "confirmed_by": actor.actor_id,
            "confirmed_at": self._now(),
        }
        fingerprint = semantic_fingerprint(evaluation_target_payload(payload))
        payload.update(target_id=f"target-{fingerprint}", target_fingerprint=fingerprint)
        target = HypothesisEvaluationTarget.model_validate(payload)
        existing = self._pointer_record(graph, "target", target.target_id)
        if existing is not None:
            return _as(existing, HypothesisEvaluationTarget)
        current_targets = [
            item
            for item in graph.current_target_ids
            if _as(self.store.load_record(graph, "target", item), HypothesisEvaluationTarget).hypothesis_id
            != hypothesis_id
        ]
        current_targets.append(target.target_id)
        self._commit_records(
            graph,
            (target,),
            current_target_ids=tuple(sorted(current_targets)),
            candidate_sets=tuple(
                item for item in graph.candidate_sets if item.target_id != target.target_id
            ),
        )
        return target

    def propose_manual_relationship(
        self,
        investigation_id: str,
        item_id: str,
        target_id: str,
        *,
        role: EvidenceRole,
        materiality: Materiality,
        reason_codes: tuple[str, ...],
        rationale: str,
        actor: Actor,
        compatibility: CompatibilityOutcome | None = None,
        validator_rule_id: str | None = None,
        validator_rule_version: int | None = None,
        expected_graph_revision: int | None = None,
        expected_graph_fingerprint: str | None = None,
    ) -> EvidenceRelationshipRevision:
        _require_human(actor)
        graph = self.store.load_graph(investigation_id)
        if (expected_graph_revision is None) != (expected_graph_fingerprint is None):
            raise ValueError("manual proposals require a complete optional graph expectation")
        if expected_graph_revision is not None and expected_graph_fingerprint is not None:
            self._expect_graph(
                graph, expected_graph_revision, expected_graph_fingerprint
            )
        item = _as(self.store.load_record(graph, "item", item_id), EvidenceItem)
        target = _as(self.store.load_record(graph, "target", target_id), HypothesisEvaluationTarget)
        outcome = _compatibility(item, target)
        if compatibility is not None and compatibility != outcome:
            raise EvidenceEligibilityError(("compatibility_outcome_mismatch",))
        if (validator_rule_id is None) != (validator_rule_version is None):
            raise ValueError("manual validator rule requires both ID and version")
        active_rules = self._active_relationship_rules(graph, target.question_revision_id)
        rule = next(
            (
                candidate
                for candidate in active_rules.rules
                if candidate.rule_id == validator_rule_id
                and candidate.rule_version == validator_rule_version
            ),
            None,
        )
        if validator_rule_id is not None and rule is None:
            raise EvidenceEligibilityError(("validator_rule_not_registered",))
        _validate_role(
            item,
            target,
            role,
            outcome,
            has_versioned_rule=rule is not None,
            identification_capable_claim_kinds=(
                rule.identification_capable_claim_kinds if rule else ()
            ),
        )
        relationship = self._new_relationship(
            graph,
            item,
            target,
            role=role,
            materiality=materiality,
            origin="analyst",
            rule=rule,
            analyst_rationale=rationale,
            compatibility=outcome,
            reason_codes=reason_codes,
        )
        self._commit_relationship(graph, relationship)
        return relationship

    def refresh_candidates(
        self, investigation_id: str, target_id: str
    ) -> CandidateSet:
        graph = self.store.load_graph(investigation_id)
        target = _as(self.store.load_record(graph, "target", target_id), HypothesisEvaluationTarget)
        items = sorted(self._records(graph, "item", EvidenceItem), key=lambda item: item.evidence_item_id)
        new_records: list[EvidenceRelationshipRevision] = []
        existing_current = self._current_relationships(graph)
        current_by_identity = {
            (item.evidence_item_id, item.target_id, item.rule_id, item.rule_version): item
            for item in existing_current
        }
        entries: list[CandidateEntry] = []
        active_rules = self._active_relationship_rules(graph, target.question_revision_id)
        for item in items:
            for rule in active_rules.rules:
                if not _basis_overlaps(item.comparison_basis, target.comparison_basis):
                    continue
                if not rule.applies(item, target):
                    continue
                outcome = _compatibility(item, target)
                try:
                    _validate_role(
                        item,
                        target,
                        rule.role,
                        outcome,
                        has_versioned_rule=True,
                        identification_capable_claim_kinds=rule.identification_capable_claim_kinds,
                    )
                except EvidenceEligibilityError as exc:
                    entries.append(
                        CandidateEntry(
                            evidence_item_id=item.evidence_item_id,
                            rule_id=rule.rule_id,
                            rule_version=rule.rule_version,
                            materiality=rule.materiality,
                            accounting_status="omitted",
                            reason_codes=exc.reasons,
                        )
                    )
                    continue
                key = (item.evidence_item_id, target.target_id, rule.rule_id, rule.rule_version)
                relationship = current_by_identity.get(key)
                if relationship is None:
                    relationship = self._new_relationship(
                        graph,
                        item,
                        target,
                        role=rule.role,
                        materiality=rule.materiality,
                        origin="deterministic_rule",
                        rule=rule,
                        analyst_rationale=None,
                        compatibility=outcome,
                        reason_codes=rule.reason_codes,
                    )
                    new_records.append(relationship)
                    existing_current.append(relationship)
                entries.append(
                    CandidateEntry(
                        evidence_item_id=item.evidence_item_id,
                        rule_id=rule.rule_id,
                        rule_version=rule.rule_version,
                        relationship_revision_id=relationship.relationship_revision_id,
                        materiality=relationship.materiality,
                        accounting_status=relationship.review_status,
                        reason_codes=relationship.reason_codes,
                    )
                )
        represented_relationships = {
            item.relationship_revision_id for item in entries if item.relationship_revision_id
        }
        for relationship in sorted(
            (
                item
                for item in existing_current
                if item.target_id == target_id
                and item.origin == "analyst"
                and item.relationship_revision_id not in represented_relationships
            ),
            key=lambda item: item.relationship_revision_id,
        ):
            entries.append(
                CandidateEntry(
                    evidence_item_id=relationship.evidence_item_id,
                    rule_id=relationship.rule_id or "analyst.manual",
                    rule_version=relationship.rule_version or 1,
                    relationship_revision_id=relationship.relationship_revision_id,
                    materiality=relationship.materiality,
                    accounting_status=relationship.review_status,
                    reason_codes=relationship.reason_codes,
                )
            )
        attached_run_ids = tuple(
            sorted(
                item.record_id
                for item in self.store.investigations.load_record(investigation_id).authority_references
                if item.authority_kind == "run" and item.attachment_state == "active"
            )
        )
        candidate_payload = {
            "target_id": target_id,
            "attached_run_ids": attached_run_ids,
            "entries": tuple(
                sorted(entries, key=lambda item: (item.evidence_item_id, item.rule_id, item.rule_version))
            ),
        }
        candidate_payload["candidate_set_fingerprint"] = semantic_fingerprint(
            candidate_set_payload(candidate_payload)
        )
        candidate_set = CandidateSet.model_validate(candidate_payload)
        candidate_sets = tuple(
            sorted(
                (item for item in graph.candidate_sets if item.target_id != target_id),
                key=lambda item: item.target_id,
            )
        ) + (candidate_set,)
        changes = {
            "candidate_sets": candidate_sets,
            "current_relationship_revision_ids": tuple(
                sorted(
                    {
                        *graph.current_relationship_revision_ids,
                        *(item.relationship_revision_id for item in new_records),
                    }
                )
            ),
        }
        self._commit_records(graph, tuple(new_records), **changes)
        return candidate_set

    def review_relationship(
        self,
        investigation_id: str,
        relationship_revision_id: str,
        *,
        decision: str,
        reason_codes: tuple[str, ...],
        rationale: str,
        actor: Actor,
        expected_graph_revision: int,
        expected_graph_fingerprint: str,
    ) -> EvidenceRelationshipRevision:
        _require_human(actor)
        if decision not in {"accepted", "rejected", "retired"}:
            raise ValueError("relationship decision must be accepted, rejected, or retired")
        graph = self.store.load_graph(investigation_id)
        self._expect_graph(graph, expected_graph_revision, expected_graph_fingerprint)
        current = _as(
            self.store.load_record(graph, "relationship", relationship_revision_id),
            EvidenceRelationshipRevision,
        )
        if current.relationship_revision_id not in graph.current_relationship_revision_ids:
            raise InvestigationConflictError("relationship revision is not current")
        if current.review_status != "proposed" and decision != "retired":
            raise EvidenceEligibilityError(("relationship_already_reviewed",))
        item = _as(self.store.load_record(graph, "item", current.evidence_item_id), EvidenceItem)
        target = _as(self.store.load_record(graph, "target", current.target_id), HypothesisEvaluationTarget)
        dependency = _relationship_dependency(item, target, current)
        review = HumanReviewDecision(
            reviewer_id=actor.actor_id,
            reviewed_at=self._now(),
            reason_codes=reason_codes,
            rationale=rationale,
            expected_graph_revision=expected_graph_revision,
            expected_graph_fingerprint=expected_graph_fingerprint,
            dependency_fingerprint=dependency,
        )
        payload = current.model_dump(mode="json")
        payload.update(
            parent_relationship_revision_id=current.relationship_revision_id,
            revision_number=current.revision_number + 1,
            review_status=decision,
            review=review,
            dependency_fingerprint=dependency,
        )
        payload.pop("relationship_revision_id", None)
        payload.pop("revision_fingerprint", None)
        fingerprint = semantic_fingerprint(relationship_revision_payload(payload))
        payload.update(
            relationship_revision_id=f"relrev-{fingerprint}",
            revision_fingerprint=fingerprint,
        )
        revised = EvidenceRelationshipRevision.model_validate(payload)
        current_ids = tuple(
            sorted(
                revised.relationship_revision_id if item == current.relationship_revision_id else item
                for item in graph.current_relationship_revision_ids
            )
        )
        candidate_sets = tuple(
            _replace_candidate_revision(item, current, revised) for item in graph.candidate_sets
        )
        self._commit_records(
            graph,
            (revised,),
            current_relationship_revision_ids=current_ids,
            candidate_sets=candidate_sets,
        )
        return revised

    def evaluate(
        self,
        investigation_id: str,
        target_id: str,
        *,
        disposition: Disposition,
        reason_codes: tuple[str, ...],
        rationale: str,
        conditions: tuple[str, ...] = (),
        limitations: tuple[str, ...] = (),
        actor: Actor,
        expected_graph_revision: int,
        expected_graph_fingerprint: str,
    ) -> HypothesisEvaluationRevision:
        _require_human(actor)
        graph = self.store.load_graph(investigation_id)
        self._expect_graph(graph, expected_graph_revision, expected_graph_fingerprint)
        target = _as(self.store.load_record(graph, "target", target_id), HypothesisEvaluationTarget)
        candidate = next((item for item in graph.candidate_sets if item.target_id == target_id), None)
        if candidate is None:
            raise EvidenceEligibilityError(("candidate_set_missing",))
        relationships = [item for item in self._current_relationships(graph) if item.target_id == target_id]
        evidence_items = {
            item.evidence_item_id: item for item in self._records(graph, "item", EvidenceItem)
        }
        reasons = _evaluation_eligibility(
            disposition, target, candidate, relationships, conditions, evidence_items
        )
        if reasons:
            raise EvidenceEligibilityError(reasons)
        accepted = tuple(
            sorted(item.relationship_revision_id for item in relationships if item.review_status == "accepted")
        )
        considered = tuple(
            sorted(
                item.relationship_revision_id
                for item in relationships
                if item.materiality == "material" and item.review_status in {"accepted", "rejected", "retired"}
            )
        )
        unresolved_supplementary = tuple(
            sorted(
                item.relationship_revision_id
                for item in relationships
                if item.materiality == "supplementary" and item.review_status == "proposed"
            )
        )
        dependency = semantic_fingerprint(
            {
                "target": target.target_fingerprint,
                "candidate_set": candidate.candidate_set_fingerprint,
                "relationships": [
                    (item.relationship_revision_id, item.dependency_fingerprint)
                    for item in sorted(relationships, key=lambda child: child.relationship_revision_id)
                ],
                "alternatives": target.alternative_hypothesis_revision_ids,
            }
        )
        payload = {
            "analysis_id": graph.analysis_id,
            "investigation_id": investigation_id,
            "target_id": target_id,
            "target_fingerprint": target.target_fingerprint,
            "candidate_set_fingerprint": candidate.candidate_set_fingerprint,
            "disposition": disposition,
            "reviewer_id": actor.actor_id,
            "reviewed_at": self._now(),
            "reason_codes": reason_codes,
            "rationale": rationale,
            "accepted_relationship_revision_ids": accepted,
            "considered_material_relationship_revision_ids": considered,
            "unresolved_supplementary_relationship_revision_ids": unresolved_supplementary,
            "conditions": conditions,
            "limitations": limitations,
            "alternative_hypothesis_revision_ids": target.alternative_hypothesis_revision_ids,
            "dependency_fingerprint": dependency,
        }
        fingerprint = semantic_fingerprint(evaluation_payload(payload))
        payload.update(evaluation_id=f"eval-{fingerprint}", evaluation_fingerprint=fingerprint)
        evaluation = HypothesisEvaluationRevision.model_validate(payload)
        current_evaluations = [
            item
            for item in graph.current_evaluation_ids
            if _as(self.store.load_record(graph, "evaluation", item), HypothesisEvaluationRevision).target_id
            != target_id
        ]
        current_evaluations.append(evaluation.evaluation_id)
        self._commit_records(
            graph,
            (evaluation,),
            current_evaluation_ids=tuple(sorted(current_evaluations)),
        )
        return evaluation

    def evaluation_eligibility(
        self,
        investigation_id: str,
        target_id: str,
        *,
        disposition: Disposition,
        conditions: tuple[str, ...] = (),
    ) -> tuple[str, ...]:
        """Return the exact structural blockers used by Evaluation validation."""
        graph = self.store.load_graph(investigation_id)
        target = _as(
            self.store.load_record(graph, "target", target_id),
            HypothesisEvaluationTarget,
        )
        candidate = next(
            (item for item in graph.candidate_sets if item.target_id == target_id),
            None,
        )
        if candidate is None:
            return ("candidate_set_missing",)
        relationships = [
            item
            for item in self._current_relationships(graph)
            if item.target_id == target_id
        ]
        evidence_items = {
            item.evidence_item_id: item
            for item in self._records(graph, "item", EvidenceItem)
        }
        return _evaluation_eligibility(
            disposition,
            target,
            candidate,
            relationships,
            conditions,
            evidence_items,
        )

    def create_scope(
        self,
        investigation_id: str,
        selections: tuple[EvidenceScopeSelection, ...],
        *,
        rationale: str,
        actor: Actor,
        expected_graph_revision: int,
        expected_graph_fingerprint: str,
        acknowledged_omitted_relationship_revision_ids: tuple[str, ...] = (),
    ) -> EvidenceScopeRevision:
        _require_human(actor)
        graph = self.store.load_graph(investigation_id)
        self._expect_graph(graph, expected_graph_revision, expected_graph_fingerprint)
        confirmation = self._scope_confirmation(graph, selections)
        reasons = list(confirmation.ineligibility_reasons)
        acknowledged = tuple(sorted(acknowledged_omitted_relationship_revision_ids))
        if len(acknowledged) != len(set(acknowledged)):
            reasons.append("scope_omission_acknowledgement_duplicate")
        if acknowledged != confirmation.omitted_adverse_relationship_revision_ids:
            reasons.append("scope_omission_acknowledgement_mismatch")
        if reasons:
            raise EvidenceEligibilityError(tuple(dict.fromkeys(reasons)))
        payload = {
            "analysis_id": graph.analysis_id,
            "investigation_id": investigation_id,
            "question_revision_id": graph.question_revision_id,
            "selections": selections,
            "confirmed_by": actor.actor_id,
            "confirmed_at": self._now(),
            "rationale": rationale,
            "acknowledged_omitted_relationship_revision_ids": acknowledged,
            "dependency_fingerprint": confirmation.dependency_fingerprint,
        }
        fingerprint = semantic_fingerprint(scope_payload(payload))
        payload.update(scope_revision_id=f"scope-{fingerprint}", scope_fingerprint=fingerprint)
        scope = EvidenceScopeRevision.model_validate(payload)
        self._commit_records(graph, (scope,), current_scope_revision_id=scope.scope_revision_id)
        return scope

    def preview_scope(
        self,
        investigation_id: str,
        selections: tuple[EvidenceScopeSelection, ...],
    ) -> EvidenceScopeConfirmation:
        """Return exact Scope eligibility and omissions without mutating authority."""
        graph = self.store.load_graph(investigation_id)
        return self._scope_confirmation(graph, selections)

    def _scope_confirmation(
        self,
        graph: InvestigationEvidenceGraph,
        selections: tuple[EvidenceScopeSelection, ...],
    ) -> EvidenceScopeConfirmation:
        reasons: list[str] = []
        target_ids: set[str] = set()
        dependency_records: list[tuple[str, str]] = []
        for selection in selections:
            item = _as(self.store.load_record(graph, "item", selection.evidence_item_id), EvidenceItem)
            relationship = _as(
                self.store.load_record(graph, "relationship", selection.relationship_revision_id),
                EvidenceRelationshipRevision,
            )
            if relationship.evidence_item_id != item.evidence_item_id:
                reasons.append("scope_relationship_item_mismatch")
            if relationship.review_status != "accepted":
                reasons.append("scope_relationship_not_accepted")
            if self.item_freshness(item) != "current" or self.relationship_freshness(graph, relationship) != "current":
                reasons.append("scope_selection_stale")
            target_ids.add(relationship.target_id)
            dependency_records.extend(
                ((item.evidence_item_id, item.item_fingerprint), (relationship.relationship_revision_id, relationship.revision_fingerprint))
            )
            required_limitations = {*item.limitations, *relationship.limitations}
            if not required_limitations.issubset(selection.retained_limitations):
                reasons.append("scope_limitations_not_retained")
            if selection.evaluation_id:
                evaluation = _as(
                    self.store.load_record(graph, "evaluation", selection.evaluation_id),
                    HypothesisEvaluationRevision,
                )
                if evaluation.target_id != relationship.target_id or self.evaluation_freshness(graph, evaluation) != "current":
                    reasons.append("scope_evaluation_stale_or_mismatched")
                if not set(evaluation.conditions).issubset(selection.retained_conditions):
                    reasons.append("scope_conditions_not_retained")
                if not set(evaluation.limitations).issubset(selection.retained_limitations):
                    reasons.append("scope_evaluation_limitations_not_retained")
                dependency_records.append((evaluation.evaluation_id, evaluation.evaluation_fingerprint))
        for target_id in target_ids:
            if self.readiness(graph, (target_id,)) != "ready_for_scope":
                reasons.append("target_not_ready_for_scope")
        selected_relationship_ids = {
            selection.relationship_revision_id for selection in selections
        }
        omitted_adverse = tuple(
            sorted(
                relationship.relationship_revision_id
                for relationship in self._current_relationships(graph)
                if relationship.target_id in target_ids
                and relationship.review_status == "accepted"
                and relationship.role in {"challenges", "contradicts", "confounds"}
                and relationship.relationship_revision_id not in selected_relationship_ids
            )
        )
        dependency = semantic_fingerprint(
            {"graph": graph.graph_fingerprint, "records": sorted(dependency_records)}
        )
        return EvidenceScopeConfirmation(
            investigation_id=graph.investigation_id,
            question_revision_id=graph.question_revision_id,
            selections=selections,
            omitted_adverse_relationship_revision_ids=omitted_adverse,
            dependency_fingerprint=dependency,
            eligible=not reasons,
            ineligibility_reasons=tuple(dict.fromkeys(reasons)),
        )

    def create_gap(
        self,
        investigation_id: str,
        evaluation_id: str,
        *,
        kind: GapKind,
        reason_codes: tuple[str, ...],
        relationship_revision_ids: tuple[str, ...] = (),
    ) -> EvidenceGap:
        graph = self.store.load_graph(investigation_id)
        evaluation = _as(
            self.store.load_record(graph, "evaluation", evaluation_id),
            HypothesisEvaluationRevision,
        )
        if self.evaluation_freshness(graph, evaluation) != "current":
            raise EvidenceEligibilityError(("evaluation_not_current",))
        active_for_evaluation = [
            _as(self.store.load_record(graph, "gap", item), EvidenceGap)
            for item in graph.active_gap_ids
        ]
        active_for_evaluation = [item for item in active_for_evaluation if item.evaluation_id == evaluation_id]
        if len(active_for_evaluation) >= MAX_ACTIVE_GAPS:
            raise EvidenceEligibilityError(("active_gap_limit_reached",))
        relationship_ids = {item.relationship_revision_id for item in self._current_relationships(graph)}
        if not set(relationship_revision_ids).issubset(relationship_ids):
            raise InvestigationIntegrityError("gap references a non-current relationship")
        payload = {
            "analysis_id": graph.analysis_id,
            "investigation_id": investigation_id,
            "target_id": evaluation.target_id,
            "evaluation_id": evaluation_id,
            "relationship_revision_ids": tuple(sorted(relationship_revision_ids)),
            "kind": kind,
            "reason_codes": reason_codes,
            "stop_state": "awaiting_human",
            "dependency_fingerprint": semantic_fingerprint(
                {
                    "evaluation": evaluation.evaluation_fingerprint,
                    "relationships": sorted(relationship_revision_ids),
                }
            ),
        }
        fingerprint = semantic_fingerprint(gap_payload(payload))
        payload.update(gap_id=f"gap-{fingerprint}", gap_fingerprint=fingerprint)
        gap = EvidenceGap.model_validate(payload)
        existing = self._pointer_record(graph, "gap", gap.gap_id)
        if existing is not None:
            return _as(existing, EvidenceGap)
        self._commit_records(
            graph,
            (gap,),
            current_gap_ids=tuple(sorted((*graph.current_gap_ids, gap.gap_id))),
            active_gap_ids=tuple(sorted((*graph.active_gap_ids, gap.gap_id))),
        )
        return gap

    def stop_gap(
        self,
        investigation_id: str,
        gap_id: str,
        *,
        stop_state: Literal["resolved", "analyst_stopped"],
        rationale: str,
        actor: Actor,
        expected_graph_revision: int,
        expected_graph_fingerprint: str,
    ) -> EvidenceGap:
        _require_human(actor)
        graph = self.store.load_graph(investigation_id)
        self._expect_graph(graph, expected_graph_revision, expected_graph_fingerprint)
        gap = _as(self.store.load_record(graph, "gap", gap_id), EvidenceGap)
        if gap_id not in graph.active_gap_ids:
            raise EvidenceEligibilityError(("gap_not_active",))
        payload = gap.model_dump(mode="json")
        payload.update(
            stop_state=stop_state,
            stopped_by=actor.actor_id,
            stopped_at=self._now(),
            stop_rationale=rationale,
        )
        payload.pop("gap_id", None)
        payload.pop("gap_fingerprint", None)
        fingerprint = semantic_fingerprint(gap_payload(payload))
        payload.update(gap_id=f"gap-{fingerprint}", gap_fingerprint=fingerprint)
        stopped = EvidenceGap.model_validate(payload)
        self._commit_records(
            graph,
            (stopped,),
            current_gap_ids=tuple(
                sorted(stopped.gap_id if item == gap_id else item for item in graph.current_gap_ids)
            ),
            active_gap_ids=tuple(item for item in graph.active_gap_ids if item != gap_id),
        )
        return stopped

    def generate_gap_proposals(
        self, investigation_id: str, evaluation_id: str
    ) -> tuple[GapProposalSet, ...]:
        graph = self.store.load_graph(investigation_id)
        evaluation = _as(
            self.store.load_record(graph, "evaluation", evaluation_id),
            HypothesisEvaluationRevision,
        )
        if self.evaluation_freshness(graph, evaluation) != "current":
            raise EvidenceEligibilityError(("evaluation_not_current",))
        gaps = sorted(
            (
                _as(self.store.load_record(graph, "gap", item), EvidenceGap)
                for item in graph.active_gap_ids
                if _as(self.store.load_record(graph, "gap", item), EvidenceGap).evaluation_id
                == evaluation_id
            ),
            key=lambda item: (item.kind, item.gap_id),
        )[:MAX_ACTIVE_GAPS]
        records: list[EvidenceRecord] = []
        proposal_sets: list[GapProposalSet] = []
        replacement_gaps: dict[str, str] = {}
        remaining = MAX_PROPOSALS_PER_EVALUATION
        for gap in gaps:
            eligible_rules = [item for item in self.gap_rules.rules if gap.kind in item.gap_kinds]
            limit = min(MAX_PROPOSALS_PER_GAP, remaining)
            proposals = tuple(
                self._gap_proposal(graph, gap, evaluation, rule)
                for rule in eligible_rules[:limit]
            )
            remaining -= len(proposals)
            truncated = len(eligible_rules) > len(proposals)
            set_payload = {
                "analysis_id": graph.analysis_id,
                "investigation_id": investigation_id,
                "gap_id": gap.gap_id,
                "evaluation_id": evaluation_id,
                "proposals": proposals,
                "eligible_total": len(eligible_rules),
                "truncated": truncated,
                "generated_at": self._now(),
                "accepted": (),
            }
            set_fingerprint = semantic_fingerprint(proposal_set_payload(set_payload))
            set_payload.update(
                proposal_set_id=f"propset-{set_fingerprint}",
                proposal_set_fingerprint=set_fingerprint,
            )
            proposal_set = GapProposalSet.model_validate(set_payload)
            proposal_sets.append(proposal_set)
            records.append(proposal_set)
            if not eligible_rules:
                system_gap = self._system_gap_state(gap, "no_registered_capability")
                records.append(system_gap)
                replacement_gaps[gap.gap_id] = system_gap.gap_id
            elif truncated:
                system_gap = self._system_gap_state(gap, "proposal_limit_reached")
                records.append(system_gap)
                replacement_gaps[gap.gap_id] = system_gap.gap_id
        current_ids = tuple(
            sorted(
                {
                    *graph.current_proposal_set_ids,
                    *(item.proposal_set_id for item in proposal_sets),
                }
            )
        )
        self._commit_records(
            graph,
            tuple(records),
            current_proposal_set_ids=current_ids,
            current_gap_ids=tuple(
                sorted(replacement_gaps.get(item, item) for item in graph.current_gap_ids)
            ),
            active_gap_ids=tuple(
                item for item in graph.active_gap_ids if item not in replacement_gaps
            ),
        )
        return tuple(proposal_sets)

    def accept_gap_proposal(
        self,
        investigation_id: str,
        proposal_set_id: str,
        proposal_id: str,
        *,
        actor: Actor,
        rationale: str,
        expected_graph_revision: int,
        expected_graph_fingerprint: str,
    ) -> PlanningRequest:
        _require_human(actor)
        graph = self.store.load_graph(investigation_id)
        self._expect_graph(graph, expected_graph_revision, expected_graph_fingerprint)
        proposal_set = _as(
            self.store.load_record(graph, "proposal_set", proposal_set_id), GapProposalSet
        )
        if proposal_set_id not in graph.current_proposal_set_ids:
            raise EvidenceEligibilityError(("proposal_set_not_current",))
        proposal = next((item for item in proposal_set.proposals if item.proposal_id == proposal_id), None)
        if proposal is None:
            raise InvestigationNotFoundError("gap proposal does not exist")
        request = PlanningRequest(
            analysis_id=graph.analysis_id,
            investigation_id=investigation_id,
            question_revision_id=graph.question_revision_id,
            question_fingerprint=graph.question_fingerprint,
            goals=(
                PlanningGoal(
                    goal_id=proposal.goal_id,
                    result_type=proposal.result_type,
                    result_schema_version=proposal.result_schema_version,
                    session_id=proposal.session_id,
                    origin="analyst_selection",
                    pinned_capability_id=proposal.capability_id,
                    pinned_capability_version=proposal.capability_version,
                ),
            ),
        )
        acceptance = ProposalAcceptance(
            proposal_id=proposal_id,
            accepted_by=actor.actor_id,
            accepted_at=self._now(),
            rationale=rationale,
            planning_request_fingerprint=semantic_fingerprint(request.model_dump(mode="json")),
        )
        payload = proposal_set.model_dump(mode="json")
        payload["accepted"] = tuple((*proposal_set.accepted, acceptance))
        payload.pop("proposal_set_id", None)
        payload.pop("proposal_set_fingerprint", None)
        fingerprint = semantic_fingerprint(proposal_set_payload(payload))
        payload.update(proposal_set_id=f"propset-{fingerprint}", proposal_set_fingerprint=fingerprint)
        accepted_set = GapProposalSet.model_validate(payload)
        self._commit_records(
            graph,
            (accepted_set,),
            current_proposal_set_ids=tuple(
                sorted(
                    accepted_set.proposal_set_id if item == proposal_set_id else item
                    for item in graph.current_proposal_set_ids
                )
            ),
        )
        return request

    def inspect(self, investigation_id: str) -> GraphInspection:
        graph = self.store.load_graph(investigation_id)
        integrity_status, integrity_diagnostics = self.store.inspect_integrity(graph)
        freshness: dict[str, str] = {}
        for item in self._records(graph, "item", EvidenceItem):
            freshness[item.evidence_item_id] = self.item_freshness(item)
        for item in self._records(graph, "relationship", EvidenceRelationshipRevision):
            freshness[item.relationship_revision_id] = self.relationship_freshness(graph, item)
        for item in self._records(graph, "evaluation", HypothesisEvaluationRevision):
            freshness[item.evaluation_id] = self.evaluation_freshness(graph, item)
        for item in self._records(graph, "scope", EvidenceScopeRevision):
            freshness[item.scope_revision_id] = self.scope_freshness(graph, item)
        return GraphInspection(
            graph=graph,
            readiness=("stale" if integrity_status != "valid" else self.readiness(graph)),
            freshness=dict(sorted(freshness.items())[:MAX_PAGE_SIZE]),
            integrity_status=integrity_status,
            integrity_diagnostics=integrity_diagnostics,
            total_count=len(graph.pointers),
        )

    def page(
        self,
        investigation_id: str,
        *,
        record_kind: str | None = None,
        cursor: str | None = None,
        limit: int = 50,
    ) -> EvidencePage:
        if limit < 1 or limit > MAX_PAGE_SIZE:
            raise ValueError("evidence page limit must be between 1 and 100")
        graph = self.store.load_graph(investigation_id)
        pointers = sorted(
            (
                item for item in graph.pointers if record_kind is None or item.record_kind == record_kind
            ),
            key=lambda item: (item.record_kind, item.record_id),
        )
        start = 0
        if cursor:
            keys = [f"{item.record_kind}:{item.record_id}" for item in pointers]
            if cursor not in keys:
                raise ValueError("invalid evidence cursor")
            start = keys.index(cursor) + 1
        selected = pointers[start : start + limit]
        items = tuple(
            self.store.load_pointer(graph, item).model_dump(mode="json") for item in selected
        )
        next_cursor = None
        if start + len(selected) < len(pointers) and selected:
            next_cursor = f"{selected[-1].record_kind}:{selected[-1].record_id}"
        return EvidencePage(items=items, total_count=len(pointers), next_cursor=next_cursor)

    def item_freshness(self, item: EvidenceItem) -> str:
        try:
            path = self.store.investigations._contained_path(item.source.relative_path)
            raw = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return "missing"
        except (OSError, json.JSONDecodeError):
            return "invalid"
        actual = _source_fingerprint(item, raw)
        return "current" if actual == item.source.source_fingerprint else "outdated"

    def relationship_freshness(
        self, graph: InvestigationEvidenceGraph, relationship: EvidenceRelationshipRevision
    ) -> str:
        if relationship.relationship_revision_id not in graph.current_relationship_revision_ids:
            return "outdated"
        try:
            item = _as(self.store.load_record(graph, "item", relationship.evidence_item_id), EvidenceItem)
            target = _as(self.store.load_record(graph, "target", relationship.target_id), HypothesisEvaluationTarget)
        except InvestigationError:
            return "missing"
        if self.item_freshness(item) != "current" or target.target_id not in graph.current_target_ids:
            return "outdated"
        return (
            "current"
            if relationship.dependency_fingerprint == _relationship_dependency(item, target, relationship)
            else "outdated"
        )

    def evaluation_freshness(
        self, graph: InvestigationEvidenceGraph, evaluation: HypothesisEvaluationRevision
    ) -> str:
        if evaluation.evaluation_id not in graph.current_evaluation_ids:
            return "outdated"
        try:
            target = _as(self.store.load_record(graph, "target", evaluation.target_id), HypothesisEvaluationTarget)
        except InvestigationError:
            return "missing"
        candidate = next((item for item in graph.candidate_sets if item.target_id == evaluation.target_id), None)
        relationships = [item for item in self._current_relationships(graph) if item.target_id == evaluation.target_id]
        if candidate is None or any(self.relationship_freshness(graph, item) != "current" for item in relationships):
            return "outdated"
        dependency = semantic_fingerprint(
            {
                "target": target.target_fingerprint,
                "candidate_set": candidate.candidate_set_fingerprint,
                "relationships": [
                    (item.relationship_revision_id, item.dependency_fingerprint)
                    for item in sorted(relationships, key=lambda child: child.relationship_revision_id)
                ],
                "alternatives": target.alternative_hypothesis_revision_ids,
            }
        )
        return "current" if dependency == evaluation.dependency_fingerprint else "outdated"

    def scope_freshness(
        self, graph: InvestigationEvidenceGraph, scope: EvidenceScopeRevision
    ) -> str:
        if graph.current_scope_revision_id != scope.scope_revision_id:
            return "outdated"
        for selection in scope.selections:
            try:
                item = _as(self.store.load_record(graph, "item", selection.evidence_item_id), EvidenceItem)
                relationship = _as(
                    self.store.load_record(graph, "relationship", selection.relationship_revision_id),
                    EvidenceRelationshipRevision,
                )
            except InvestigationError:
                return "missing"
            if self.item_freshness(item) != "current" or self.relationship_freshness(graph, relationship) != "current":
                return "outdated"
            if selection.evaluation_id:
                try:
                    evaluation = _as(
                        self.store.load_record(graph, "evaluation", selection.evaluation_id),
                        HypothesisEvaluationRevision,
                    )
                except InvestigationError:
                    return "missing"
                if self.evaluation_freshness(graph, evaluation) != "current":
                    return "outdated"
        return "current"

    def readiness(
        self, graph: InvestigationEvidenceGraph, target_ids: tuple[str, ...] | None = None
    ) -> str:
        selected = set(target_ids or graph.current_target_ids)
        if graph.integrity_status != "valid":
            return "stale"
        relationships = [item for item in self._current_relationships(graph) if item.target_id in selected]
        if any(self.relationship_freshness(graph, item) != "current" for item in relationships):
            return "stale"
        if any(item.materiality == "material" and item.review_status == "proposed" for item in relationships):
            return "needs_review"
        evaluations = [
            item
            for item in self._records(graph, "evaluation", HypothesisEvaluationRevision)
            if item.evaluation_id in graph.current_evaluation_ids and item.target_id in selected
        ]
        if selected and {item.target_id for item in evaluations} != selected:
            return "needs_review"
        if any(self.evaluation_freshness(graph, item) != "current" for item in evaluations):
            return "stale"
        return "ready_for_scope" if selected else "needs_review"

    def _normalize(self, graph: InvestigationEvidenceGraph, **values) -> EvidenceItem:
        from .evidence_models import EvidenceSourceReference

        payload = {
            "analysis_id": graph.analysis_id,
            "investigation_id": graph.investigation_id,
            "question_revision_id": graph.question_revision_id,
            "question_fingerprint": graph.question_fingerprint,
            "item_kind": values["item_kind"],
            "availability": values["availability"],
            "source": EvidenceSourceReference(
                source_type=values["source_type"],
                source_id=values["source_id"],
                source_fingerprint=values["source_fingerprint"],
                source_schema_version=values["source_schema_version"],
                source_status=values["source_status"],
                source_reason_codes=tuple(values["source_reason_codes"]),
                relative_path=values["source_relative_path"],
            ),
            "comparison_basis": values["comparison_basis"],
            "measurement_category": values["measurement_category"],
            "limitations": tuple(values["limitations"]),
        }
        fingerprint = semantic_fingerprint(evidence_item_payload(payload))
        payload.update(evidence_item_id=f"evi-{fingerprint}", item_fingerprint=fingerprint)
        item = EvidenceItem.model_validate(payload)
        existing = self._pointer_record(graph, "item", item.evidence_item_id)
        if existing is not None:
            return _as(existing, EvidenceItem)
        affected_targets = {
            target.target_id
            for target in self._records(graph, "target", HypothesisEvaluationTarget)
            if target.target_id in graph.current_target_ids
            and _basis_overlaps(item.comparison_basis, target.comparison_basis)
        }
        self._commit_records(
            graph,
            (item,),
            candidate_sets=tuple(
                candidate
                for candidate in graph.candidate_sets
                if candidate.target_id not in affected_targets
            ),
        )
        return item

    def _new_relationship(
        self,
        graph: InvestigationEvidenceGraph,
        item: EvidenceItem,
        target: HypothesisEvaluationTarget,
        *,
        role: EvidenceRole,
        materiality: Materiality,
        origin: str,
        rule: RelationshipRule | None,
        analyst_rationale: str | None,
        compatibility: CompatibilityOutcome,
        reason_codes: tuple[str, ...],
    ) -> EvidenceRelationshipRevision:
        identity = {
            "investigation_id": graph.investigation_id,
            "evidence_item_id": item.evidence_item_id,
            "target_id": target.target_id,
        }
        relationship_id = f"rel-{semantic_fingerprint(relationship_identity_payload(identity))}"
        dependency = semantic_fingerprint(
            {
                "item": item.item_fingerprint,
                "target": target.target_fingerprint,
                "basis": item.comparison_basis.model_dump(mode="json"),
                "rule": (rule.rule_id, rule.rule_version) if rule else None,
                "role": role,
                "rationale": analyst_rationale,
            }
        )
        existing_revisions = [
            child
            for child in self._records(graph, "relationship", EvidenceRelationshipRevision)
            if child.relationship_id == relationship_id
        ]
        parent = max(existing_revisions, key=lambda child: child.revision_number) if existing_revisions else None
        payload = {
            "relationship_id": relationship_id,
            "parent_relationship_revision_id": parent.relationship_revision_id if parent else None,
            "revision_number": (parent.revision_number + 1) if parent else 1,
            "analysis_id": graph.analysis_id,
            "investigation_id": graph.investigation_id,
            "evidence_item_id": item.evidence_item_id,
            "evidence_item_fingerprint": item.item_fingerprint,
            "target_id": target.target_id,
            "target_fingerprint": target.target_fingerprint,
            "role": role,
            "materiality": materiality,
            "origin": origin,
            "rule_id": rule.rule_id if rule else None,
            "rule_version": rule.rule_version if rule else None,
            "analyst_rationale": analyst_rationale,
            "comparison_basis": item.comparison_basis,
            "compatibility": compatibility,
            "measurement_category": item.measurement_category,
            "limitations": item.limitations,
            "reason_codes": reason_codes,
            "review_status": "proposed",
            "review": None,
            "dependency_fingerprint": dependency,
        }
        fingerprint = semantic_fingerprint(relationship_revision_payload(payload))
        payload.update(
            relationship_revision_id=f"relrev-{fingerprint}",
            revision_fingerprint=fingerprint,
        )
        return EvidenceRelationshipRevision.model_validate(payload)

    def _commit_relationship(
        self, graph: InvestigationEvidenceGraph, relationship: EvidenceRelationshipRevision
    ) -> InvestigationEvidenceGraph:
        current = [
            item
            for item in graph.current_relationship_revision_ids
            if _as(self.store.load_record(graph, "relationship", item), EvidenceRelationshipRevision).relationship_id
            != relationship.relationship_id
        ]
        current.append(relationship.relationship_revision_id)
        return self._commit_records(
            graph,
            (relationship,),
            current_relationship_revision_ids=tuple(sorted(current)),
        )

    def _commit_records(
        self,
        graph: InvestigationEvidenceGraph,
        records: tuple[EvidenceRecord, ...],
        **changes,
    ) -> InvestigationEvidenceGraph:
        pointers = list(graph.pointers)
        known = {(item.record_kind, item.record_id) for item in pointers}
        for record in records:
            pointer = self.store.pointer_for(record)
            if (pointer.record_kind, pointer.record_id) not in known:
                pointers.append(pointer)
                known.add((pointer.record_kind, pointer.record_id))
        changed = bool(records) or any(
            graph.model_dump(mode="json").get(key) != _json_value(value)
            for key, value in changes.items()
        )
        if not changed:
            return graph
        updated = advance_graph(
            graph,
            pointers=tuple(sorted(pointers, key=lambda item: (item.record_kind, item.record_id))),
            **changes,
        )
        return self.store.commit(
            updated,
            expected_revision=graph.record_revision,
            expected_fingerprint=graph.graph_fingerprint,
            children=records,
        )

    def _graph(self, investigation_id: str, question_revision_id: str) -> InvestigationEvidenceGraph:
        try:
            return self.store.load_graph(investigation_id)
        except InvestigationNotFoundError:
            return self.store.create_graph(investigation_id, question_revision_id)

    def _active_relationship_rules(
        self, graph: InvestigationEvidenceGraph, question_revision_id: str
    ) -> RelationshipRuleRegistry:
        if self._configured_relationship_rules is not None:
            return self._configured_relationship_rules
        investigation = self.store.investigations.load_record(graph.investigation_id)
        question = next(
            (
                item
                for item in investigation.question_revisions
                if item.question_revision_id == question_revision_id
            ),
            None,
        )
        if question is None or question.content.catalogue_template_id is None:
            return self.relationship_rules
        from .catalogue import built_in_question_catalogue

        try:
            descriptor = built_in_question_catalogue().get(
                question.content.catalogue_template_id,
                int(question.content.catalogue_template_version or "0"),
            )
        except (KeyError, ValueError):
            return self.relationship_rules
        allowed = set(descriptor.relationship_rule_ids)
        return RelationshipRuleRegistry(
            rule
            for rule in built_in_f1_relationship_rule_registry().rules
            if rule.rule_id in allowed
        )

    def _records(self, graph, kind: str, model):
        return tuple(
            _as(self.store.load_pointer(graph, pointer), model)
            for pointer in graph.pointers
            if pointer.record_kind == kind
        )

    def _pointer_record(self, graph, kind: str, record_id: str):
        try:
            return self.store.load_record(graph, kind, record_id)
        except InvestigationNotFoundError:
            return None

    def _current_relationships(self, graph) -> list[EvidenceRelationshipRevision]:
        return [
            _as(self.store.load_record(graph, "relationship", item), EvidenceRelationshipRevision)
            for item in graph.current_relationship_revision_ids
        ]

    def _expect_graph(self, graph, revision: int, fingerprint: str) -> None:
        if graph.record_revision != revision or graph.graph_fingerprint != fingerprint:
            raise InvestigationConflictError(
                "Evidence graph changed; refresh before retrying",
                current_revision=graph.record_revision,
                current_fingerprint=graph.graph_fingerprint,
                next_safe_action="refresh_evidence_graph",
            )

    def _gap_proposal(self, graph, gap, evaluation, rule: GapProposalRule) -> GapProposal:
        target = _as(self.store.load_record(graph, "target", evaluation.target_id), HypothesisEvaluationTarget)
        payload = {
            "gap_id": gap.gap_id,
            "affected_alternative_hypothesis_revision_ids": target.alternative_hypothesis_revision_ids,
            "goal_id": f"gap-{gap.kind}-{rule.capability_id}",
            "result_type": rule.result_type,
            "result_schema_version": rule.result_schema_version,
            "capability_id": rule.capability_id,
            "capability_version": rule.capability_version,
            "session_id": target.comparison_basis.session_ids[0],
            "required_inputs": rule.required_inputs,
            "expected_observations": rule.expected_observations,
            "directional_bearing": rule.directional_bearing,
            "resource_expectation": rule.resource_expectation,
            "limitations": rule.limitations,
            "proposal_rule_id": rule.rule_id,
            "proposal_rule_version": rule.rule_version,
        }
        fingerprint = semantic_fingerprint(gap_proposal_payload(payload))
        payload.update(proposal_id=f"proposal-{fingerprint}", proposal_fingerprint=fingerprint)
        return GapProposal.model_validate(payload)

    def _system_gap_state(self, gap: EvidenceGap, state: GapStopState) -> EvidenceGap:
        payload = gap.model_dump(mode="json")
        payload["stop_state"] = state
        payload.pop("gap_id", None)
        payload.pop("gap_fingerprint", None)
        fingerprint = semantic_fingerprint(gap_payload(payload))
        payload.update(gap_id=f"gap-{fingerprint}", gap_fingerprint=fingerprint)
        return EvidenceGap.model_validate(payload)

    def _now(self) -> datetime:
        value = self._clock()
        if value.tzinfo is None:
            raise ValueError("evidence clock must return an aware datetime")
        return value

    def _assert_source_fingerprint(
        self, relative_path: str, fingerprint_field: str, expected: str
    ) -> None:
        try:
            path = self.store.investigations._contained_path(relative_path)
            raw = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError as exc:
            raise InvestigationNotFoundError("evidence source does not exist") from exc
        except (OSError, json.JSONDecodeError) as exc:
            raise InvestigationIntegrityError(f"evidence source is unreadable: {exc}") from exc
        if raw.get(fingerprint_field) != expected:
            raise InvestigationIntegrityError("evidence source fingerprint does not match")


def _result_availability(status: str) -> EvidenceAvailability:
    normalized = status.lower()
    if normalized in {"available", "reportable", "valid"}:
        return "available"
    if normalized in {"partial", "context_only", "degraded"}:
        return "partial"
    if normalized in {"not_identifiable", "non_identifiable"}:
        return "not_identifiable"
    return "unavailable"


def _compatibility(item: EvidenceItem, target: HypothesisEvaluationTarget) -> CompatibilityOutcome:
    reasons: list[str] = []
    if set(item.comparison_basis.session_ids) != set(target.comparison_basis.session_ids):
        reasons.append("session_scope_mismatch")
    if not set(target.comparison_basis.subject_ids).issubset(item.comparison_basis.subject_ids):
        reasons.append("subject_scope_mismatch")
    if set(item.comparison_basis.interval_ids) != set(target.comparison_basis.interval_ids):
        reasons.append("interval_scope_mismatch")
    if item.comparison_basis.units and target.comparison_basis.units and set(item.comparison_basis.units) != set(target.comparison_basis.units):
        reasons.append("unit_mismatch")
    if not reasons:
        reasons.append("compatible_basis")
    return CompatibilityOutcome(compatible=len(reasons) == 1, reason_codes=tuple(reasons))


def _validate_role(
    item: EvidenceItem,
    target: HypothesisEvaluationTarget,
    role: EvidenceRole,
    compatibility: CompatibilityOutcome,
    *,
    has_versioned_rule: bool,
    identification_capable_claim_kinds: tuple[str, ...] = (),
) -> None:
    reasons: list[str] = []
    if item.item_kind != "analytical_result" and role not in {"contextualizes", "insufficient"}:
        reasons.append("non_result_directional_role")
    if role in _DIRECTIONAL_ROLES and not compatibility.compatible:
        reasons.append("incompatible_directional_basis")
    if target.claim_kind in _CAUSAL_CLAIMS and role in {"supports", "contradicts"} and target.claim_kind not in identification_capable_claim_kinds:
        reasons.append("claim_kind_not_identification_supported")
    if role == "contradicts":
        if not target.expected_observations:
            reasons.append("contradiction_requires_expected_observation")
        if not has_versioned_rule:
            reasons.append("contradiction_requires_versioned_rule")
        if item.availability != "available":
            reasons.append("contradiction_requires_available_result")
        if item.comparison_basis.direction == "not_applicable":
            reasons.append("contradiction_requires_direction")
        if any(
            predicate.direction != "not_applicable"
            and predicate.direction == item.comparison_basis.direction
            for predicate in target.expected_observations
        ):
            reasons.append("contradiction_requires_opposite_direction")
    if reasons:
        raise EvidenceEligibilityError(reasons)


def _evaluation_eligibility(
    disposition, target, candidate, relationships, conditions, evidence_items
):
    reasons: list[str] = []
    if disposition != "unresolved" and any(
        item.materiality == "material" and item.review_status == "proposed"
        for item in relationships
    ):
        reasons.append("material_review_incomplete")
    accepted_material = [
        item for item in relationships if item.materiality == "material" and item.review_status == "accepted"
    ]
    roles = {item.role for item in accepted_material}
    if disposition == "supported":
        if "supports" not in roles:
            reasons.append("material_support_missing")
        if roles & {"contradicts", "confounds"}:
            reasons.append("material_adverse_evidence_unaddressed")
        if target.claim_kind in _CAUSAL_CLAIMS:
            reasons.append("claim_kind_not_identification_supported")
    elif disposition == "conditionally_supported":
        if "supports" not in roles:
            reasons.append("material_support_missing")
        if not conditions:
            reasons.append("conditions_required")
    elif disposition == "weakened" and "challenges" not in roles:
        reasons.append("material_challenge_missing")
    elif disposition == "contradicted" and "contradicts" not in roles:
        reasons.append("material_contradiction_missing")
    elif disposition == "confounded" and "confounds" not in roles:
        reasons.append("material_confounder_missing")
    elif disposition == "unavailable" and not any(
        item.review_status == "accepted"
        and item.role == "insufficient"
        and evidence_items[item.evidence_item_id].availability
        in {"unavailable", "operationally_missing"}
        for item in relationships
    ):
        reasons.append("required_unavailable_evidence_missing")
    elif disposition == "not_identifiable" and not any(
        item.review_status == "accepted"
        and item.role == "insufficient"
        and evidence_items[item.evidence_item_id].availability == "not_identifiable"
        for item in relationships
    ):
        reasons.append("non_identifiable_boundary_missing")
    return tuple(reasons)


def _relationship_dependency(item, target, relationship):
    return semantic_fingerprint(
        {
            "item": item.item_fingerprint,
            "target": target.target_fingerprint,
            "basis": relationship.comparison_basis.model_dump(mode="json"),
            "rule": (
                (relationship.rule_id, relationship.rule_version)
                if relationship.rule_id is not None
                else None
            ),
            "role": relationship.role,
            "rationale": relationship.analyst_rationale,
        }
    )


def _replace_candidate_revision(candidate, before, after):
    entries = []
    for entry in candidate.entries:
        if entry.relationship_revision_id == before.relationship_revision_id:
            entries.append(
                entry.model_copy(
                    update={
                        "relationship_revision_id": after.relationship_revision_id,
                        "accounting_status": after.review_status,
                        "reason_codes": after.reason_codes,
                    }
                )
            )
        else:
            entries.append(entry)
    payload = candidate.model_dump(mode="json")
    payload["entries"] = tuple(entries)
    payload.pop("candidate_set_fingerprint", None)
    payload["candidate_set_fingerprint"] = semantic_fingerprint(candidate_set_payload(payload))
    return CandidateSet.model_validate(payload)


def _source_fingerprint(item: EvidenceItem, raw: dict) -> str | None:
    if item.source.source_type == "result_envelope":
        return raw.get("envelope_fingerprint")
    if item.source.source_type == "run_record":
        return raw.get("record_fingerprint")
    if item.source.source_type in {"feasibility_record", "non_identifiable_record"}:
        _, _, affected_path = item.source.source_id.partition(":")
        diagnostic = next(
            (
                candidate
                for candidate in raw.get("diagnostics", [])
                if isinstance(candidate, dict)
                and candidate.get("affected_path") == affected_path
            ),
            None,
        )
        if not raw.get("plan_fingerprint") or diagnostic is None:
            return None
        return semantic_fingerprint(
            {
                "plan_fingerprint": raw["plan_fingerprint"],
                "diagnostic": diagnostic,
            }
        )
    return None


def _basis_overlaps(left: EvidenceComparisonBasis, right: EvidenceComparisonBasis) -> bool:
    return bool(set(left.session_ids) & set(right.session_ids)) and bool(
        set(left.subject_ids) & set(right.subject_ids)
    )


def _require_human(actor: Actor) -> None:
    if actor.kind != "human":
        raise EvidenceEligibilityError(("human_actor_required",))


def _as(value, model):
    if not isinstance(value, model):
        raise InvestigationIntegrityError(f"expected {model.__name__}, found {type(value).__name__}")
    return value


def _json_value(value):
    if isinstance(value, BaseModel):
        return value.model_dump(mode="json")
    if isinstance(value, tuple):
        return [_json_value(item) for item in value]
    if isinstance(value, list):
        return [_json_value(item) for item in value]
    if isinstance(value, dict):
        return {key: _json_value(item) for key, item in value.items()}
    return value
