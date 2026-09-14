"""Bounded, read-only view contracts for the Investigation Workbench."""

from __future__ import annotations

import json
from typing import Literal

from pydantic import AwareDatetime, Field, model_validator

from .catalogue import QuestionTemplateDescriptor, built_in_question_catalogue
from .capabilities import AnalyticalCapabilityRegistry, built_in_capability_registry
from .evidence import EvidenceService
from .evidence_models import (
    CandidateSet,
    Disposition,
    EvidenceGap,
    EvidenceItem,
    EvidenceRelationshipRevision,
    EvidenceScopeRevision,
    EvidenceScopeConfirmation,
    EvidenceScopeSelection,
    GapProposalSet,
    HypothesisEvaluationRevision,
    HypothesisEvaluationTarget,
    MAX_ACTIVE_GAPS,
    MAX_PROPOSALS_PER_EVALUATION,
    MAX_PROPOSALS_PER_GAP,
)
from .evidence_persistence import EvidenceStore
from .execution_models import InvestigationRun, TaskResultEnvelope
from .execution import historical_replay_outdated_reasons
from .execution_persistence import ExecutionStore
from .models import (
    AnnotationRecord,
    AnnotationRevision,
    DEFAULT_PAGE_SIZE,
    MAX_PAGE_SIZE,
    InvestigationSummary,
    InvestigationRecord,
    AuthorityReference,
    HypothesisRecord,
    HypothesisRevision,
    QuestionRevision,
    StrictModel,
)
from .plan_persistence import PlanStore
from .planner import DeterministicPlanner, compare_plan_currency
from .planning_models import (
    AnalysisPlan,
    AnalyticalChoiceConfirmation,
    ParameterInput,
    PlanCurrency,
    PlanningGoal,
    PlanningRequest,
    SnapshotMetadata,
)
from .persistence import InvestigationError, InvestigationNotFoundError
from .service import InvestigationService


WorkbenchMode = Literal["desktop_authoring", "bounded_review"]
WorkbenchAction = Literal[
    "create_investigation", "focus_investigation", "change_lifecycle",
    "repair_investigation", "save_question_revision", "select_question_revision",
    "create_hypothesis", "revise_hypothesis", "change_hypothesis_lifecycle",
    "create_annotation", "revise_annotation", "change_annotation_lifecycle",
    "attach_authority", "detach_authority", "preflight_plan", "create_plan", "start_run",
    "cancel_run", "retry_run", "recover_run", "attach_run",
    "cleanup_results",
    "refresh_evidence", "create_evaluation_target", "create_relationship",
    "review_relationship", "record_evaluation", "create_gap", "generate_gap_proposals", "stop_gap",
    "use_gap_proposal", "preview_scope", "create_scope_revision", "desktop_only_mutation",
]

_WORKBENCH_ACTIONS: tuple[WorkbenchAction, ...] = (
    "create_investigation", "focus_investigation", "change_lifecycle",
    "repair_investigation", "save_question_revision", "select_question_revision",
    "create_hypothesis", "revise_hypothesis", "change_hypothesis_lifecycle",
    "create_annotation", "revise_annotation", "change_annotation_lifecycle",
    "attach_authority", "detach_authority", "preflight_plan", "create_plan", "start_run",
    "cancel_run", "retry_run", "recover_run", "attach_run",
    "cleanup_results",
    "refresh_evidence", "create_evaluation_target", "create_relationship",
    "review_relationship", "record_evaluation", "create_gap", "generate_gap_proposals", "stop_gap",
    "use_gap_proposal", "preview_scope", "create_scope_revision", "desktop_only_mutation",
)
_BOUNDED_REVIEW_ACTIONS = frozenset({"cancel_run", "review_relationship"})


class WorkbenchActionPermission(StrictModel):
    action: WorkbenchAction
    allowed: bool
    reason: str | None = Field(default=None, min_length=1, max_length=200)

    @model_validator(mode="after")
    def require_reason_for_denial(self) -> "WorkbenchActionPermission":
        if self.allowed == (self.reason is not None):
            raise ValueError("denied actions require a reason and allowed actions do not")
        return self


class AnalystNoteTargetView(StrictModel):
    target_kind: Literal[
        "investigation",
        "question_revision",
        "hypothesis",
        "scope_selection",
        "authority_reference",
    ]
    target_id: str
    label: str = Field(min_length=1, max_length=500)
    status: str
    question_revision_id: str | None = None


class AnalystNoteView(StrictModel):
    annotation: AnnotationRecord
    current_revision: AnnotationRevision
    target: AnalystNoteTargetView

    @model_validator(mode="after")
    def validate_note_authority(self) -> "AnalystNoteView":
        if self.current_revision.annotation_revision_id != self.annotation.current_revision_id:
            raise ValueError("Analyst note current revision does not match its authority")
        if (
            self.target.target_kind != self.annotation.target_kind
            or self.target.target_id != self.annotation.target_id
        ):
            raise ValueError("Analyst note target does not match its authority")
        return self


class AnalystNotePanelView(StrictModel):
    investigation: InvestigationSummary
    focused: bool
    mode: WorkbenchMode
    targets: tuple[AnalystNoteTargetView, ...]
    target_total: int = Field(ge=0)
    next_target_cursor: str | None = None
    notes: tuple[AnalystNoteView, ...]
    note_total: int = Field(ge=0)
    next_note_cursor: str | None = None
    permissions: tuple[WorkbenchActionPermission, ...]

    @model_validator(mode="after")
    def validate_bounded_pages(self) -> "AnalystNotePanelView":
        if self.target_total < len(self.targets):
            raise ValueError("Analyst note target total is smaller than its page")
        if self.note_total < len(self.notes):
            raise ValueError("Analyst note total is smaller than its page")
        target_keys = [(item.target_kind, item.target_id) for item in self.targets]
        if len(target_keys) != len(set(target_keys)):
            raise ValueError("Analyst note targets contain duplicates")
        return self


class QuestionStageView(StrictModel):
    investigation: InvestigationSummary
    focused: bool
    mode: WorkbenchMode
    current_question: QuestionRevision | None
    question_history: tuple[QuestionRevision, ...]
    question_history_total: int = Field(ge=0)
    next_cursor: str | None = None
    templates: tuple[QuestionTemplateDescriptor, ...]
    permissions: tuple[WorkbenchActionPermission, ...]

    @model_validator(mode="after")
    def validate_view_contract(self) -> "QuestionStageView":
        history_ids = [item.question_revision_id for item in self.question_history]
        if len(history_ids) != len(set(history_ids)):
            raise ValueError("Question history contains duplicate revisions")
        if self.current_question is not None:
            if (
                self.current_question.question_revision_id
                != self.investigation.current_question_revision_id
            ):
                raise ValueError("current Question does not match the Investigation summary")
        elif self.investigation.current_question_revision_id is not None:
            raise ValueError("current Question authority is missing")
        if tuple(item.order for item in self.templates) != tuple(
            range(1, len(self.templates) + 1)
        ):
            raise ValueError("Question templates are not in approved order")
        return self


class ExplorePlanView(StrictModel):
    plan: AnalysisPlan
    authority_reference: AuthorityReference | None = None
    currency: PlanCurrency
    historical_replay_reasons: tuple[str, ...] = ()

    @model_validator(mode="after")
    def validate_plan_reference(self) -> "ExplorePlanView":
        if self.authority_reference is not None and (
            self.authority_reference.authority_kind != "plan"
            or self.authority_reference.record_id != self.plan.plan_id
            or self.authority_reference.semantic_fingerprint
            != self.plan.plan_fingerprint
        ):
            raise ValueError("Plan attachment does not match the Plan authority")
        return self


class ExploreRunProgress(StrictModel):
    total: int = Field(ge=0)
    current_task_id: str | None = None
    pending: int = Field(ge=0)
    completed: int = Field(ge=0)
    reused: int = Field(ge=0)
    failed: int = Field(ge=0)
    blocked: int = Field(ge=0)
    cancelled: int = Field(ge=0)
    retained_results: int = Field(ge=0)

    @model_validator(mode="after")
    def validate_counts(self) -> "ExploreRunProgress":
        if self.total != sum(
            (
                self.pending,
                self.completed,
                self.reused,
                self.failed,
                self.blocked,
                self.cancelled,
            )
        ):
            raise ValueError("Run progress counts do not match the task total")
        return self


class ExploreRunView(StrictModel):
    run: InvestigationRun
    authority_reference: AuthorityReference | None = None
    currency: Literal["current", "outdated"]
    outdated_reasons: tuple[str, ...] = ()
    progress: ExploreRunProgress

    @model_validator(mode="after")
    def validate_currency(self) -> "ExploreRunView":
        if self.currency == "current" and self.outdated_reasons:
            raise ValueError("current Runs cannot contain outdated reasons")
        if self.currency == "outdated" and not self.outdated_reasons:
            raise ValueError("outdated Runs require reasons")
        if self.authority_reference is not None and (
            self.authority_reference.authority_kind != "run"
            or self.authority_reference.record_id != self.run.run_id
            or self.run.terminal_fingerprint is None
            or self.authority_reference.semantic_fingerprint
            != self.run.terminal_fingerprint
        ):
            raise ValueError("Run attachment does not match the terminal Run authority")
        return self


class ExploreStageView(StrictModel):
    investigation: InvestigationSummary
    focused: bool
    mode: WorkbenchMode
    current_question: QuestionRevision | None
    plans: tuple[ExplorePlanView, ...]
    plan_total: int = Field(ge=0)
    next_plan_cursor: str | None = None
    runs: tuple[ExploreRunView, ...]
    run_total: int = Field(ge=0)
    next_run_cursor: str | None = None
    permissions: tuple[WorkbenchActionPermission, ...]

    @model_validator(mode="after")
    def validate_stage_authority(self) -> "ExploreStageView":
        if self.current_question is not None:
            if (
                self.current_question.question_revision_id
                != self.investigation.current_question_revision_id
            ):
                raise ValueError("current Question does not match the Investigation")
        elif self.investigation.current_question_revision_id is not None:
            raise ValueError("current Question authority is missing")
        if self.plan_total < len(self.plans) or self.run_total < len(self.runs):
            raise ValueError("Explore totals cannot be smaller than returned pages")
        return self


