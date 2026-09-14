"""Strict inert records for SPEC-018 Investigation evidence review."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from .serialization import semantic_fingerprint


EVIDENCE_GRAPH_SCHEMA_VERSION = 1
EVIDENCE_ITEM_SCHEMA_VERSION = 1
EVALUATION_TARGET_SCHEMA_VERSION = 1
RELATIONSHIP_SCHEMA_VERSION = 1
EVALUATION_SCHEMA_VERSION = 1
EVIDENCE_SCOPE_SCHEMA_VERSION = 1
GAP_SCHEMA_VERSION = 1
NORMALIZATION_POLICY_ID = "investigation-evidence-normalization"
NORMALIZATION_POLICY_VERSION = 1
CANDIDATE_POLICY_ID = "investigation-evidence-candidates"
CANDIDATE_POLICY_VERSION = 1
EVALUATION_POLICY_ID = "investigation-hypothesis-evaluation"
EVALUATION_POLICY_VERSION = 1
GAP_POLICY_ID = "gap-policy-v1"
GAP_POLICY_VERSION = 1
MAX_PAGE_SIZE = 100
MAX_TEXT_CHARS = 10_000
MAX_REASON_CHARS = 2_000
MAX_ACTIVE_GAPS = 5
MAX_PROPOSALS_PER_GAP = 3
MAX_PROPOSALS_PER_EVALUATION = 8

Fingerprint = str
EvidenceItemKind = Literal[
    "analytical_result", "availability_record", "operational_record"
]
EvidenceAvailability = Literal[
    "available", "partial", "unavailable", "not_identifiable", "operationally_missing"
]
EvidenceRole = Literal[
    "supports", "challenges", "contradicts", "contextualizes", "confounds", "insufficient"
]
ClaimKind = Literal[
    "factual", "descriptive", "comparative", "causal", "intent", "counterfactual", "prediction"
]
Materiality = Literal["material", "supplementary"]
RelationshipOrigin = Literal["deterministic_rule", "analyst"]
RelationshipReviewStatus = Literal["proposed", "accepted", "rejected", "retired"]
Disposition = Literal[
    "unresolved",
    "supported",
    "conditionally_supported",
    "weakened",
    "contradicted",
    "confounded",
    "unavailable",
    "not_identifiable",
]
FreshnessStatus = Literal["current", "outdated", "missing", "invalid"]
GraphReadiness = Literal["needs_review", "ready_for_scope", "stale"]
ScopeInclusionRole = Literal["candidate_finding", "context", "limitation"]
GapKind = Literal[
    "missing_measurement",
    "insufficient_coverage",
    "scope_mismatch",
    "unresolved_confounder",
    "alternative_not_discriminated",
    "not_identifiable",
]
GapStopState = Literal[
    "awaiting_human",
    "resolved",
    "no_registered_capability",
    "not_identifiable",
    "analyst_stopped",
    "proposal_limit_reached",
]


class EvidenceModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    @model_validator(mode="after")
    def bound_all_inert_text(self) -> "EvidenceModel":
        def visit(value: Any) -> None:
            if isinstance(value, str) and len(value) > MAX_TEXT_CHARS:
                raise ValueError("evidence text exceeds the inert-data bound")
            if isinstance(value, dict):
                for key, child in value.items():
                    visit(key)
                    visit(child)
            elif isinstance(value, (tuple, list)):
                for child in value:
                    visit(child)

        visit(self.model_dump(mode="python", warnings=False))
        return self


class EvidenceComparisonBasis(EvidenceModel):
    session_ids: tuple[str, ...] = Field(min_length=1)
    subject_ids: tuple[str, ...] = Field(min_length=1)
    comparator_ids: tuple[str, ...] = ()
    interval_ids: tuple[str, ...] = ()
    exclusion_ids: tuple[str, ...] = ()
    direction: Literal["same", "opposite", "not_applicable"] = "not_applicable"
    units: tuple[str, ...] = ()
    method_basis: str = Field(min_length=1, max_length=500)

    @model_validator(mode="after")
    def validate_unique_values(self) -> "EvidenceComparisonBasis":
        for label, values in (
            ("session IDs", self.session_ids),
            ("subject IDs", self.subject_ids),
            ("comparator IDs", self.comparator_ids),
            ("interval IDs", self.interval_ids),
            ("exclusion IDs", self.exclusion_ids),
            ("units", self.units),
        ):
            _unique(values, label)
        return self


class EvidenceSourceReference(EvidenceModel):
    source_type: Literal[
        "result_envelope", "feasibility_record", "non_identifiable_record", "run_record"
    ]
    source_id: str = Field(min_length=1, max_length=500)
    source_fingerprint: Fingerprint = Field(pattern=r"^[0-9a-f]{64}$")
    source_schema_version: int = Field(ge=1)
    source_status: str = Field(min_length=1, max_length=100)
    source_reason_codes: tuple[str, ...] = ()
    relative_path: str = Field(min_length=1, max_length=500)

    @model_validator(mode="after")
    def require_contained_relative_path(self) -> "EvidenceSourceReference":
        normalized = self.relative_path.replace("\\", "/")
        if normalized.startswith("/") or ":" in normalized or ".." in normalized.split("/"):
            raise ValueError("evidence source path must be contained and relative")
        return self


class EvidenceItem(EvidenceModel):
    schema_version: Literal[1] = EVIDENCE_ITEM_SCHEMA_VERSION
    evidence_item_id: str = Field(pattern=r"^evi-[0-9a-f]{64}$")
    analysis_id: str = Field(min_length=1, max_length=200)
    investigation_id: str = Field(pattern=r"^inv_[0-9a-f]{32}$")
    question_revision_id: str = Field(pattern=r"^qrev_[0-9a-f]{32}$")
    question_fingerprint: Fingerprint = Field(pattern=r"^[0-9a-f]{64}$")
    item_kind: EvidenceItemKind
    availability: EvidenceAvailability
    source: EvidenceSourceReference
    comparison_basis: EvidenceComparisonBasis
    measurement_category: Literal["measured", "derived", "descriptive", "not_applicable"]
    limitations: tuple[str, ...] = ()
    normalization_policy_id: Literal["investigation-evidence-normalization"] = NORMALIZATION_POLICY_ID
    normalization_policy_version: Literal[1] = NORMALIZATION_POLICY_VERSION
    item_fingerprint: Fingerprint = Field(pattern=r"^[0-9a-f]{64}$")

    @model_validator(mode="after")
    def validate_identity(self) -> "EvidenceItem":
        if self.item_kind == "analytical_result":
            if self.source.source_type != "result_envelope" or self.availability == "operationally_missing":
                raise ValueError("analytical evidence requires a result envelope")
            if self.measurement_category == "not_applicable":
                raise ValueError("analytical evidence requires a measurement category")
        elif self.measurement_category != "not_applicable":
            raise ValueError("non-result evidence cannot claim a measurement category")
        calculated = semantic_fingerprint(evidence_item_payload(self))
        if self.item_fingerprint != calculated or self.evidence_item_id != f"evi-{calculated}":
            raise ValueError("Evidence Item identity does not match semantic content")
        return self


class ExpectedObservationPredicate(EvidenceModel):
    predicate_id: str = Field(pattern=r"^[a-z][a-z0-9_.-]{0,199}$")
    field: str = Field(min_length=1, max_length=200)
    operator: Literal["equals", "not_equals", "greater_than", "less_than", "present", "absent"]
    expected_value: str | int | float | bool | None = None
    units: str | None = Field(default=None, max_length=50)
    direction: Literal["same", "opposite", "not_applicable"] = "not_applicable"

    @model_validator(mode="after")
    def validate_value(self) -> "ExpectedObservationPredicate":
        if self.operator in {"present", "absent"} and self.expected_value is not None:
            raise ValueError("presence predicates cannot declare an expected value")
        if self.operator not in {"present", "absent"} and self.expected_value is None:
            raise ValueError("comparison predicates require an expected value")
        return self


class HypothesisEvaluationTarget(EvidenceModel):
    schema_version: Literal[1] = EVALUATION_TARGET_SCHEMA_VERSION
    target_id: str = Field(pattern=r"^target-[0-9a-f]{64}$")
    analysis_id: str
    investigation_id: str = Field(pattern=r"^inv_[0-9a-f]{32}$")
    question_revision_id: str = Field(pattern=r"^qrev_[0-9a-f]{32}$")
    question_fingerprint: Fingerprint = Field(pattern=r"^[0-9a-f]{64}$")
    hypothesis_id: str = Field(pattern=r"^hyp_[0-9a-f]{32}$")
    hypothesis_revision_id: str = Field(pattern=r"^hrev_[0-9a-f]{32}$")
    claim_kind: ClaimKind
    comparison_basis: EvidenceComparisonBasis
    expected_observations: tuple[ExpectedObservationPredicate, ...] = ()
    alternative_hypothesis_revision_ids: tuple[str, ...] = ()
    assumptions: tuple[str, ...] = ()
    known_unknowns: tuple[str, ...] = ()
    conditions: tuple[str, ...] = ()
    confirmed_by: str = Field(min_length=1, max_length=200)
    confirmed_at: AwareDatetime
    target_fingerprint: Fingerprint = Field(pattern=r"^[0-9a-f]{64}$")

    @model_validator(mode="after")
    def validate_identity(self) -> "HypothesisEvaluationTarget":
        _unique([item.predicate_id for item in self.expected_observations], "predicate IDs")
        _unique(self.alternative_hypothesis_revision_ids, "alternative Hypothesis revisions")
        if self.hypothesis_revision_id in self.alternative_hypothesis_revision_ids:
            raise ValueError("a target cannot list itself as an alternative")
        calculated = semantic_fingerprint(evaluation_target_payload(self))
        if self.target_fingerprint != calculated or self.target_id != f"target-{calculated}":
            raise ValueError("Evaluation Target identity does not match semantic content")
        return self


class CompatibilityOutcome(EvidenceModel):
    compatible: bool
    reason_codes: tuple[str, ...] = Field(min_length=1)


class HumanReviewDecision(EvidenceModel):
    reviewer_id: str = Field(min_length=1, max_length=200)
    reviewed_at: AwareDatetime
    reason_codes: tuple[str, ...] = Field(min_length=1)
    rationale: str = Field(min_length=1, max_length=MAX_REASON_CHARS)
    expected_graph_revision: int = Field(ge=1)
    expected_graph_fingerprint: Fingerprint = Field(pattern=r"^[0-9a-f]{64}$")
    dependency_fingerprint: Fingerprint = Field(pattern=r"^[0-9a-f]{64}$")


class EvidenceRelationshipRevision(EvidenceModel):
    schema_version: Literal[1] = RELATIONSHIP_SCHEMA_VERSION
    relationship_id: str = Field(pattern=r"^rel-[0-9a-f]{64}$")
    relationship_revision_id: str = Field(pattern=r"^relrev-[0-9a-f]{64}$")
    parent_relationship_revision_id: str | None = Field(
        default=None, pattern=r"^relrev-[0-9a-f]{64}$"
    )
    revision_number: int = Field(ge=1)
    analysis_id: str
    investigation_id: str = Field(pattern=r"^inv_[0-9a-f]{32}$")
    evidence_item_id: str = Field(pattern=r"^evi-[0-9a-f]{64}$")
    evidence_item_fingerprint: Fingerprint = Field(pattern=r"^[0-9a-f]{64}$")
    target_id: str = Field(pattern=r"^target-[0-9a-f]{64}$")
    target_fingerprint: Fingerprint = Field(pattern=r"^[0-9a-f]{64}$")
    role: EvidenceRole
    materiality: Materiality
    origin: RelationshipOrigin
    rule_id: str | None = Field(default=None, min_length=1, max_length=200)
    rule_version: int | None = Field(default=None, ge=1)
    analyst_rationale: str | None = Field(default=None, min_length=1, max_length=MAX_REASON_CHARS)
    comparison_basis: EvidenceComparisonBasis
    compatibility: CompatibilityOutcome
    measurement_category: Literal["measured", "derived", "descriptive", "not_applicable"]
    limitations: tuple[str, ...] = ()
    reason_codes: tuple[str, ...] = Field(min_length=1)
    review_status: RelationshipReviewStatus = "proposed"
    review: HumanReviewDecision | None = None
    dependency_fingerprint: Fingerprint = Field(pattern=r"^[0-9a-f]{64}$")
    revision_fingerprint: Fingerprint = Field(pattern=r"^[0-9a-f]{64}$")

    @model_validator(mode="after")
    def validate_revision(self) -> "EvidenceRelationshipRevision":
        if self.origin == "deterministic_rule":
            if not self.rule_id or not self.rule_version or self.analyst_rationale is not None:
                raise ValueError("deterministic proposals require only a versioned rule")
        elif not self.analyst_rationale or (self.rule_id is None) != (self.rule_version is None):
            raise ValueError("analyst proposals require rationale and a complete optional validator rule")
        if self.review_status == "proposed" and self.review is not None:
            raise ValueError("proposed relationships cannot contain a review decision")
        if self.review_status != "proposed" and self.review is None:
            raise ValueError("reviewed relationships require a human decision")
        if self.review and self.review.dependency_fingerprint != self.dependency_fingerprint:
            raise ValueError("review dependency does not match the relationship")
        if self.revision_number == 1 and self.parent_relationship_revision_id is not None:
            raise ValueError("first relationship revision cannot have a parent")
        if self.revision_number > 1 and self.parent_relationship_revision_id is None:
            raise ValueError("later relationship revisions require a parent")
        if self.revision_fingerprint != semantic_fingerprint(relationship_revision_payload(self)):
            raise ValueError("relationship revision fingerprint is invalid")
        if self.relationship_revision_id != f"relrev-{self.revision_fingerprint}":
            raise ValueError("relationship revision ID is invalid")
        return self


class CandidateEntry(EvidenceModel):
    evidence_item_id: str = Field(pattern=r"^evi-[0-9a-f]{64}$")
    rule_id: str
    rule_version: int = Field(ge=1)
    relationship_revision_id: str | None = Field(
        default=None, pattern=r"^relrev-[0-9a-f]{64}$"
    )
    materiality: Materiality
    accounting_status: Literal[
        "eligible", "proposed", "accepted", "rejected", "retired", "omitted"
    ]
    reason_codes: tuple[str, ...] = Field(min_length=1)


class CandidateSet(EvidenceModel):
    target_id: str = Field(pattern=r"^target-[0-9a-f]{64}$")
    attached_run_ids: tuple[str, ...] = ()
    entries: tuple[CandidateEntry, ...] = ()
    candidate_policy_id: Literal["investigation-evidence-candidates"] = CANDIDATE_POLICY_ID
    candidate_policy_version: Literal[1] = CANDIDATE_POLICY_VERSION
    candidate_set_fingerprint: Fingerprint = Field(pattern=r"^[0-9a-f]{64}$")

    @model_validator(mode="after")
    def validate_identity(self) -> "CandidateSet":
        _unique(
            [(item.evidence_item_id, item.rule_id, item.rule_version) for item in self.entries],
            "candidate identities",
        )
        if self.candidate_set_fingerprint != semantic_fingerprint(candidate_set_payload(self)):
            raise ValueError("candidate-set fingerprint is invalid")
        return self


class HypothesisEvaluationRevision(EvidenceModel):
    schema_version: Literal[1] = EVALUATION_SCHEMA_VERSION
    evaluation_id: str = Field(pattern=r"^eval-[0-9a-f]{64}$")
    analysis_id: str
    investigation_id: str = Field(pattern=r"^inv_[0-9a-f]{32}$")
    target_id: str = Field(pattern=r"^target-[0-9a-f]{64}$")
    target_fingerprint: Fingerprint = Field(pattern=r"^[0-9a-f]{64}$")
    candidate_set_fingerprint: Fingerprint = Field(pattern=r"^[0-9a-f]{64}$")
    disposition: Disposition
    reviewer_id: str = Field(min_length=1, max_length=200)
    reviewed_at: AwareDatetime
    reason_codes: tuple[str, ...] = Field(min_length=1)
    rationale: str = Field(min_length=1, max_length=MAX_REASON_CHARS)
    accepted_relationship_revision_ids: tuple[str, ...] = ()
    considered_material_relationship_revision_ids: tuple[str, ...] = ()
    unresolved_supplementary_relationship_revision_ids: tuple[str, ...] = ()
    conditions: tuple[str, ...] = ()
    limitations: tuple[str, ...] = ()
    alternative_hypothesis_revision_ids: tuple[str, ...] = ()
    evaluation_policy_id: Literal["investigation-hypothesis-evaluation"] = EVALUATION_POLICY_ID
    evaluation_policy_version: Literal[1] = EVALUATION_POLICY_VERSION
    dependency_fingerprint: Fingerprint = Field(pattern=r"^[0-9a-f]{64}$")
    evaluation_fingerprint: Fingerprint = Field(pattern=r"^[0-9a-f]{64}$")

    @model_validator(mode="after")
    def validate_identity(self) -> "HypothesisEvaluationRevision":
        for label, values in (
            ("accepted relationship revisions", self.accepted_relationship_revision_ids),
            ("considered material revisions", self.considered_material_relationship_revision_ids),
            ("unresolved supplementary revisions", self.unresolved_supplementary_relationship_revision_ids),
            ("alternative revisions", self.alternative_hypothesis_revision_ids),
        ):
            _unique(values, label)
        calculated = semantic_fingerprint(evaluation_payload(self))
        if self.evaluation_fingerprint != calculated or self.evaluation_id != f"eval-{calculated}":
            raise ValueError("Evaluation identity does not match semantic content")
        return self


class EvidenceScopeSelection(EvidenceModel):
    evidence_item_id: str = Field(pattern=r"^evi-[0-9a-f]{64}$")
    relationship_revision_id: str = Field(pattern=r"^relrev-[0-9a-f]{64}$")
    evaluation_id: str | None = Field(default=None, pattern=r"^eval-[0-9a-f]{64}$")
    inclusion_role: ScopeInclusionRole
    retained_conditions: tuple[str, ...] = ()
    retained_limitations: tuple[str, ...] = ()


class EvidenceScopeRevision(EvidenceModel):
    schema_version: Literal[1] = EVIDENCE_SCOPE_SCHEMA_VERSION
    scope_revision_id: str = Field(pattern=r"^scope-[0-9a-f]{64}$")
    analysis_id: str
    investigation_id: str = Field(pattern=r"^inv_[0-9a-f]{32}$")
    question_revision_id: str = Field(pattern=r"^qrev_[0-9a-f]{32}$")
    selections: tuple[EvidenceScopeSelection, ...] = Field(min_length=1)
    confirmed_by: str = Field(min_length=1, max_length=200)
    confirmed_at: AwareDatetime
    rationale: str = Field(min_length=1, max_length=MAX_REASON_CHARS)
    acknowledged_omitted_relationship_revision_ids: tuple[str, ...] = ()
    dependency_fingerprint: Fingerprint = Field(pattern=r"^[0-9a-f]{64}$")
    scope_fingerprint: Fingerprint = Field(pattern=r"^[0-9a-f]{64}$")

    @model_validator(mode="after")
    def validate_identity(self) -> "EvidenceScopeRevision":
        _unique(
            [(item.evidence_item_id, item.relationship_revision_id) for item in self.selections],
            "Scope selections",
        )
        _unique(
            self.acknowledged_omitted_relationship_revision_ids,
            "acknowledged omitted relationships",
        )
        calculated = semantic_fingerprint(scope_payload(self))
        if self.scope_fingerprint != calculated or self.scope_revision_id != f"scope-{calculated}":
            raise ValueError("Evidence Scope identity does not match semantic content")
        return self


class EvidenceScopeConfirmation(EvidenceModel):
    investigation_id: str = Field(pattern=r"^inv_[0-9a-f]{32}$")
    question_revision_id: str = Field(pattern=r"^qrev_[0-9a-f]{32}$")
    selections: tuple[EvidenceScopeSelection, ...] = Field(min_length=1)
    omitted_adverse_relationship_revision_ids: tuple[str, ...] = ()
    dependency_fingerprint: Fingerprint = Field(pattern=r"^[0-9a-f]{64}$")
    eligible: bool
    ineligibility_reasons: tuple[str, ...] = ()

    @model_validator(mode="after")
    def validate_confirmation(self) -> "EvidenceScopeConfirmation":
        _unique(
            [(item.evidence_item_id, item.relationship_revision_id) for item in self.selections],
            "Scope confirmation selections",
        )
        _unique(
            self.omitted_adverse_relationship_revision_ids,
            "omitted adverse relationships",
        )
        if self.eligible == bool(self.ineligibility_reasons):
            raise ValueError("eligible Scope confirmations cannot have ineligibility reasons")
        return self


class GapProposal(EvidenceModel):
    proposal_id: str = Field(pattern=r"^proposal-[0-9a-f]{64}$")
    gap_id: str = Field(pattern=r"^gap-[0-9a-f]{64}$")
    affected_alternative_hypothesis_revision_ids: tuple[str, ...] = ()
    goal_id: str = Field(min_length=1, max_length=200)
    result_type: str = Field(min_length=1, max_length=200)
    result_schema_version: int = Field(ge=1)
    capability_id: str = Field(min_length=1, max_length=200)
    capability_version: int = Field(ge=1)
    session_id: str = Field(min_length=1, max_length=200)
    required_inputs: tuple[str, ...] = ()
    expected_observations: tuple[str, ...] = Field(min_length=1)
    directional_bearing: tuple[str, ...] = Field(min_length=1)
    resource_expectation: Literal["small", "medium", "large"]
    limitations: tuple[str, ...] = ()
    proposal_rule_id: str = Field(min_length=1, max_length=200)
    proposal_rule_version: int = Field(ge=1)
    proposal_fingerprint: Fingerprint = Field(pattern=r"^[0-9a-f]{64}$")

    @model_validator(mode="after")
    def validate_identity(self) -> "GapProposal":
        calculated = semantic_fingerprint(gap_proposal_payload(self))
        if self.proposal_fingerprint != calculated or self.proposal_id != f"proposal-{calculated}":
            raise ValueError("gap proposal identity does not match semantic content")
        return self


class ProposalAcceptance(EvidenceModel):
    proposal_id: str = Field(pattern=r"^proposal-[0-9a-f]{64}$")
    accepted_by: str = Field(min_length=1, max_length=200)
    accepted_at: AwareDatetime
    rationale: str = Field(min_length=1, max_length=MAX_REASON_CHARS)
    planning_request_fingerprint: Fingerprint = Field(pattern=r"^[0-9a-f]{64}$")


class GapProposalSet(EvidenceModel):
    schema_version: Literal[1] = GAP_SCHEMA_VERSION
    proposal_set_id: str = Field(pattern=r"^propset-[0-9a-f]{64}$")
    analysis_id: str
    investigation_id: str = Field(pattern=r"^inv_[0-9a-f]{32}$")
    gap_id: str = Field(pattern=r"^gap-[0-9a-f]{64}$")
    evaluation_id: str = Field(pattern=r"^eval-[0-9a-f]{64}$")
    proposals: tuple[GapProposal, ...] = Field(max_length=MAX_PROPOSALS_PER_GAP)
    eligible_total: int = Field(ge=0)
    truncated: bool
    policy_id: Literal["gap-policy-v1"] = GAP_POLICY_ID
    policy_version: Literal[1] = GAP_POLICY_VERSION
    generated_at: AwareDatetime
    accepted: tuple[ProposalAcceptance, ...] = ()
    proposal_set_fingerprint: Fingerprint = Field(pattern=r"^[0-9a-f]{64}$")

    @model_validator(mode="after")
    def validate_set(self) -> "GapProposalSet":
        if self.eligible_total < len(self.proposals) or self.truncated != (self.eligible_total > len(self.proposals)):
            raise ValueError("proposal truncation accounting is inconsistent")
        _unique([item.proposal_id for item in self.proposals], "proposal IDs")
        _unique([item.proposal_id for item in self.accepted], "accepted proposal IDs")
        if any(item.gap_id != self.gap_id for item in self.proposals):
            raise ValueError("proposal belongs to another gap")
        if self.proposal_set_fingerprint != semantic_fingerprint(proposal_set_payload(self)):
            raise ValueError("proposal-set fingerprint is invalid")
        if self.proposal_set_id != f"propset-{self.proposal_set_fingerprint}":
            raise ValueError("proposal-set ID is invalid")
        return self


class EvidenceGap(EvidenceModel):
    schema_version: Literal[1] = GAP_SCHEMA_VERSION
    gap_id: str = Field(pattern=r"^gap-[0-9a-f]{64}$")
    analysis_id: str
    investigation_id: str = Field(pattern=r"^inv_[0-9a-f]{32}$")
    target_id: str = Field(pattern=r"^target-[0-9a-f]{64}$")
    evaluation_id: str = Field(pattern=r"^eval-[0-9a-f]{64}$")
    relationship_revision_ids: tuple[str, ...] = ()
    kind: GapKind
    reason_codes: tuple[str, ...] = Field(min_length=1)
    stop_state: GapStopState
    stopped_by: str | None = Field(default=None, max_length=200)
    stopped_at: AwareDatetime | None = None
    stop_rationale: str | None = Field(default=None, max_length=MAX_REASON_CHARS)
    dependency_fingerprint: Fingerprint = Field(pattern=r"^[0-9a-f]{64}$")
    gap_fingerprint: Fingerprint = Field(pattern=r"^[0-9a-f]{64}$")

    @model_validator(mode="after")
    def validate_gap(self) -> "EvidenceGap":
        human_stops = {"resolved", "analyst_stopped"}
        has_human_stop = self.stopped_by is not None or self.stopped_at is not None or self.stop_rationale is not None
        if self.stop_state in human_stops and not all((self.stopped_by, self.stopped_at, self.stop_rationale)):
            raise ValueError("human gap stops require complete audit metadata")
        if self.stop_state not in human_stops and has_human_stop:
            raise ValueError("non-human gap states cannot contain human stop metadata")
        calculated = semantic_fingerprint(gap_payload(self))
        if self.gap_fingerprint != calculated or self.gap_id != f"gap-{calculated}":
            raise ValueError("gap identity does not match semantic content")
        return self


class GraphPointer(EvidenceModel):
    record_kind: Literal["item", "target", "relationship", "evaluation", "scope", "gap", "proposal_set"]
    record_id: str
    relative_path: str
    record_fingerprint: Fingerprint = Field(pattern=r"^[0-9a-f]{64}$")

    @model_validator(mode="after")
    def validate_path(self) -> "GraphPointer":
        normalized = self.relative_path.replace("\\", "/")
        if normalized.startswith("/") or ":" in normalized or ".." in normalized.split("/"):
            raise ValueError("graph pointer path must be contained and relative")
        return self


class InvestigationEvidenceGraph(EvidenceModel):
    schema_version: Literal[1] = EVIDENCE_GRAPH_SCHEMA_VERSION
    analysis_id: str
    investigation_id: str = Field(pattern=r"^inv_[0-9a-f]{32}$")
    question_revision_id: str = Field(pattern=r"^qrev_[0-9a-f]{32}$")
    question_fingerprint: Fingerprint = Field(pattern=r"^[0-9a-f]{64}$")
    record_revision: int = Field(ge=1)
    pointers: tuple[GraphPointer, ...] = ()
    current_target_ids: tuple[str, ...] = ()
    current_relationship_revision_ids: tuple[str, ...] = ()
    current_evaluation_ids: tuple[str, ...] = ()
    current_scope_revision_id: str | None = None
    current_gap_ids: tuple[str, ...] = ()
    active_gap_ids: tuple[str, ...] = ()
    current_proposal_set_ids: tuple[str, ...] = ()
    candidate_sets: tuple[CandidateSet, ...] = ()
    integrity_status: Literal["valid", "orphaned_children", "missing_children", "unsupported"] = "valid"
    integrity_diagnostics: tuple[str, ...] = Field(default=(), max_length=MAX_PAGE_SIZE)
    graph_fingerprint: Fingerprint = Field(pattern=r"^[0-9a-f]{64}$")

    @model_validator(mode="after")
    def validate_graph(self) -> "InvestigationEvidenceGraph":
        _unique([(item.record_kind, item.record_id) for item in self.pointers], "graph pointers")
        for label, values in (
            ("current targets", self.current_target_ids),
            ("current relationships", self.current_relationship_revision_ids),
            ("current evaluations", self.current_evaluation_ids),
            ("current gaps", self.current_gap_ids),
            ("active gaps", self.active_gap_ids),
            ("current proposal sets", self.current_proposal_set_ids),
        ):
            _unique(values, label)
        if len(self.integrity_diagnostics) >= MAX_PAGE_SIZE and self.integrity_status == "valid":
            raise ValueError("valid graph cannot carry integrity diagnostics")
        if self.graph_fingerprint != semantic_fingerprint(graph_payload(self)):
            raise ValueError("graph fingerprint is invalid")
        return self


class EvidencePage(EvidenceModel):
    items: tuple[dict[str, Any], ...]
    total_count: int = Field(ge=0)
    next_cursor: str | None = None


class GraphInspection(EvidenceModel):
    graph: InvestigationEvidenceGraph
    readiness: GraphReadiness
    freshness: dict[str, FreshnessStatus]
    integrity_status: Literal["valid", "orphaned_children", "missing_children", "unsupported"]
    integrity_diagnostics: tuple[str, ...] = Field(default=(), max_length=MAX_PAGE_SIZE)
    total_count: int = Field(ge=0)


def evidence_item_payload(value: EvidenceItem | dict[str, Any]) -> dict[str, Any]:
    return _without_model(value, EvidenceItem, "evidence_item_id", "item_fingerprint")


def evaluation_target_payload(value: HypothesisEvaluationTarget | dict[str, Any]) -> dict[str, Any]:
    return _without_model(value, HypothesisEvaluationTarget, "target_id", "target_fingerprint", "confirmed_at", "confirmed_by")


def relationship_identity_payload(value: dict[str, Any]) -> dict[str, Any]:
    return {key: value[key] for key in ("investigation_id", "evidence_item_id", "target_id")}


def relationship_revision_payload(value: EvidenceRelationshipRevision | dict[str, Any]) -> dict[str, Any]:
    return _without_model(value, EvidenceRelationshipRevision, "relationship_revision_id", "revision_fingerprint")


def candidate_set_payload(value: CandidateSet | dict[str, Any]) -> dict[str, Any]:
    return _without_model(value, CandidateSet, "candidate_set_fingerprint")


def evaluation_payload(value: HypothesisEvaluationRevision | dict[str, Any]) -> dict[str, Any]:
    return _without_model(value, HypothesisEvaluationRevision, "evaluation_id", "evaluation_fingerprint")


def scope_payload(value: EvidenceScopeRevision | dict[str, Any]) -> dict[str, Any]:
    payload = _without_model(
        value,
        EvidenceScopeRevision,
        "scope_revision_id",
        "scope_fingerprint",
    )
    # Preserve identities of legacy revisions written before omission audit existed.
    if not payload.get("acknowledged_omitted_relationship_revision_ids"):
        payload.pop("acknowledged_omitted_relationship_revision_ids", None)
    return payload


def gap_proposal_payload(value: GapProposal | dict[str, Any]) -> dict[str, Any]:
    return _without_model(value, GapProposal, "proposal_id", "proposal_fingerprint")


def proposal_set_payload(value: GapProposalSet | dict[str, Any]) -> dict[str, Any]:
    return _without_model(
        value, GapProposalSet, "proposal_set_id", "proposal_set_fingerprint", "generated_at"
    )


def gap_payload(value: EvidenceGap | dict[str, Any]) -> dict[str, Any]:
    return _without_model(value, EvidenceGap, "gap_id", "gap_fingerprint")


def graph_payload(value: InvestigationEvidenceGraph | dict[str, Any]) -> dict[str, Any]:
    return _without_model(value, InvestigationEvidenceGraph, "graph_fingerprint")


def _without(value: BaseModel | dict[str, Any], *fields: str) -> dict[str, Any]:
    payload = value.model_dump(mode="json") if isinstance(value, BaseModel) else _jsonify(value)
    for field in fields:
        payload.pop(field, None)
    return payload


def _without_model(
    value: BaseModel | dict[str, Any], model: type[BaseModel], *fields: str
) -> dict[str, Any]:
    if isinstance(value, BaseModel):
        payload = value.model_dump(mode="json")
    else:
        payload = model.model_construct(**value).model_dump(mode="json", warnings=False)
    for field in fields:
        payload.pop(field, None)
    return payload


def _jsonify(value: Any) -> Any:
    if isinstance(value, BaseModel):
        return value.model_dump(mode="json")
    if isinstance(value, dict):
        return {key: _jsonify(child) for key, child in value.items()}
    if isinstance(value, (tuple, list)):
        return [_jsonify(child) for child in value]
    return value


def _unique(values, label: str) -> None:
    values = list(values)
    if len(values) != len(set(values)):
        raise ValueError(f"{label} must be unique")