class ExplorePlanningDraftRequest(StrictModel):
    """Analyst-owned inputs for a side-effect-free current-Question preflight."""

    goals: tuple[PlanningGoal, ...] = ()
    parameter_inputs: tuple[ParameterInput, ...] = ()
    analytical_choice_confirmations: tuple[AnalyticalChoiceConfirmation, ...] = ()
    enabled_extension_ids: tuple[str, ...] = ()


class CompareRunOption(StrictModel):
    run_id: str
    plan_id: str
    lifecycle: str
    currency: Literal["current", "outdated"]
    attached: bool
    created_at: AwareDatetime


class CompareResultView(StrictModel):
    task_id: str
    task_index: int = Field(ge=0)
    capability_id: str
    capability_version: int = Field(ge=1)
    result_type: str
    result_schema_version: int = Field(ge=1)
    measurement_category: Literal["measured", "derived", "descriptive"]
    task_state: str
    result_id: str | None = None
    result_fingerprint: str | None = None
    envelope: TaskResultEnvelope | None = None
    limitations: tuple[str, ...] = ()
    failure_code: str | None = None
    blocked_by_task_ids: tuple[str, ...] = ()
    load_error: str | None = None

    @model_validator(mode="after")
    def validate_result_identity(self) -> "CompareResultView":
        if self.envelope is not None and (
            self.result_id != self.envelope.result_id
            or self.result_fingerprint != self.envelope.result_fingerprint
            or self.result_type != self.envelope.result_type
            or self.result_schema_version != self.envelope.result_schema_version
        ):
            raise ValueError("Compare result identity does not match its envelope")
        if self.envelope is None and (self.result_id is not None or self.result_fingerprint is not None):
            if self.load_error is None:
                raise ValueError("unloaded Compare result identity requires an exact load error")
        return self


class CompareGoalGroup(StrictModel):
    goal: PlanningGoal
    goal_index: int = Field(ge=0)
    results: tuple[CompareResultView, ...]


class CompareEvidenceAccounting(StrictModel):
    expected_item_count: int = Field(ge=0)
    normalized_item_count: int = Field(ge=0)
    normalized_source_ids: tuple[str, ...] = ()
    missing_source_ids: tuple[str, ...] = ()
    complete: bool
    review_available: bool


class CompareStageView(StrictModel):
    investigation: InvestigationSummary
    focused: bool
    mode: WorkbenchMode
    current_question: QuestionRevision | None
    run_options: tuple[CompareRunOption, ...]
    selected_run_id: str | None = None
    selected_run_kind: Literal["current", "historical"] | None = None
    selected_run: ExploreRunView | None = None
    selected_plan: AnalysisPlan | None = None
    goal_groups: tuple[CompareGoalGroup, ...] = ()
    evidence: CompareEvidenceAccounting
    permissions: tuple[WorkbenchActionPermission, ...]

    @model_validator(mode="after")
    def validate_selection(self) -> "CompareStageView":
        selected = self.selected_run_id is not None
        if selected != all(
            value is not None
            for value in (self.selected_run_kind, self.selected_run, self.selected_plan)
        ):
            raise ValueError("Compare selection authority is incomplete")
        if self.selected_run is not None and self.selected_run.run.run_id != self.selected_run_id:
            raise ValueError("Compare Run selection does not match the Run authority")
        if self.selected_plan is not None and self.selected_run is not None and (
            self.selected_plan.plan_id != self.selected_run.run.plan_id
        ):
            raise ValueError("Compare Plan does not match the selected Run")
        return self


class ExplainGraphView(StrictModel):
    available: bool
    question_revision_id: str | None = None
    question_fingerprint: str | None = None
    record_revision: int | None = Field(default=None, ge=1)
    graph_fingerprint: str | None = None
    readiness: Literal["needs_review", "ready_for_scope", "stale"]
    integrity_status: Literal["valid", "orphaned_children", "missing_children", "unsupported"]
    integrity_diagnostics: tuple[str, ...] = ()
    total_record_count: int = Field(ge=0)
    candidate_count: int = Field(ge=0)


class ExplainEvaluationOption(StrictModel):
    disposition: Disposition
    eligible: bool
    structural_blockers: tuple[str, ...] = ()

    @model_validator(mode="after")
    def validate_eligibility(self) -> "ExplainEvaluationOption":
        if self.eligible == bool(self.structural_blockers):
            raise ValueError("eligible Evaluation options cannot have structural blockers")
        return self


class ExplainHypothesisView(StrictModel):
    hypothesis: HypothesisRecord
    current_revision: HypothesisRevision
    target: HypothesisEvaluationTarget | None = None
    target_current: bool = False
    candidate_set: CandidateSet | None = None
    evaluation: HypothesisEvaluationRevision | None = None
    evaluation_freshness: Literal["current", "outdated", "missing", "invalid"] | None = None
    evaluation_options: tuple[ExplainEvaluationOption, ...] = ()
    readiness: Literal["needs_review", "ready_for_scope", "stale"]

    @model_validator(mode="after")
    def validate_hypothesis_authority(self) -> "ExplainHypothesisView":
        if self.current_revision.hypothesis_revision_id != self.hypothesis.current_revision_id:
            raise ValueError("Explain Hypothesis current revision does not match its authority")
        if self.target is not None and self.target.hypothesis_id != self.hypothesis.hypothesis_id:
            raise ValueError("Explain target belongs to another Hypothesis")
        if self.candidate_set is not None and (
            self.target is None or self.candidate_set.target_id != self.target.target_id
        ):
            raise ValueError("Explain candidate set belongs to another target")
        if self.evaluation is not None and (
            self.target is None or self.evaluation.target_id != self.target.target_id
        ):
            raise ValueError("Explain Evaluation belongs to another target")
        return self


class ExplainRelationshipView(StrictModel):
    relationship: EvidenceRelationshipRevision
    evidence_item: EvidenceItem
    target: HypothesisEvaluationTarget
    hypothesis_id: str
    current: bool
    freshness: Literal["current", "outdated", "missing", "invalid"]

    @model_validator(mode="after")
    def validate_relationship_authority(self) -> "ExplainRelationshipView":
        if self.relationship.evidence_item_id != self.evidence_item.evidence_item_id:
            raise ValueError("Explain relationship source does not match its Evidence Item")
        if self.relationship.target_id != self.target.target_id:
            raise ValueError("Explain relationship target does not match its target authority")
        if self.target.hypothesis_id != self.hypothesis_id:
            raise ValueError("Explain relationship target belongs to another Hypothesis")
        return self


class ExplainEvidenceRow(StrictModel):
    evidence_item: EvidenceItem
    freshness: Literal["current", "outdated", "missing", "invalid"]
    relationships: tuple[ExplainRelationshipView, ...] = ()


class ExplainGapView(StrictModel):
    gap: EvidenceGap
    evaluation: HypothesisEvaluationRevision | None = None
    evaluation_freshness: Literal["current", "outdated", "missing", "invalid"]
    current: bool
    active: bool

    @model_validator(mode="after")
    def validate_gap_authority(self) -> "ExplainGapView":
        if self.evaluation is not None and self.evaluation.evaluation_id != self.gap.evaluation_id:
            raise ValueError("Explain gap does not match its Evaluation authority")
        if self.active and (not self.current or self.gap.stop_state != "awaiting_human"):
            raise ValueError("only a current awaiting-human gap can be active")
        return self


class ExplainProposalSetView(StrictModel):
    proposal_set: GapProposalSet
    current: bool


class ExplainGapPolicyView(StrictModel):
    policy_id: Literal["gap-policy-v1"] = "gap-policy-v1"
    policy_version: Literal[1] = 1
    maximum_active_gaps: Literal[5] = MAX_ACTIVE_GAPS
    maximum_proposals_per_gap: Literal[3] = MAX_PROPOSALS_PER_GAP
    maximum_proposals_per_evaluation: Literal[8] = MAX_PROPOSALS_PER_EVALUATION


class ExplainStageView(StrictModel):
    investigation: InvestigationSummary
    focused: bool
    mode: WorkbenchMode
    current_question: QuestionRevision | None
    graph: ExplainGraphView
    hypotheses: tuple[ExplainHypothesisView, ...]
    hypothesis_total: int = Field(ge=0)
    next_hypothesis_cursor: str | None = None
    evidence_rows: tuple[ExplainEvidenceRow, ...]
    evidence_total: int = Field(ge=0)
    next_evidence_cursor: str | None = None
    relationship_history: tuple[ExplainRelationshipView, ...]
    relationship_total: int = Field(ge=0)
    next_relationship_cursor: str | None = None
    gaps: tuple[ExplainGapView, ...]
    gap_total: int = Field(ge=0)
    active_gap_count: int = Field(ge=0)
    active_gap_counts_by_evaluation: dict[str, int]
    next_gap_cursor: str | None = None
    proposal_sets: tuple[ExplainProposalSetView, ...]
    proposal_set_total: int = Field(ge=0)
    next_proposal_set_cursor: str | None = None
    gap_policy: ExplainGapPolicyView
    permissions: tuple[WorkbenchActionPermission, ...]

    @model_validator(mode="after")
    def validate_bounded_pages(self) -> "ExplainStageView":
        if self.hypothesis_total < len(self.hypotheses):
            raise ValueError("Explain Hypothesis total is smaller than its page")
        if self.evidence_total < len(self.evidence_rows):
            raise ValueError("Explain Evidence total is smaller than its page")
        if self.relationship_total < len(self.relationship_history):
            raise ValueError("Explain relationship total is smaller than its page")
        if self.gap_total < len(self.gaps):
            raise ValueError("Explain gap total is smaller than its page")
        if self.proposal_set_total < len(self.proposal_sets):
            raise ValueError("Explain proposal-set total is smaller than its page")
        if sum(self.active_gap_counts_by_evaluation.values()) != self.active_gap_count:
            raise ValueError("Explain active-gap accounting does not match its total")
        if any(
            count < 0 or count > self.gap_policy.maximum_active_gaps
            for count in self.active_gap_counts_by_evaluation.values()
        ):
            raise ValueError("Explain active-gap accounting exceeds the per-Evaluation policy")
        return self


class ScopeCandidateView(StrictModel):
    candidate_id: str
    evidence_item: EvidenceItem
    item_freshness: Literal["current", "outdated", "missing", "invalid"]
    relationship: EvidenceRelationshipRevision | None = None
    relationship_current: bool = False
    relationship_freshness: Literal["current", "outdated", "missing", "invalid"] | None = None
    target: HypothesisEvaluationTarget | None = None
    hypothesis_id: str | None = None
    target_readiness: Literal["needs_review", "ready_for_scope", "stale"] | None = None
    evaluation: HypothesisEvaluationRevision | None = None
    evaluation_freshness: Literal["current", "outdated", "missing", "invalid"] | None = None
    eligible: bool
    ineligibility_reasons: tuple[str, ...] = ()

    @model_validator(mode="after")
    def validate_candidate(self) -> "ScopeCandidateView":
        if self.eligible == bool(self.ineligibility_reasons):
            raise ValueError("eligible Scope candidates cannot have ineligibility reasons")
        if self.relationship is None:
            if any(
                value is not None
                for value in (
                    self.relationship_freshness,
                    self.target,
                    self.hypothesis_id,
                    self.target_readiness,
                    self.evaluation,
                    self.evaluation_freshness,
                )
            ) or self.relationship_current:
                raise ValueError("unrelated Scope candidates cannot expose relationship authority")
        else:
            if self.relationship.evidence_item_id != self.evidence_item.evidence_item_id:
                raise ValueError("Scope candidate relationship does not match its Evidence Item")
            if self.target is None:
                if any(
                    value is not None
                    for value in (
                        self.hypothesis_id,
                        self.target_readiness,
                        self.evaluation,
                        self.evaluation_freshness,
                    )
                ):
                    raise ValueError("missing Scope target cannot expose dependent authority")
            else:
                if self.relationship.target_id != self.target.target_id:
                    raise ValueError("Scope candidate relationship does not match its target")
                if self.hypothesis_id != self.target.hypothesis_id:
                    raise ValueError("Scope candidate target does not match its Hypothesis")
                if self.evaluation is not None and self.evaluation.target_id != self.target.target_id:
                    raise ValueError("Scope candidate Evaluation does not match its target")
        return self


class ScopeRevisionView(StrictModel):
    scope: EvidenceScopeRevision
    current: bool
    freshness: Literal["current", "outdated", "missing", "invalid"]


class ScopeGraphView(StrictModel):
    available: bool
    question_revision_id: str | None = None
    record_revision: int | None = Field(default=None, ge=1)
    graph_fingerprint: str | None = None
    readiness: Literal["needs_review", "ready_for_scope", "stale"]
    integrity_status: Literal["valid", "orphaned_children", "missing_children", "unsupported"]
    integrity_diagnostics: tuple[str, ...] = ()
    current_scope_revision_id: str | None = None


class ScopeStageView(StrictModel):
    investigation: InvestigationSummary
    focused: bool
    mode: WorkbenchMode
    current_question: QuestionRevision | None
    graph: ScopeGraphView
    candidates: tuple[ScopeCandidateView, ...]
    candidate_total: int = Field(ge=0)
    eligible_candidate_count: int = Field(ge=0)
    next_candidate_cursor: str | None = None
    history: tuple[ScopeRevisionView, ...]
    history_total: int = Field(ge=0)
    next_history_cursor: str | None = None
    inclusion_roles: tuple[Literal["candidate_finding", "context", "limitation"], ...] = (
        "candidate_finding",
        "context",
        "limitation",
    )
    permissions: tuple[WorkbenchActionPermission, ...]

    @model_validator(mode="after")
    def validate_bounded_pages(self) -> "ScopeStageView":
        if self.candidate_total < len(self.candidates):
            raise ValueError("Scope candidate total is smaller than its page")
        if self.history_total < len(self.history):
            raise ValueError("Scope history total is smaller than its page")
        if self.eligible_candidate_count > self.candidate_total:
            raise ValueError("Scope eligible count exceeds the candidate total")
        if tuple(self.inclusion_roles) != ("candidate_finding", "context", "limitation"):
            raise ValueError("Scope inclusion roles are not in approved order")
        return self


class ScopeConfirmationView(StrictModel):
    confirmation: EvidenceScopeConfirmation
    selected_candidates: tuple[ScopeCandidateView, ...]
    omitted_adverse_candidates: tuple[ScopeCandidateView, ...]

    @model_validator(mode="after")
    def validate_confirmation_authority(self) -> "ScopeConfirmationView":
        selected_ids = {
            (
                item.evidence_item.evidence_item_id,
                item.relationship.relationship_revision_id,
            )
            for item in self.selected_candidates
            if item.relationship is not None
        }
        expected_ids = {
            (item.evidence_item_id, item.relationship_revision_id)
            for item in self.confirmation.selections
        }
        if selected_ids != expected_ids:
            raise ValueError("Scope confirmation selections do not match exact candidates")
        omitted_ids = {
            item.relationship.relationship_revision_id
            for item in self.omitted_adverse_candidates
            if item.relationship is not None
        }
        if omitted_ids != set(
            self.confirmation.omitted_adverse_relationship_revision_ids
        ):
            raise ValueError("Scope confirmation omissions do not match exact candidates")
        return self


class InvestigationWorkbenchService:
    """Compose presentation-only Workbench views from exact domain records."""

    def __init__(
        self,
        investigations: InvestigationService,
        *,
        dataset_fields: tuple[str, ...] = (),
    ):
        self.investigations = investigations
        root = investigations.store.analysis_root
        self.plan_store = PlanStore(root)
        self.execution_store = ExecutionStore(root)
        self.capability_registry = built_in_capability_registry()
        self.dataset_fields = tuple(sorted(dataset_fields))

    def analyst_notes(
        self,
        investigation_id: str,
        *,
        mode: WorkbenchMode = "desktop_authoring",
        target_cursor: str | None = None,
        target_limit: int = 100,
        note_cursor: str | None = None,
        note_limit: int = 50,
    ) -> AnalystNotePanelView:
        """Compose bounded human notes without changing Investigation authority."""
        for label, limit in (("target", target_limit), ("note", note_limit)):
            if limit < 1 or limit > MAX_PAGE_SIZE:
                raise InvestigationError(
                    f"Analyst note {label} page limit must be between 1 and {MAX_PAGE_SIZE}"
                )
        record = self.investigations.inspect(investigation_id)
        index = self.investigations.store.load_index()
        targets = _analyst_note_targets(record)
        target_page, next_target_cursor = _page_targets(
            targets, target_cursor, target_limit
        )
        targets_by_key = {
            (target.target_kind, target.target_id): target for target in targets
        }
        ordered_notes = sorted(record.annotations, key=lambda item: item.annotation_id)
        note_page, next_note_cursor = _page_by_id(
            ordered_notes,
            id_name="annotation_id",
            cursor=note_cursor,
            limit=note_limit,
            label="Analyst note",
        )
        notes = tuple(
            AnalystNoteView(
                annotation=annotation,
                current_revision=next(
                    revision
                    for revision in annotation.revisions
                    if revision.annotation_revision_id == annotation.current_revision_id
                ),
                target=targets_by_key[(annotation.target_kind, annotation.target_id)],
            )
            for annotation in note_page
        )
        return AnalystNotePanelView(
            investigation=self.investigations.inspect_summary(investigation_id),
            focused=index.focused_investigation_id == investigation_id,
            mode=mode,
            targets=target_page,
            target_total=len(targets),
            next_target_cursor=next_target_cursor,
            notes=notes,
            note_total=len(ordered_notes),
            next_note_cursor=next_note_cursor,
            permissions=workbench_permissions(mode),
        )

    def question_stage(
        self,
        investigation_id: str,
        *,
        mode: WorkbenchMode = "desktop_authoring",
        cursor: str | None = None,
        limit: int = DEFAULT_PAGE_SIZE,
    ) -> QuestionStageView:
        if limit < 1 or limit > MAX_PAGE_SIZE:
            raise InvestigationError(
                f"page limit must be between 1 and {MAX_PAGE_SIZE}"
            )
        record = self.investigations.inspect(investigation_id)
        index = self.investigations.store.load_index()
        summary = self.investigations.inspect_summary(investigation_id)
        ordered = sorted(
            record.question_revisions,
            key=lambda item: (-item.revision_number, item.question_revision_id),
        )
        if cursor is not None:
            cursor_index = next(
                (
                    position
                    for position, item in enumerate(ordered)
                    if item.question_revision_id == cursor
                ),
                None,
            )
            if cursor_index is None:
                raise InvestigationError("Question history cursor is not present")
            ordered = ordered[cursor_index + 1 :]
        page = ordered[:limit]
        current = next(
            (
                item
                for item in record.question_revisions
                if item.question_revision_id == record.current_question_revision_id
            ),
            None,
        )
        catalogue = built_in_question_catalogue().inspect()
        return QuestionStageView(
            investigation=summary,
            focused=index.focused_investigation_id == investigation_id,
            mode=mode,
            current_question=current,
            question_history=tuple(page),
            question_history_total=len(record.question_revisions),
            next_cursor=page[-1].question_revision_id if len(ordered) > limit else None,
            templates=catalogue.items,
            permissions=workbench_permissions(mode),
        )

    def explore_stage(
        self,
        investigation_id: str,
        *,
        mode: WorkbenchMode = "desktop_authoring",
        plan_cursor: str | None = None,
        plan_limit: int = 10,
        run_cursor: str | None = None,
        run_limit: int = 10,
    ) -> ExploreStageView:
        record = self.investigations.inspect(investigation_id)
        index = self.investigations.store.load_index()
        summary = self.investigations.inspect_summary(investigation_id)
        current_question = next(
            (
                item
                for item in record.question_revisions
                if item.question_revision_id == record.current_question_revision_id
            ),
            None,
        )
        plans, next_plan_cursor, plan_total = self.plan_store.list(
            investigation_id,
            cursor=plan_cursor,
            limit=plan_limit,
        )
        references_by_plan = _plan_references(record.authority_references)
        plan_views = tuple(
            ExplorePlanView(
                plan=plan,
                authority_reference=references_by_plan.get(plan.plan_id),
                currency=_plan_currency(
                    plan,
                    current_question,
                    self.investigations.store.analysis_root,
                    self.capability_registry,
                ),
                historical_replay_reasons=historical_replay_outdated_reasons(
                    plan,
                    record.current_question_revision_id,
                    self.capability_registry,
                ),
            )
            for plan in plans
        )
        runs, next_run_cursor = self.execution_store.list_runs(
            investigation_id,
            cursor=run_cursor,
            limit=run_limit,
        )
        references_by_run = _run_references(record.authority_references)
        run_views: list[ExploreRunView] = []
        for run in runs:
            try:
                run_plan = self.plan_store.load(investigation_id, run.plan_id)
            except InvestigationError:
                run_plan = None
            run_views.append(
                _run_view(
                    run,
                    references_by_run.get(run.run_id),
                    current_question,
                    run_plan,
                    self.investigations.store.analysis_root,
                    self.capability_registry,
                )
            )
        return ExploreStageView(
            investigation=summary,
            focused=index.focused_investigation_id == investigation_id,
            mode=mode,
            current_question=current_question,
            plans=plan_views,
            plan_total=plan_total,
            next_plan_cursor=next_plan_cursor,
            runs=tuple(run_views),
            run_total=self.execution_store.count_runs(investigation_id),
            next_run_cursor=next_run_cursor,
            permissions=workbench_permissions(mode),
        )

    def compare_stage(
        self,
        investigation_id: str,
        *,
        mode: WorkbenchMode = "desktop_authoring",
        run_id: str | None = None,
    ) -> CompareStageView:
        """Compose a result-value-neutral Compare view without refreshing evidence."""
        record = self.investigations.inspect(investigation_id)
        index = self.investigations.store.load_index()
        summary = self.investigations.inspect_summary(investigation_id)
        current_question = next(
            (
                item
                for item in record.question_revisions
                if item.question_revision_id == record.current_question_revision_id
            ),
            None,
        )
        runs, _ = self.execution_store.list_runs(investigation_id, limit=100)
        references = _run_references(record.authority_references)
        run_views: dict[str, ExploreRunView] = {}
        run_plans: dict[str, AnalysisPlan] = {}
        for run in runs:
            try:
                plan = self.plan_store.load(investigation_id, run.plan_id)
            except InvestigationError:
                plan = None
            view = _run_view(
                run,
                references.get(run.run_id),
                current_question,
                plan,
                self.investigations.store.analysis_root,
                self.capability_registry,
            )
            run_views[run.run_id] = view
            if plan is not None:
                run_plans[run.run_id] = plan

        ordered_views = sorted(
            run_views.values(),
            key=lambda item: (-item.run.created_at.timestamp(), item.run.run_id),
        )
        options = tuple(
            CompareRunOption(
                run_id=item.run.run_id,
                plan_id=item.run.plan_id,
                lifecycle=item.run.lifecycle,
                currency=item.currency,
                attached=item.authority_reference is not None
                and item.authority_reference.attachment_state == "active",
                created_at=item.run.created_at,
            )
            for item in ordered_views
        )

        selected_id = run_id
        if selected_id is None:
            current_attached = [
                item.run.run_id
                for item in ordered_views
                if item.currency == "current"
                and item.authority_reference is not None
                and item.authority_reference.attachment_state == "active"
            ]
            if len(current_attached) == 1:
                selected_id = current_attached[0]
        if selected_id is not None and selected_id not in run_views:
            raise InvestigationNotFoundError("Selected Compare Run does not exist")

        selected_run = run_views.get(selected_id) if selected_id else None
        selected_plan = run_plans.get(selected_id) if selected_id else None
        if selected_run is not None and selected_plan is None:
            raise InvestigationError("The selected Compare Run's Plan is unavailable")
        groups = (
            _compare_goal_groups(self.execution_store, selected_run.run, selected_plan)
            if selected_run is not None and selected_plan is not None
            else ()
        )
        accounting = _compare_evidence_accounting(
            EvidenceStore(self.investigations.store.analysis_root),
            investigation_id,
            current_question,
            selected_run.run if selected_run is not None else None,
        )
        selected_kind = None
        if selected_run is not None:
            selected_kind = (
                "current"
                if selected_run.currency == "current"
                and selected_run.authority_reference is not None
                and selected_run.authority_reference.attachment_state == "active"
                else "historical"
            )
        return CompareStageView(
            investigation=summary,
            focused=index.focused_investigation_id == investigation_id,
            mode=mode,
            current_question=current_question,
            run_options=options,
            selected_run_id=selected_id,
            selected_run_kind=selected_kind,
            selected_run=selected_run,
            selected_plan=selected_plan,
            goal_groups=groups,
            evidence=accounting,
            permissions=workbench_permissions(mode),
        )

    def explain_stage(
        self,
        investigation_id: str,
        *,
        mode: WorkbenchMode = "desktop_authoring",
        hypothesis_cursor: str | None = None,
        hypothesis_limit: int = 25,
        evidence_cursor: str | None = None,
        evidence_limit: int = 25,
        relationship_cursor: str | None = None,
        relationship_limit: int = 50,
        gap_cursor: str | None = None,
        gap_limit: int = 25,
        proposal_set_cursor: str | None = None,
        proposal_set_limit: int = 25,
    ) -> ExplainStageView:
        """Compose bounded Explain authority without creating or refreshing graph state."""
        for label, limit in (
            ("Hypothesis", hypothesis_limit),
            ("Evidence", evidence_limit),
            ("relationship", relationship_limit),
            ("gap", gap_limit),
            ("proposal set", proposal_set_limit),
        ):
            if limit < 1 or limit > MAX_PAGE_SIZE:
                raise InvestigationError(
                    f"{label} page limit must be between 1 and {MAX_PAGE_SIZE}"
                )
        record = self.investigations.inspect(investigation_id)
        index = self.investigations.store.load_index()
        summary = self.investigations.inspect_summary(investigation_id)
        current_question = next(
            (
                item
                for item in record.question_revisions
                if item.question_revision_id == record.current_question_revision_id
            ),
            None,
        )
        ordered_hypotheses = sorted(
            record.hypotheses,
            key=lambda item: (item.revisions[0].created_at, item.hypothesis_id),
        )
        hypothesis_page, next_hypothesis_cursor = _page_by_id(
            ordered_hypotheses,
            id_name="hypothesis_id",
            cursor=hypothesis_cursor,
            limit=hypothesis_limit,
            label="Hypothesis",
        )

        try:
            evidence = EvidenceService(self.investigations.store.analysis_root)
            inspection = evidence.inspect(investigation_id)
            graph = inspection.graph
        except InvestigationNotFoundError:
            hypothesis_views = tuple(
                _explain_hypothesis_view(item, None, None, None, None, current_question)
                for item in hypothesis_page
            )
            return ExplainStageView(
                investigation=summary,
                focused=index.focused_investigation_id == investigation_id,
                mode=mode,
                current_question=current_question,
                graph=ExplainGraphView(
                    available=False,
                    readiness="needs_review",
                    integrity_status="valid",
                    total_record_count=0,
                    candidate_count=0,
                ),
                hypotheses=hypothesis_views,
                hypothesis_total=len(ordered_hypotheses),
                next_hypothesis_cursor=next_hypothesis_cursor,
                evidence_rows=(),
                evidence_total=0,
                relationship_history=(),
                relationship_total=0,
                gaps=(),
                gap_total=0,
                active_gap_count=0,
                active_gap_counts_by_evaluation={},
                proposal_sets=(),
                proposal_set_total=0,
                gap_policy=ExplainGapPolicyView(),
                permissions=workbench_permissions(mode),
            )

        pointers_by_kind = {
            kind: sorted(
                (item for item in graph.pointers if item.record_kind == kind),
                key=lambda item: item.record_id,
            )
            for kind in ("item", "target", "relationship", "evaluation", "gap", "proposal_set")
        }
        targets = {
            item.target_id: item
            for item in (
                evidence.store.load_pointer(graph, pointer)
                for pointer in pointers_by_kind["target"]
            )
            if isinstance(item, HypothesisEvaluationTarget)
        }
        evaluations = {
            item.evaluation_id: item
            for item in (
                evidence.store.load_pointer(graph, pointer)
                for pointer in pointers_by_kind["evaluation"]
            )
            if isinstance(item, HypothesisEvaluationRevision)
        }
        current_target_by_hypothesis = {
            targets[target_id].hypothesis_id: targets[target_id]
            for target_id in graph.current_target_ids
            if target_id in targets
        }
        candidate_by_target = {item.target_id: item for item in graph.candidate_sets}
        current_evaluation_by_target = {
            evaluations[evaluation_id].target_id: evaluations[evaluation_id]
            for evaluation_id in graph.current_evaluation_ids
            if evaluation_id in evaluations
        }
        hypothesis_views = tuple(
            _explain_hypothesis_view(
                item,
                current_target_by_hypothesis.get(item.hypothesis_id),
                candidate_by_target,
                current_evaluation_by_target,
                evidence,
                current_question,
                graph=graph,
            )
            for item in hypothesis_page
        )

        item_pointers, next_evidence_cursor = _page_pointers(
            pointers_by_kind["item"], evidence_cursor, evidence_limit, "Evidence"
        )
        items = tuple(
            item
            for item in (evidence.store.load_pointer(graph, pointer) for pointer in item_pointers)
            if isinstance(item, EvidenceItem)
        )
        all_relationships = tuple(
            item
            for item in (
                evidence.store.load_pointer(graph, pointer)
                for pointer in pointers_by_kind["relationship"]
            )
            if isinstance(item, EvidenceRelationshipRevision)
        )
        active_hypothesis_ids = {
            item.hypothesis_id for item in record.hypotheses if item.lifecycle == "active"
        }
        current_relationship_ids = set(graph.current_relationship_revision_ids)
        current_matrix_relationships = tuple(
            item
            for item in all_relationships
            if item.relationship_revision_id in current_relationship_ids
            and targets.get(item.target_id) is not None
            and targets[item.target_id].hypothesis_id in active_hypothesis_ids
        )
        evidence_rows = tuple(
            ExplainEvidenceRow(
                evidence_item=item,
                freshness=evidence.item_freshness(item),
                relationships=tuple(
                    _explain_relationship_view(
                        relationship, item, targets[relationship.target_id], evidence, graph
                    )
                    for relationship in current_matrix_relationships
                    if relationship.evidence_item_id == item.evidence_item_id
                ),
            )
            for item in items
        )

        relationship_pointers, next_relationship_cursor = _page_pointers(
            pointers_by_kind["relationship"],
            relationship_cursor,
            relationship_limit,
            "relationship",
        )
        relationship_history = tuple(
            _explain_relationship_view(
                relationship,
                evidence.store.load_record(graph, "item", relationship.evidence_item_id),
                targets[relationship.target_id],
                evidence,
                graph,
            )
            for relationship in (
                evidence.store.load_pointer(graph, pointer)
                for pointer in relationship_pointers
            )
            if isinstance(relationship, EvidenceRelationshipRevision)
            and relationship.target_id in targets
        )
        gap_pointers, next_gap_cursor = _page_pointers(
            pointers_by_kind["gap"], gap_cursor, gap_limit, "gap"
        )
        current_gap_ids = set(graph.current_gap_ids)
        active_gap_ids = set(graph.active_gap_ids)
        active_gap_counts_by_evaluation: dict[str, int] = {}
        for pointer in pointers_by_kind["gap"]:
            if pointer.record_id not in active_gap_ids:
                continue
            active_gap = evidence.store.load_pointer(graph, pointer)
            if isinstance(active_gap, EvidenceGap):
                active_gap_counts_by_evaluation[active_gap.evaluation_id] = (
                    active_gap_counts_by_evaluation.get(active_gap.evaluation_id, 0) + 1
                )
        gaps = tuple(
            ExplainGapView(
                gap=gap,
                evaluation=evaluations.get(gap.evaluation_id),
                evaluation_freshness=(
                    evidence.evaluation_freshness(graph, evaluations[gap.evaluation_id])
                    if gap.evaluation_id in evaluations
                    else "missing"
                ),
                current=gap.gap_id in current_gap_ids,
                active=gap.gap_id in active_gap_ids,
            )
            for gap in (
                evidence.store.load_pointer(graph, pointer) for pointer in gap_pointers
            )
            if isinstance(gap, EvidenceGap)
        )
        proposal_set_pointers, next_proposal_set_cursor = _page_pointers(
            pointers_by_kind["proposal_set"],
            proposal_set_cursor,
            proposal_set_limit,
            "proposal set",
        )
        current_proposal_set_ids = set(graph.current_proposal_set_ids)
        proposal_sets = tuple(
            ExplainProposalSetView(
                proposal_set=proposal_set,
                current=proposal_set.proposal_set_id in current_proposal_set_ids,
            )
            for proposal_set in (
                evidence.store.load_pointer(graph, pointer)
                for pointer in proposal_set_pointers
            )
            if isinstance(proposal_set, GapProposalSet)
        )
        return ExplainStageView(
            investigation=summary,
            focused=index.focused_investigation_id == investigation_id,
            mode=mode,
            current_question=current_question,
            graph=ExplainGraphView(
                available=True,
                question_revision_id=graph.question_revision_id,
                question_fingerprint=graph.question_fingerprint,
                record_revision=graph.record_revision,
                graph_fingerprint=graph.graph_fingerprint,
                readiness=inspection.readiness,
                integrity_status=inspection.integrity_status,
                integrity_diagnostics=inspection.integrity_diagnostics,
                total_record_count=inspection.total_count,
                candidate_count=sum(len(item.entries) for item in graph.candidate_sets),
            ),
            hypotheses=hypothesis_views,
            hypothesis_total=len(ordered_hypotheses),
            next_hypothesis_cursor=next_hypothesis_cursor,
            evidence_rows=evidence_rows,
            evidence_total=len(pointers_by_kind["item"]),
            next_evidence_cursor=next_evidence_cursor,
            relationship_history=relationship_history,
            relationship_total=len(pointers_by_kind["relationship"]),
            next_relationship_cursor=next_relationship_cursor,
            gaps=gaps,
            gap_total=len(pointers_by_kind["gap"]),
            active_gap_count=len(graph.active_gap_ids),
            active_gap_counts_by_evaluation=dict(sorted(active_gap_counts_by_evaluation.items())),
            next_gap_cursor=next_gap_cursor,
            proposal_sets=proposal_sets,
            proposal_set_total=len(pointers_by_kind["proposal_set"]),
            next_proposal_set_cursor=next_proposal_set_cursor,
            gap_policy=ExplainGapPolicyView(),
            permissions=workbench_permissions(mode),
        )

    def scope_stage(
        self,
        investigation_id: str,
        *,
        mode: WorkbenchMode = "desktop_authoring",
        candidate_cursor: str | None = None,
        candidate_limit: int = 25,
        history_cursor: str | None = None,
        history_limit: int = 25,
    ) -> ScopeStageView:
        """Compose bounded promotion eligibility without creating Scope authority."""
        scope_page_limits = {"candidate": 200, "history": MAX_PAGE_SIZE}
        for label, limit in (("candidate", candidate_limit), ("history", history_limit)):
            if limit < 1 or limit > scope_page_limits[label]:
                raise InvestigationError(
                    f"Scope {label} page limit must be between 1 and {scope_page_limits[label]}"
                )
        record = self.investigations.inspect(investigation_id)
        index = self.investigations.store.load_index()
        summary = self.investigations.inspect_summary(investigation_id)
        current_question = next(
            (
                item
                for item in record.question_revisions
                if item.question_revision_id == record.current_question_revision_id
            ),
            None,
        )
        base = {
            "investigation": summary,
            "focused": index.focused_investigation_id == investigation_id,
            "mode": mode,
            "current_question": current_question,
            "permissions": workbench_permissions(mode),
        }
        try:
            evidence = EvidenceService(self.investigations.store.analysis_root)
            inspection = evidence.inspect(investigation_id)
            graph = inspection.graph
        except InvestigationNotFoundError:
            return ScopeStageView(
                **base,
                graph=ScopeGraphView(
                    available=False,
                    readiness="needs_review",
                    integrity_status="valid",
                ),
                candidates=(),
                candidate_total=0,
                eligible_candidate_count=0,
                history=(),
                history_total=0,
            )

        pointers_by_kind = {
            kind: sorted(
                (pointer for pointer in graph.pointers if pointer.record_kind == kind),
                key=lambda pointer: pointer.record_id,
            )
            for kind in ("item", "target", "relationship", "evaluation", "scope")
        }
        items = tuple(
            item
            for item in (
                evidence.store.load_pointer(graph, pointer)
                for pointer in pointers_by_kind["item"]
            )
            if isinstance(item, EvidenceItem)
        )
        targets = {
            item.target_id: item
            for item in (
                evidence.store.load_pointer(graph, pointer)
                for pointer in pointers_by_kind["target"]
            )
            if isinstance(item, HypothesisEvaluationTarget)
        }
        relationships = tuple(
            item
            for item in (
                evidence.store.load_pointer(graph, pointer)
                for pointer in pointers_by_kind["relationship"]
            )
            if isinstance(item, EvidenceRelationshipRevision)
            and item.relationship_revision_id in graph.current_relationship_revision_ids
        )
        evaluations = {
            item.target_id: item
            for item in (
                evidence.store.load_pointer(graph, pointer)
                for pointer in pointers_by_kind["evaluation"]
            )
            if isinstance(item, HypothesisEvaluationRevision)
            and item.evaluation_id in graph.current_evaluation_ids
        }
        relationships_by_item: dict[str, list[EvidenceRelationshipRevision]] = {}
        for relationship in relationships:
            relationships_by_item.setdefault(relationship.evidence_item_id, []).append(relationship)
        candidates: list[ScopeCandidateView] = []
        for item in items:
            item_relationships = relationships_by_item.get(item.evidence_item_id, [])
            if not item_relationships:
                candidates.append(
                    _scope_candidate_view(
                        evidence,
                        graph,
                        item,
                        question_current=(
                            current_question is not None
                            and graph.question_revision_id
                            == current_question.question_revision_id
                        ),
                    )
                )
                continue
            candidates.extend(
                _scope_candidate_view(
                    evidence,
                    graph,
                    item,
                    relationship=relationship,
                    target=targets.get(relationship.target_id),
                    evaluation=evaluations.get(relationship.target_id),
                    question_current=(
                        current_question is not None
                        and graph.question_revision_id
                        == current_question.question_revision_id
                    ),
                )
                for relationship in sorted(
                    item_relationships,
                    key=lambda child: (child.target_id, child.relationship_revision_id),
                )
            )
        ordered_candidates = tuple(sorted(candidates, key=lambda item: item.candidate_id))
        candidate_page, next_candidate_cursor = _page_by_id(
            ordered_candidates,
            id_name="candidate_id",
            cursor=candidate_cursor,
            limit=candidate_limit,
            label="Scope candidate",
        )

        scopes = sorted(
            (
                item
                for item in (
                    evidence.store.load_pointer(graph, pointer)
                    for pointer in pointers_by_kind["scope"]
                )
                if isinstance(item, EvidenceScopeRevision)
            ),
            key=lambda item: (-item.confirmed_at.timestamp(), item.scope_revision_id),
        )
        history_page, next_history_cursor = _page_by_id(
            scopes,
            id_name="scope_revision_id",
            cursor=history_cursor,
            limit=history_limit,
            label="Scope history",
        )
        history = tuple(
            ScopeRevisionView(
                scope=scope,
                current=scope.scope_revision_id == graph.current_scope_revision_id,
                freshness=evidence.scope_freshness(graph, scope),
            )
            for scope in history_page
        )
        return ScopeStageView(
            **base,
            graph=ScopeGraphView(
                available=True,
                question_revision_id=graph.question_revision_id,
                record_revision=graph.record_revision,
                graph_fingerprint=graph.graph_fingerprint,
                readiness=inspection.readiness,
                integrity_status=inspection.integrity_status,
                integrity_diagnostics=inspection.integrity_diagnostics,
                current_scope_revision_id=graph.current_scope_revision_id,
            ),
            candidates=candidate_page,
            candidate_total=len(ordered_candidates),
            eligible_candidate_count=sum(item.eligible for item in ordered_candidates),
            next_candidate_cursor=next_candidate_cursor,
            history=history,
            history_total=len(scopes),
            next_history_cursor=next_history_cursor,
        )

    def scope_confirmation(
        self,
        investigation_id: str,
        selections: tuple[EvidenceScopeSelection, ...],
    ) -> ScopeConfirmationView:
        """Compose an exact, side-effect-free Scope confirmation summary."""
        evidence = EvidenceService(self.investigations.store.analysis_root)
        graph = evidence.store.load_graph(investigation_id)
        confirmation = evidence.preview_scope(investigation_id, tuple(selections))
        record = self.investigations.inspect(investigation_id)
        question_current = (
            record.current_question_revision_id is not None
            and graph.question_revision_id == record.current_question_revision_id
        )
        targets = {
            item.target_id: item
            for item in (
                evidence.store.load_pointer(graph, pointer)
                for pointer in graph.pointers
                if pointer.record_kind == "target"
            )
            if isinstance(item, HypothesisEvaluationTarget)
        }
        evaluations = {
            item.evaluation_id: item
            for item in (
                evidence.store.load_pointer(graph, pointer)
                for pointer in graph.pointers
                if pointer.record_kind == "evaluation"
            )
            if isinstance(item, HypothesisEvaluationRevision)
        }
        current_evaluations = {
            evaluation_id: evaluation
            for evaluation_id, evaluation in evaluations.items()
            if evaluation_id in graph.current_evaluation_ids
        }

        def candidate_for(
            evidence_item_id: str,
            relationship_revision_id: str,
            evaluation_id: str | None,
        ) -> ScopeCandidateView:
            item = evidence.store.load_record(graph, "item", evidence_item_id)
            relationship = evidence.store.load_record(
                graph, "relationship", relationship_revision_id
            )
            if not isinstance(item, EvidenceItem) or not isinstance(
                relationship, EvidenceRelationshipRevision
            ):
                raise InvestigationError("Scope confirmation authority is invalid")
            target = targets.get(relationship.target_id)
            evaluation = (
                evaluations.get(evaluation_id)
                if evaluation_id is not None
                else None
            )
            return _scope_candidate_view(
                evidence,
                graph,
                item,
                relationship=relationship,
                target=target,
                evaluation=evaluation,
                question_current=question_current,
            )

        selected = tuple(
            candidate_for(
                selection.evidence_item_id,
                selection.relationship_revision_id,
                selection.evaluation_id,
            )
            for selection in confirmation.selections
        )
        omitted = tuple(
            candidate_for(
                relationship.evidence_item_id,
                relationship.relationship_revision_id,
                next(
                    (
                        evaluation.evaluation_id
                        for evaluation in current_evaluations.values()
                        if evaluation.target_id == relationship.target_id
                    ),
                    None,
                ),
            )
            for relationship in (
                evidence.store.load_record(graph, "relationship", relationship_id)
                for relationship_id in confirmation.omitted_adverse_relationship_revision_ids
            )
            if isinstance(relationship, EvidenceRelationshipRevision)
        )
        return ScopeConfirmationView(
            confirmation=confirmation,
            selected_candidates=selected,
            omitted_adverse_candidates=omitted,
        )

    def preflight_current_question(
        self,
        investigation_id: str,
        draft: ExplorePlanningDraftRequest,
    ) -> AnalysisPlan:
        """Check explicit planning inputs without persisting a Plan or starting a Run."""
        record = self.investigations.inspect(investigation_id)
        current_question = next(
            (
                item
                for item in record.question_revisions
                if item.question_revision_id == record.current_question_revision_id
            ),
            None,
        )
        if current_question is None:
            raise InvestigationError("A current Question is required before planning")
        allowed_sessions = {
            item.session_id: item for item in current_question.content.sessions
        }
        invalid_goal_sessions = sorted(
            {
                goal.session_id
                for goal in draft.goals
                if goal.session_id not in allowed_sessions
            }
        )
        if invalid_goal_sessions:
            raise InvestigationError(
                "Planning goals must use sessions selected by the current Question"
            )
        raw = _analysis_payload(self.investigations.store.analysis_root)
        sessions = {
            item.get("session_id"): item
            for item in raw.get("sessions", [])
            if isinstance(item, dict)
        }
        snapshots = tuple(
            _snapshot_metadata(
                selection,
                sessions.get(selection.session_id),
                self.dataset_fields,
            )
            for selection in current_question.content.sessions
        )
        request = PlanningRequest(
            analysis_id=str(raw["analysis_id"]),
            investigation_id=investigation_id,
            question_revision_id=current_question.question_revision_id,
            question_fingerprint=current_question.question_fingerprint,
            goals=draft.goals,
            parameter_inputs=draft.parameter_inputs,
            analytical_choice_confirmations=draft.analytical_choice_confirmations,
            snapshots=snapshots,
            enabled_extension_ids=draft.enabled_extension_ids,
        )
        return DeterministicPlanner(self.capability_registry).preflight(request)


def _plan_references(
    references: tuple[AuthorityReference, ...],
) -> dict[str, AuthorityReference]:
    grouped: dict[str, list[AuthorityReference]] = {}
    for reference in references:
        if reference.authority_kind == "plan":
            grouped.setdefault(reference.record_id, []).append(reference)
    return {
        plan_id: max(
            values,
            key=lambda item: (
                item.attachment_state == "active",
                item.attached_at,
                item.authority_reference_id,
            ),
        )
        for plan_id, values in grouped.items()
    }


def _run_references(
    references: tuple[AuthorityReference, ...],
) -> dict[str, AuthorityReference]:
    grouped: dict[str, list[AuthorityReference]] = {}
    for reference in references:
        if reference.authority_kind == "run":
            grouped.setdefault(reference.record_id, []).append(reference)
    return {
        run_id: max(
            values,
            key=lambda item: (
                item.attachment_state == "active",
                item.attached_at,
                item.authority_reference_id,
            ),
        )
        for run_id, values in grouped.items()
    }


def _plan_currency(
    plan: AnalysisPlan,
    current_question: QuestionRevision | None,
    analysis_root,
    registry: AnalyticalCapabilityRegistry,
) -> PlanCurrency:
    if current_question is None:
        return PlanCurrency(
            status="outdated",
            mismatch_reasons=("current_question_missing",),
        )
    request = _current_planning_request(plan, current_question, analysis_root)
    return compare_plan_currency(plan, request, registry)


def _current_planning_request(
    plan: AnalysisPlan,
    current_question: QuestionRevision,
    analysis_root,
) -> PlanningRequest:
    raw = _analysis_payload(analysis_root)
    sessions = {
        item.get("session_id"): item
        for item in raw.get("sessions", [])
        if isinstance(item, dict)
    }
    snapshots = []
    for previous in plan.planning_request.snapshots:
        session = sessions.get(previous.session_id)
        snapshot = session.get("snapshot") if isinstance(session, dict) else None
        snapshots.append(
            previous.model_copy(
                update={
                    "snapshot_id": (
                        snapshot.get("snapshot_id") if isinstance(snapshot, dict) else None
                    ),
                    "dataset_hash": (
                        snapshot.get("dataset_hash") if isinstance(snapshot, dict) else None
                    ),
                    "coverage": (
                        snapshot.get("coverage", {})
                        if isinstance(snapshot, dict)
                        else {}
                    ),
                }
            )
        )
    return plan.planning_request.model_copy(
        update={
            "question_revision_id": current_question.question_revision_id,
            "question_fingerprint": current_question.question_fingerprint,
            "snapshots": tuple(snapshots),
        }
    )


def _analysis_payload(analysis_root) -> dict:
    analysis_path = analysis_root / "analysis.json"
    raw = json.loads(analysis_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict) or not isinstance(raw.get("analysis_id"), str):
        raise InvestigationError("Analysis identity is unavailable for planning")
    return raw


def _snapshot_metadata(
    selection,
    session: dict | None,
    dataset_fields: tuple[str, ...],
) -> SnapshotMetadata:
    snapshot = session.get("snapshot") if isinstance(session, dict) else None
    snapshot = snapshot if isinstance(snapshot, dict) else None
    return SnapshotMetadata(
        session_id=selection.session_id,
        competitive_session_type=selection.competitive_session_type,
        snapshot_id=snapshot.get("snapshot_id") if snapshot else None,
        dataset_hash=snapshot.get("dataset_hash") if snapshot else None,
        dataset_fields=dataset_fields if snapshot else (),
        metadata={"session": selection.session_name},
        coverage=snapshot.get("coverage", {}) if snapshot else {},
        quality={},
    )


def _run_view(
    run: InvestigationRun,
    authority_reference: AuthorityReference | None,
    current_question: QuestionRevision | None,
    plan: AnalysisPlan | None,
    analysis_root,
    registry: AnalyticalCapabilityRegistry,
) -> ExploreRunView:
    reasons: set[str] = set()
    if current_question is None:
        reasons.add("current_question_missing")
    elif run.question_revision_id != current_question.question_revision_id:
        reasons.add("question_revision_changed")
    if plan is None:
        reasons.add("plan_unavailable")
    else:
        if run.plan_fingerprint != plan.plan_fingerprint:
            reasons.add("plan_fingerprint_changed")
        currency = _plan_currency(plan, current_question, analysis_root, registry)
        reasons.update(currency.mismatch_reasons)
    counts = {
        state: sum(task.state == state for task in run.tasks)
        for state in (
            "pending",
            "ready",
            "waiting_for_result",
            "running",
            "reused",
            "succeeded",
            "failed",
            "blocked",
            "cancelled",
        )
    }
    current_task = next(
        (
            task.task_id
            for task in run.tasks
            if task.state in {"running", "waiting_for_result", "ready"}
        ),
        None,
    )
    progress = ExploreRunProgress(
        total=len(run.tasks),
        current_task_id=current_task,
        pending=(
            counts["pending"]
            + counts["ready"]
            + counts["waiting_for_result"]
            + counts["running"]
        ),
        completed=counts["succeeded"],
        reused=counts["reused"],
        failed=counts["failed"],
        blocked=counts["blocked"],
        cancelled=counts["cancelled"],
        retained_results=len(run.retained_goal_result_ids),
    )
    ordered_reasons = tuple(sorted(reasons))
    return ExploreRunView(
        run=run,
        authority_reference=authority_reference,
        currency="outdated" if ordered_reasons else "current",
        outdated_reasons=ordered_reasons,
        progress=progress,
        )


def _scope_candidate_view(
    evidence: EvidenceService,
    graph,
    item: EvidenceItem,
    *,
    relationship: EvidenceRelationshipRevision | None = None,
    target: HypothesisEvaluationTarget | None = None,
    evaluation: HypothesisEvaluationRevision | None = None,
    question_current: bool = True,
) -> ScopeCandidateView:
    item_freshness = evidence.item_freshness(item)
    reasons: list[str] = []
    relationship_freshness = None
    target_readiness = None
    evaluation_freshness = None
    if not question_current:
        reasons.append("question_revision_outdated")
    if item_freshness != "current":
        reasons.append(f"evidence_item_{item_freshness}")
    if relationship is None:
        reasons.append("accepted_relationship_missing")
    else:
        relationship_freshness = evidence.relationship_freshness(graph, relationship)
        if relationship_freshness != "current":
            reasons.append(f"relationship_{relationship_freshness}")
        if relationship.review_status != "accepted":
            reasons.append("relationship_not_accepted")
        if target is None:
            reasons.append("target_missing")
        else:
            target_readiness = evidence.readiness(graph, (target.target_id,))
            if target.target_id not in graph.current_target_ids:
                reasons.append("target_not_current")
            if target_readiness != "ready_for_scope":
                reasons.append("target_not_ready_for_scope")
            if evaluation is not None:
                evaluation_freshness = evidence.evaluation_freshness(graph, evaluation)
    relationship_id = (
        relationship.relationship_revision_id if relationship is not None else "unrelated"
    )
    return ScopeCandidateView(
        candidate_id=f"{item.evidence_item_id}:{relationship_id}",
        evidence_item=item,
        item_freshness=item_freshness,
        relationship=relationship,
        relationship_current=(
            relationship is not None
            and relationship.relationship_revision_id
            in graph.current_relationship_revision_ids
        ),
        relationship_freshness=relationship_freshness,
        target=target,
        hypothesis_id=target.hypothesis_id if target is not None else None,
        target_readiness=target_readiness,
        evaluation=evaluation,
        evaluation_freshness=evaluation_freshness,
        eligible=not reasons,
        ineligibility_reasons=tuple(dict.fromkeys(reasons)),
    )


def _compare_goal_groups(
    store: ExecutionStore,
    run: InvestigationRun,
    plan: AnalysisPlan,
) -> tuple[CompareGoalGroup, ...]:
    tasks = {item.task_id: item for item in run.tasks}
    result_views: dict[str, CompareResultView] = {}
    for task_index, node in enumerate(plan.nodes):
        task = tasks.get(node.task_id)
        if task is None:
            result_views[node.task_id] = CompareResultView(
                task_id=node.task_id,
                task_index=task_index,
                capability_id=node.capability_id,
                capability_version=node.capability_version,
                result_type=node.result_type,
                result_schema_version=node.result_schema_version,
                measurement_category=node.measurement_category,
                task_state="missing",
                limitations=tuple(node.limitations),
                load_error="Run task record is missing",
            )
            continue
        envelope = None
        load_error = None
        if task.state in {"reused", "succeeded"} and task.reuse_key is not None:
            try:
                envelope = store.load_result(task.reuse_key)
            except InvestigationError as exc:
                load_error = str(exc)[:2_000]
        limitations = tuple(
            dict.fromkeys(
                (*node.limitations, *task.limitations, *(envelope.result.limitations if envelope else ()))
            )
        )
        result_views[node.task_id] = CompareResultView(
            task_id=node.task_id,
            task_index=task_index,
            capability_id=node.capability_id,
            capability_version=node.capability_version,
            result_type=node.result_type,
            result_schema_version=node.result_schema_version,
            measurement_category=node.measurement_category,
            task_state=task.state,
            result_id=task.result_id,
            result_fingerprint=task.result_fingerprint,
            envelope=envelope,
            limitations=limitations,
            failure_code=task.failure_code,
            blocked_by_task_ids=task.blocked_by_task_ids,
            load_error=load_error,
        )
    return tuple(
        CompareGoalGroup(
            goal=goal,
            goal_index=goal_index,
            results=tuple(
                result_views[node.task_id]
                for node in plan.nodes
                if goal.goal_id in node.goal_ids
            ),
        )
        for goal_index, goal in enumerate(plan.planning_request.goals)
    )


def _compare_evidence_accounting(
    store: EvidenceStore,
    investigation_id: str,
    current_question: QuestionRevision | None,
    run: InvestigationRun | None,
) -> CompareEvidenceAccounting:
    if current_question is None or run is None:
        return CompareEvidenceAccounting(
            expected_item_count=0,
            normalized_item_count=0,
            complete=False,
            review_available=False,
        )
    expected_sources = tuple(
        dict.fromkeys(
            task.result_id
            if task.state in {"reused", "succeeded"} and task.result_id is not None
            else f"{run.run_id}:{task.task_id}"
            for task in run.tasks
        )
    )
    normalized: set[str] = set()
    try:
        graph = store.load_graph(investigation_id)
        if graph.question_revision_id == current_question.question_revision_id:
            for pointer in graph.pointers:
                if pointer.record_kind != "item":
                    continue
                record = store.load_pointer(graph, pointer)
                if isinstance(record, EvidenceItem) and record.source.source_id in expected_sources:
                    normalized.add(record.source.source_id)
    except InvestigationNotFoundError:
        pass
    ordered_normalized = tuple(item for item in expected_sources if item in normalized)
    missing = tuple(item for item in expected_sources if item not in normalized)
    return CompareEvidenceAccounting(
        expected_item_count=len(expected_sources),
        normalized_item_count=len(ordered_normalized),
        normalized_source_ids=ordered_normalized,
        missing_source_ids=missing,
        complete=bool(expected_sources) and not missing,
        review_available=bool(ordered_normalized),
    )


def _page_by_id(items, *, id_name: str, cursor: str | None, limit: int, label: str):
    start = 0
    if cursor is not None:
        identities = [getattr(item, id_name) for item in items]
        if cursor not in identities:
            raise InvestigationError(f"{label} cursor is not present")
        start = identities.index(cursor) + 1
    page = items[start : start + limit]
    next_cursor = (
        getattr(page[-1], id_name) if page and start + len(page) < len(items) else None
    )
    return tuple(page), next_cursor


def _analyst_note_targets(record: InvestigationRecord) -> tuple[AnalystNoteTargetView, ...]:
    targets = [
        AnalystNoteTargetView(
            target_kind="investigation",
            target_id=record.investigation_id,
            label=record.title,
            status=record.lifecycle,
        )
    ]
    for question in record.question_revisions:
        current = question.question_revision_id == record.current_question_revision_id
        targets.append(
            AnalystNoteTargetView(
                target_kind="question_revision",
                target_id=question.question_revision_id,
                label=f"Question revision {question.revision_number}",
                status="current" if current else "history",
                question_revision_id=question.question_revision_id,
            )
        )
        for interval in question.content.intervals:
            targets.append(
                AnalystNoteTargetView(
                    target_kind="scope_selection",
                    target_id=interval.interval_id,
                    label=interval.label or f"{interval.kind.replace('_', ' ')} interval",
                    status="current Question" if current else "historical Question",
                    question_revision_id=question.question_revision_id,
                )
            )
        for group_name, group in (
            ("Assumption", question.content.assumptions),
            ("Known unknown", question.content.known_unknowns),
            ("Exclusion", question.content.exclusions),
            ("Constraint", question.content.constraints),
        ):
            targets.extend(
                AnalystNoteTargetView(
                    target_kind="scope_selection",
                    target_id=statement.statement_id,
                    label=_bounded_target_label(f"{group_name}: {statement.text}"),
                    status="current Question" if current else "history Question",
                    question_revision_id=question.question_revision_id,
                )
                for statement in group
            )
    for hypothesis in record.hypotheses:
        current_revision = next(
            item
            for item in hypothesis.revisions
            if item.hypothesis_revision_id == hypothesis.current_revision_id
        )
        targets.append(
            AnalystNoteTargetView(
                target_kind="hypothesis",
                target_id=hypothesis.hypothesis_id,
                label=_bounded_target_label(current_revision.text),
                status=hypothesis.lifecycle,
            )
        )
    targets.extend(
        AnalystNoteTargetView(
            target_kind="authority_reference",
            target_id=reference.authority_reference_id,
            label=_bounded_target_label(
                f"{reference.authority_kind.title()} {reference.record_id}"
            ),
            status=reference.attachment_state,
            question_revision_id=reference.question_revision_id,
        )
        for reference in record.authority_references
    )
    order = {
        "investigation": 0,
        "question_revision": 1,
        "hypothesis": 2,
        "scope_selection": 3,
        "authority_reference": 4,
    }
    return tuple(sorted(targets, key=lambda item: (order[item.target_kind], item.target_id)))


def _bounded_target_label(value: str) -> str:
    return value if len(value) <= 500 else f"{value[:497]}..."


def _page_targets(
    targets: tuple[AnalystNoteTargetView, ...], cursor: str | None, limit: int
):
    identities = [f"{item.target_kind}:{item.target_id}" for item in targets]
    start = 0
    if cursor is not None:
        if cursor not in identities:
            raise InvestigationError("Analyst note target cursor is not present")
        start = identities.index(cursor) + 1
    page = targets[start : start + limit]
    next_cursor = (
        f"{page[-1].target_kind}:{page[-1].target_id}"
        if page and start + len(page) < len(targets)
        else None
    )
    return tuple(page), next_cursor


def _page_pointers(pointers, cursor: str | None, limit: int, label: str):
    start = 0
    if cursor is not None:
        identities = [f"{item.record_kind}:{item.record_id}" for item in pointers]
        if cursor not in identities:
            raise InvestigationError(f"{label} cursor is not present")
        start = identities.index(cursor) + 1
    page = pointers[start : start + limit]
    next_cursor = (
        f"{page[-1].record_kind}:{page[-1].record_id}"
        if page and start + len(page) < len(pointers)
        else None
    )
    return tuple(page), next_cursor


def _explain_hypothesis_view(
    hypothesis: HypothesisRecord,
    target: HypothesisEvaluationTarget | None,
    candidate_by_target: dict[str, CandidateSet] | None,
    evaluation_by_target: dict[str, HypothesisEvaluationRevision] | None,
    evidence: EvidenceService | None,
    current_question: QuestionRevision | None,
    *,
    graph=None,
) -> ExplainHypothesisView:
    current_revision = next(
        item
        for item in hypothesis.revisions
        if item.hypothesis_revision_id == hypothesis.current_revision_id
    )
    target_current = bool(
        target is not None
        and graph is not None
        and target.target_id in graph.current_target_ids
        and target.hypothesis_revision_id == hypothesis.current_revision_id
        and current_question is not None
        and target.question_revision_id == current_question.question_revision_id
        and target.question_fingerprint == current_question.question_fingerprint
    )
    candidate = (
        candidate_by_target.get(target.target_id)
        if target is not None and candidate_by_target is not None
        else None
    )
    evaluation = (
        evaluation_by_target.get(target.target_id)
        if target is not None and evaluation_by_target is not None
        else None
    )
    evaluation_freshness = (
        evidence.evaluation_freshness(graph, evaluation)
        if evidence is not None and graph is not None and evaluation is not None
        else None
    )
    dispositions: tuple[Disposition, ...] = (
        "unresolved",
        "supported",
        "conditionally_supported",
        "weakened",
        "contradicted",
        "confounded",
        "unavailable",
        "not_identifiable",
    )
    evaluation_options = tuple(
        ExplainEvaluationOption(
            disposition=disposition,
            structural_blockers=blockers,
            eligible=not blockers,
        )
        for disposition in dispositions
        for blockers in (
            (
                evidence.evaluation_eligibility(
                    graph.investigation_id,
                    target.target_id,
                    disposition=disposition,
                    conditions=("analyst_condition",)
                    if disposition == "conditionally_supported"
                    else (),
                )
                if evidence is not None
                and graph is not None
                and target is not None
                and target_current
                else ("current_evaluation_target_required",)
            ),
        )
    )
    readiness = (
        evidence.readiness(graph, (target.target_id,))
        if evidence is not None and graph is not None and target is not None
        else "needs_review"
    )
    if target is not None and not target_current:
        readiness = "stale"
    return ExplainHypothesisView(
        hypothesis=hypothesis,
        current_revision=current_revision,
        target=target,
        target_current=target_current,
        candidate_set=candidate,
        evaluation=evaluation,
        evaluation_freshness=evaluation_freshness,
        evaluation_options=evaluation_options,
        readiness=readiness,
    )


def _explain_relationship_view(
    relationship: EvidenceRelationshipRevision,
    item: EvidenceItem,
    target: HypothesisEvaluationTarget,
    evidence: EvidenceService,
    graph,
) -> ExplainRelationshipView:
    return ExplainRelationshipView(
        relationship=relationship,
        evidence_item=item,
        target=target,
        hypothesis_id=target.hypothesis_id,
        current=relationship.relationship_revision_id
        in graph.current_relationship_revision_ids,
        freshness=evidence.relationship_freshness(graph, relationship),
    )


def workbench_permissions(mode: WorkbenchMode) -> tuple[WorkbenchActionPermission, ...]:
    return tuple(
        WorkbenchActionPermission(
            action=action,
            allowed=mode == "desktop_authoring" or action in _BOUNDED_REVIEW_ACTIONS,
            reason=(
                None
                if mode == "desktop_authoring" or action in _BOUNDED_REVIEW_ACTIONS
                else "Desktop action"
            ),
        )
        for action in _WORKBENCH_ACTIONS
    )


def bounded_review_allows(action: WorkbenchAction) -> bool:
    return action in _BOUNDED_REVIEW_ACTIONS


def workbench_mutation_action(method: str, path: str) -> WorkbenchAction | None:
    """Map current local API routes to their Workbench mutation boundary."""
    if method.upper() not in {"POST", "PUT", "PATCH", "DELETE"}:
        return None
    normalized = path.rstrip("/")
    if normalized == "/api/analysis/plans":
        return "create_plan"
    if normalized == "/api/analysis/investigation-results/cleanup":
        return "cleanup_results"
    prefix = "/api/analysis/investigations"
    if not normalized.startswith(prefix):
        return None
    suffix = normalized[len(prefix) :]
    if suffix == "":
        return "create_investigation"
    if suffix.endswith("/planning/preflight"):
        return "preflight_plan"
    if suffix.endswith("/currency"):
        return None
    if suffix.endswith("/cancel") and "/runs/" in suffix:
        return "cancel_run"
    if suffix.endswith("/review") and "/evidence/relationships/" in suffix:
        return "review_relationship"
    if suffix.startswith("/repairs"):
        return "repair_investigation"
    if suffix.endswith("/focus"):
        return "focus_investigation"
    if "/lifecycle/" in suffix:
        return "change_lifecycle"
    if suffix.endswith("/questions"):
        return "save_question_revision"
    if suffix.endswith("/questions/select-current"):
        return "select_question_revision"
    if "/hypotheses/" in suffix and suffix.rsplit("/", 1)[-1] in {
        "retire",
        "restore",
    }:
        return "change_hypothesis_lifecycle"
    if suffix.endswith("/hypotheses"):
        return "create_hypothesis"
    if "/hypotheses/" in suffix:
        return "revise_hypothesis"
    if "/annotations/" in suffix and suffix.rsplit("/", 1)[-1] in {
        "archive",
        "restore",
    }:
        return "change_annotation_lifecycle"
    if suffix.endswith("/annotations"):
        return "create_annotation"
    if "/annotations/" in suffix:
        return "revise_annotation"
    if suffix.endswith("/detach") and "/references/" in suffix:
        return "detach_authority"
    if suffix.endswith("/attach") and "/runs/" in suffix:
        return "attach_run"
    if suffix.endswith("/references") or (
        suffix.endswith("/attach") and "/plans/" in suffix
    ):
        return "attach_authority"
    if suffix.endswith("/runs") or suffix.endswith("/continue"):
        return "start_run"
    if suffix.endswith("/retry"):
        return "retry_run"
    if suffix.endswith("/recover"):
        return "recover_run"
    if (
        suffix.endswith("/evidence/refresh")
        or suffix.endswith("/evidence/graph")
        or suffix.endswith("/candidates/refresh")
    ):
        return "refresh_evidence"
    if suffix.endswith("/evidence/targets"):
        return "create_evaluation_target"
    if suffix.endswith("/evidence/relationships/manual"):
        return "create_relationship"
    if suffix.endswith("/evidence/evaluations"):
        return "record_evaluation"
    if suffix.endswith("/gap-proposals") and "/evidence/evaluations/" in suffix:
        return "generate_gap_proposals"
    if suffix.endswith("/evidence/scopes"):
        return "create_scope_revision"
    if suffix.endswith("/stages/scope/confirmation"):
        return "preview_scope"
    if suffix.endswith("/stop") and "/evidence/gaps/" in suffix:
        return "stop_gap"
    if suffix.endswith("/evidence/gaps"):
        return "create_gap"
    if suffix.endswith("/accept") and "/evidence/proposal-sets/" in suffix:
        return "use_gap_proposal"
    return "desktop_only_mutation"


__all__ = [
    "AnalystNotePanelView",
    "AnalystNoteTargetView",
    "AnalystNoteView",
    "ExplorePlanView",
    "ExplorePlanningDraftRequest",
    "ExploreRunProgress",
    "ExploreRunView",
    "ExploreStageView",
    "InvestigationWorkbenchService",
    "QuestionStageView",
    "WorkbenchAction",
    "WorkbenchActionPermission",
    "WorkbenchMode",
    "bounded_review_allows",
    "workbench_mutation_action",
    "workbench_permissions",
]
