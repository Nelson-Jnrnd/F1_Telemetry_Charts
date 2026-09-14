"""Strict records for durable question-led investigations."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator


INDEX_SCHEMA_VERSION = 1
RECORD_SCHEMA_VERSION = 1
QUESTION_SCHEMA_VERSION = 1
AUTHORITY_REFERENCE_SCHEMA_VERSION = 1
AUDIT_SCHEMA_VERSION = 1

MAX_TITLE_CHARS = 200
MAX_TEXT_CHARS = 10_000
MAX_REASON_CHARS = 2_000
MAX_RECORD_BYTES = 32 * 1024 * 1024
DEFAULT_PAGE_SIZE = 50
MAX_PAGE_SIZE = 200

OpaqueId = str
Fingerprint = str
InvestigationLifecycle = Literal["draft", "active", "completed", "archived"]
HypothesisLifecycle = Literal["active", "retired"]
AnnotationLifecycle = Literal["active", "archived"]
RequestedAnswerMode = Literal["factual", "descriptive", "evaluative"]
SelectionOrigin = Literal["analyst", "catalogue_default", "deterministic_derivation"]
AuthorityKind = Literal["plan", "run", "evidence", "promotion"]
AttachmentState = Literal["active", "detached"]
IntegrityStatus = Literal[
    "valid",
    "missing",
    "fingerprint_mismatch",
    "unsupported_version",
    "ownership_mismatch",
]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Actor(StrictModel):
    kind: Literal["human", "service"]
    actor_id: str = Field(min_length=1, max_length=200)


class SelectionProvenance(StrictModel):
    origin: SelectionOrigin
    confirmed_by: str | None = Field(default=None, min_length=1, max_length=200)
    confirmed_at: AwareDatetime | None = None
    rule_id: str | None = Field(default=None, min_length=1, max_length=200)
    rule_version: str | None = Field(default=None, min_length=1, max_length=100)
    source_fingerprints: tuple[Fingerprint, ...] = ()

    @model_validator(mode="after")
    def validate_origin_contract(self) -> "SelectionProvenance":
        if self.origin in {"analyst", "catalogue_default"}:
            if self.confirmed_by is None or self.confirmed_at is None:
                raise ValueError(f"{self.origin} selections require human confirmation")
            if self.rule_id is not None or self.rule_version is not None:
                raise ValueError(f"{self.origin} selections cannot claim derivation rules")
        else:
            if not self.rule_id or not self.rule_version or not self.source_fingerprints:
                raise ValueError(
                    "deterministic_derivation requires rule_id, rule_version, and sources"
                )
        return self


class SessionSelection(StrictModel):
    session_id: str = Field(min_length=1, max_length=200)
    event_year: int = Field(ge=1950, le=2100)
    event_name: str = Field(min_length=1, max_length=300)
    session_name: str = Field(min_length=1, max_length=100)
    competitive_session_type: str = Field(min_length=1, max_length=100)
    provenance: SelectionProvenance


class SubjectSelection(StrictModel):
    subject_id: str = Field(min_length=1, max_length=200)
    subject_kind: Literal["driver", "team", "compound", "session", "other"]
    provenance: SelectionProvenance


class IntervalSelection(StrictModel):
    interval_id: OpaqueId = Field(pattern=r"^int_[0-9a-f]{32}$")
    kind: Literal[
        "lap_range",
        "distance_range",
        "time_range",
        "stint",
        "session_phase",
        "custom",
    ]
    start: int | float | str | None = None
    end: int | float | str | None = None
    unit: str | None = Field(default=None, max_length=50)
    label: str | None = Field(default=None, max_length=MAX_TITLE_CHARS)
    provenance: SelectionProvenance

    @model_validator(mode="after")
    def require_interval_value(self) -> "IntervalSelection":
        if self.start is None and self.end is None and self.label is None:
            raise ValueError("an interval requires a start, end, or label")
        for value in (self.start, self.end):
            if isinstance(value, float) and not (-float("inf") < value < float("inf")):
                raise ValueError("non-finite interval values are not supported")
        return self


class ProvenancedStatement(StrictModel):
    statement_id: OpaqueId = Field(pattern=r"^stmt_[0-9a-f]{32}$")
    text: str = Field(min_length=1, max_length=MAX_TEXT_CHARS)
    provenance: SelectionProvenance


class QuestionContent(StrictModel):
    schema_version: Literal[1] = QUESTION_SCHEMA_VERSION
    question_text: str = Field(min_length=1, max_length=MAX_TEXT_CHARS)
    requested_answer_mode: RequestedAnswerMode
    sessions: tuple[SessionSelection, ...] = Field(min_length=1)
    focal_subjects: tuple[SubjectSelection, ...] = Field(min_length=1)
    comparison_subjects: tuple[SubjectSelection, ...] = ()
    intervals: tuple[IntervalSelection, ...] = ()
    intended_use: str = Field(min_length=1, max_length=MAX_TEXT_CHARS)
    assumptions: tuple[ProvenancedStatement, ...] = ()
    known_unknowns: tuple[ProvenancedStatement, ...] = ()
    exclusions: tuple[ProvenancedStatement, ...] = ()
    constraints: tuple[ProvenancedStatement, ...] = ()
    catalogue_template_id: str | None = Field(default=None, min_length=1, max_length=200)
    catalogue_template_version: str | None = Field(
        default=None, min_length=1, max_length=100
    )

    @model_validator(mode="after")
    def validate_catalogue_pair_and_unique_ids(self) -> "QuestionContent":
        if (self.catalogue_template_id is None) != (
            self.catalogue_template_version is None
        ):
            raise ValueError("catalogue template ID and version must be provided together")
        ids = [item.interval_id for item in self.intervals]
        ids.extend(
            item.statement_id
            for group in (
                self.assumptions,
                self.known_unknowns,
                self.exclusions,
                self.constraints,
            )
            for item in group
        )
        if len(ids) != len(set(ids)):
            raise ValueError("question-owned interval and statement IDs must be unique")
        _require_unique(
            [item.session_id for item in self.sessions],
            "Question session IDs",
        )
        subject_keys = [
            (item.subject_kind, item.subject_id)
            for item in (*self.focal_subjects, *self.comparison_subjects)
        ]
        _require_unique(subject_keys, "Question subject selections")
        return self


class QuestionRevision(StrictModel):
    schema_version: Literal[1] = QUESTION_SCHEMA_VERSION
    question_revision_id: OpaqueId = Field(pattern=r"^qrev_[0-9a-f]{32}$")
    revision_number: int = Field(ge=1)
    parent_question_revision_id: OpaqueId | None = Field(
        default=None, pattern=r"^qrev_[0-9a-f]{32}$"
    )
    author: Actor
    created_at: AwareDatetime
    revision_reason: str = Field(min_length=1, max_length=MAX_REASON_CHARS)
    content: QuestionContent
    question_fingerprint: Fingerprint = Field(pattern=r"^[0-9a-f]{64}$")


class HypothesisRevision(StrictModel):
    hypothesis_revision_id: OpaqueId = Field(pattern=r"^hrev_[0-9a-f]{32}$")
    revision_number: int = Field(ge=1)
    parent_hypothesis_revision_id: OpaqueId | None = Field(
        default=None, pattern=r"^hrev_[0-9a-f]{32}$"
    )
    author: Actor
    created_at: AwareDatetime
    revision_reason: str = Field(min_length=1, max_length=MAX_REASON_CHARS)
    text: str = Field(min_length=1, max_length=MAX_TEXT_CHARS)
    linked_question_revision_ids: tuple[OpaqueId, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def require_human_author(self) -> "HypothesisRevision":
        if self.author.kind != "human":
            raise ValueError("Hypotheses may only be authored by a human")
        return self


class HypothesisRecord(StrictModel):
    hypothesis_id: OpaqueId = Field(pattern=r"^hyp_[0-9a-f]{32}$")
    lifecycle: HypothesisLifecycle = "active"
    current_revision_id: OpaqueId = Field(pattern=r"^hrev_[0-9a-f]{32}$")
    revisions: tuple[HypothesisRevision, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_revisions(self) -> "HypothesisRecord":
        _validate_revision_graph(
            self.revisions,
            id_name="hypothesis_revision_id",
            number_name="revision_number",
            parent_name="parent_hypothesis_revision_id",
            current_id=self.current_revision_id,
        )
        return self


class AnnotationRevision(StrictModel):
    annotation_revision_id: OpaqueId = Field(pattern=r"^arev_[0-9a-f]{32}$")
    revision_number: int = Field(ge=1)
    parent_annotation_revision_id: OpaqueId | None = Field(
        default=None, pattern=r"^arev_[0-9a-f]{32}$"
    )
    author: Actor
    created_at: AwareDatetime
    revision_reason: str = Field(min_length=1, max_length=MAX_REASON_CHARS)
    text: str = Field(min_length=1, max_length=MAX_TEXT_CHARS)

    @model_validator(mode="after")
    def require_human_author(self) -> "AnnotationRevision":
        if self.author.kind != "human":
            raise ValueError("Annotations may only be authored by a human")
        return self


class AnnotationRecord(StrictModel):
    annotation_id: OpaqueId = Field(pattern=r"^ann_[0-9a-f]{32}$")
    lifecycle: AnnotationLifecycle = "active"
    target_kind: Literal[
        "investigation",
        "question_revision",
        "hypothesis",
        "scope_selection",
        "authority_reference",
    ]
    target_id: str = Field(min_length=1, max_length=200)
    current_revision_id: OpaqueId = Field(pattern=r"^arev_[0-9a-f]{32}$")
    revisions: tuple[AnnotationRevision, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_revisions(self) -> "AnnotationRecord":
        _validate_revision_graph(
            self.revisions,
            id_name="annotation_revision_id",
            number_name="revision_number",
            parent_name="parent_annotation_revision_id",
            current_id=self.current_revision_id,
        )
        return self


class AuthorityReference(StrictModel):
    schema_version: Literal[1] = AUTHORITY_REFERENCE_SCHEMA_VERSION
    authority_reference_id: OpaqueId = Field(pattern=r"^aref_[0-9a-f]{32}$")
    authority_kind: AuthorityKind
    record_id: str = Field(min_length=1, max_length=200)
    governing_version: str = Field(min_length=1, max_length=100)
    semantic_fingerprint: Fingerprint = Field(pattern=r"^[0-9a-f]{64}$")
    question_revision_id: OpaqueId = Field(pattern=r"^qrev_[0-9a-f]{32}$")
    relative_path: str | None = Field(default=None, min_length=1, max_length=500)
    attachment_state: AttachmentState = "active"
    integrity_status: IntegrityStatus = "valid"
    attached_at: AwareDatetime
    attached_by: Actor
    detached_at: AwareDatetime | None = None
    detached_by: Actor | None = None

    @model_validator(mode="after")
    def validate_attachment_state(self) -> "AuthorityReference":
        if self.attachment_state == "active":
            if self.detached_at is not None or self.detached_by is not None:
                raise ValueError("active references cannot contain detachment metadata")
        elif self.detached_at is None or self.detached_by is None:
            raise ValueError("detached references require detachment metadata")
        return self


class InvestigationAuditEntry(StrictModel):
    schema_version: Literal[1] = AUDIT_SCHEMA_VERSION
    audit_event_id: OpaqueId = Field(pattern=r"^audit_[0-9a-f]{32}$")
    record_revision: int = Field(ge=1)
    event_kind: str = Field(min_length=1, max_length=100)
    actor: Actor
    timestamp: AwareDatetime
    target_kind: str = Field(min_length=1, max_length=100)
    target_id: str = Field(min_length=1, max_length=200)
    before_record_fingerprint: Fingerprint | None = Field(
        default=None, pattern=r"^[0-9a-f]{64}$"
    )
    after_record_fingerprint: Fingerprint = Field(pattern=r"^[0-9a-f]{64}$")
    reason_code: str | None = Field(default=None, min_length=1, max_length=100)
    reason: str | None = Field(default=None, min_length=1, max_length=MAX_REASON_CHARS)


class InvestigationRecord(StrictModel):
    schema_version: Literal[1] = RECORD_SCHEMA_VERSION
    investigation_id: OpaqueId = Field(pattern=r"^inv_[0-9a-f]{32}$")
    analysis_id: str = Field(min_length=1, max_length=200)
    title: str = Field(min_length=1, max_length=MAX_TITLE_CHARS)
    lifecycle: InvestigationLifecycle = "draft"
    archived_from_lifecycle: Literal["draft", "active", "completed"] | None = None
    created_at: AwareDatetime
    created_by: Actor
    updated_at: AwareDatetime
    updated_by: Actor
    current_question_revision_id: OpaqueId | None = Field(
        default=None, pattern=r"^qrev_[0-9a-f]{32}$"
    )
    question_revisions: tuple[QuestionRevision, ...] = ()
    hypotheses: tuple[HypothesisRecord, ...] = ()
    annotations: tuple[AnnotationRecord, ...] = ()
    authority_references: tuple[AuthorityReference, ...] = ()
    audit_entries: tuple[InvestigationAuditEntry, ...] = Field(min_length=1)
    record_revision: int = Field(ge=1)
    record_fingerprint: Fingerprint = Field(pattern=r"^[0-9a-f]{64}$")

    @model_validator(mode="after")
    def validate_record_integrity(self) -> "InvestigationRecord":
        _validate_revision_graph(
            self.question_revisions,
            id_name="question_revision_id",
            number_name="revision_number",
            parent_name="parent_question_revision_id",
            current_id=self.current_question_revision_id,
            allow_empty=True,
        )
        question_ids = {item.question_revision_id for item in self.question_revisions}
        hypothesis_ids = [item.hypothesis_id for item in self.hypotheses]
        annotation_ids = [item.annotation_id for item in self.annotations]
        reference_ids = [item.authority_reference_id for item in self.authority_references]
        _require_unique(hypothesis_ids, "Hypothesis IDs")
        _require_unique(annotation_ids, "Annotation IDs")
        _require_unique(reference_ids, "Authority reference IDs")
        for hypothesis in self.hypotheses:
            for revision in hypothesis.revisions:
                if not set(revision.linked_question_revision_ids).issubset(question_ids):
                    raise ValueError("Hypothesis references an unknown Question revision")
        valid_targets = {
            "investigation": {self.investigation_id},
            "question_revision": question_ids,
            "hypothesis": set(hypothesis_ids),
            "authority_reference": set(reference_ids),
            "scope_selection": _scope_ids(self.question_revisions),
        }
        for annotation in self.annotations:
            if annotation.target_id not in valid_targets[annotation.target_kind]:
                raise ValueError("Annotation references an unknown target")
        active_reference_keys: set[tuple[str, str, str]] = set()
        for reference in self.authority_references:
            if reference.question_revision_id not in question_ids:
                raise ValueError("Authority reference has no owning Question revision")
            key = (
                reference.authority_kind,
                reference.record_id,
                reference.question_revision_id,
            )
            if reference.attachment_state == "active" and key in active_reference_keys:
                raise ValueError("Duplicate active Authority reference")
            if reference.attachment_state == "active":
                active_reference_keys.add(key)
        _validate_audit_structure(self.audit_entries, self.record_revision)
        if self.lifecycle == "active" and self.current_question_revision_id is None:
            raise ValueError("active Investigations require a current Question revision")
        if (self.lifecycle == "archived") != (self.archived_from_lifecycle is not None):
            raise ValueError("archived_from_lifecycle is present exactly while archived")
        return self


class InvestigationIndexEntry(StrictModel):
    investigation_id: OpaqueId = Field(pattern=r"^inv_[0-9a-f]{32}$")
    record_path: str = Field(min_length=1, max_length=500)
    record_schema_version: Literal[1] = RECORD_SCHEMA_VERSION
    record_revision: int = Field(ge=1)
    record_fingerprint: Fingerprint = Field(pattern=r"^[0-9a-f]{64}$")


class InvestigationIndex(StrictModel):
    schema_version: Literal[1] = INDEX_SCHEMA_VERSION
    analysis_id: str = Field(min_length=1, max_length=200)
    index_revision: int = Field(ge=0)
    index_fingerprint: Fingerprint = Field(pattern=r"^[0-9a-f]{64}$")
    focused_investigation_id: OpaqueId | None = Field(
        default=None, pattern=r"^inv_[0-9a-f]{32}$"
    )
    entries: tuple[InvestigationIndexEntry, ...] = ()

    @model_validator(mode="after")
    def validate_index(self) -> "InvestigationIndex":
        ids = [entry.investigation_id for entry in self.entries]
        paths = [entry.record_path for entry in self.entries]
        _require_unique(ids, "Investigation index IDs")
        _require_unique(paths, "Investigation index paths")
        if self.focused_investigation_id is not None and self.focused_investigation_id not in ids:
            raise ValueError("focused Investigation is not present in the index")
        if self.index_revision == 0 and self.entries:
            raise ValueError("virtual index revision zero cannot contain entries")
        return self


class IntegrityIssue(StrictModel):
    code: Literal[
        "orphan_record",
        "missing_record",
        "record_revision_mismatch",
        "record_fingerprint_mismatch",
        "record_path_mismatch",
        "ownership_mismatch",
        "unsupported_version",
        "broken_reference",
    ]
    investigation_id: str | None = None
    relative_path: str | None = None
    detail: str = Field(min_length=1, max_length=MAX_REASON_CHARS)


class IntegrityReport(StrictModel):
    status: Literal["valid", "conflict", "unsupported"]
    index_revision: int
    index_fingerprint: Fingerprint
    issues: tuple[IntegrityIssue, ...] = ()


class InvestigationSummary(StrictModel):
    investigation_id: OpaqueId
    title: str
    lifecycle: InvestigationLifecycle
    current_question_revision_id: OpaqueId | None
    current_question_text: str | None
    updated_at: AwareDatetime
    record_revision: int
    record_fingerprint: Fingerprint
    integrity_status: Literal["valid", "conflict", "unsupported"]
    hypothesis_count: int = Field(ge=0)
    annotation_count: int = Field(ge=0)
    active_authority_reference_count: int = Field(ge=0)


class InvestigationPage(StrictModel):
    items: tuple[InvestigationSummary, ...]
    next_cursor: str | None = None
    focused_investigation_id: OpaqueId | None = None
    index_revision: int
    index_fingerprint: Fingerprint


class InvestigationCollectionPage(StrictModel):
    items: tuple[dict[str, Any], ...]
    next_cursor: str | None = None
    record_revision: int
    record_fingerprint: Fingerprint


class MutationToken(StrictModel):
    expected_record_revision: int = Field(ge=1)
    expected_record_fingerprint: Fingerprint = Field(pattern=r"^[0-9a-f]{64}$")
    expected_index_revision: int = Field(ge=0)
    expected_index_fingerprint: Fingerprint = Field(pattern=r"^[0-9a-f]{64}$")


class MutationResult(StrictModel):
    investigation_id: OpaqueId
    record_revision: int
    record_fingerprint: Fingerprint
    index_revision: int
    index_fingerprint: Fingerprint
    next_safe_action: Literal["inspect", "refresh", "restore", "review_integrity"]


class RepairPreview(StrictModel):
    repair_id: OpaqueId = Field(pattern=r"^repair_[0-9a-f]{32}$")
    action: Literal["adopt_orphan", "refresh_index_entry", "remove_missing_entry"]
    investigation_id: OpaqueId
    relative_path: str
    expected_index_revision: int
    expected_index_fingerprint: Fingerprint
    candidate_record_revision: int | None = None
    candidate_record_fingerprint: Fingerprint | None = None
    preview_fingerprint: Fingerprint = Field(pattern=r"^[0-9a-f]{64}$")


def _validate_revision_graph(
    revisions: tuple[Any, ...],
    *,
    id_name: str,
    number_name: str,
    parent_name: str,
    current_id: str | None,
    allow_empty: bool = False,
) -> None:
    if not revisions:
        if allow_empty and current_id is None:
            return
        raise ValueError("revision history cannot be empty")
    ids = [getattr(item, id_name) for item in revisions]
    numbers = [getattr(item, number_name) for item in revisions]
    _require_unique(ids, "revision IDs")
    _require_unique(numbers, "revision numbers")
    if current_id not in ids:
        raise ValueError("current revision does not exist")
    by_id = {getattr(item, id_name): item for item in revisions}
    for item in revisions:
        parent_id = getattr(item, parent_name)
        if parent_id is not None and parent_id not in by_id:
            raise ValueError("revision parent does not exist")
        seen = {getattr(item, id_name)}
        cursor = parent_id
        while cursor is not None:
            if cursor in seen:
                raise ValueError("revision graph contains a cycle")
            seen.add(cursor)
            cursor = getattr(by_id[cursor], parent_name)


def _require_unique(values: list[Any], label: str) -> None:
    if len(values) != len(set(values)):
        raise ValueError(f"{label} must be unique")


def _scope_ids(revisions: tuple[QuestionRevision, ...]) -> set[str]:
    values: set[str] = set()
    for revision in revisions:
        values.update(item.interval_id for item in revision.content.intervals)
        for group in (
            revision.content.assumptions,
            revision.content.known_unknowns,
            revision.content.exclusions,
            revision.content.constraints,
        ):
            values.update(item.statement_id for item in group)
    return values


def _validate_audit_structure(
    entries: tuple[InvestigationAuditEntry, ...], record_revision: int
) -> None:
    if len(entries) != record_revision:
        raise ValueError("one audit entry is required for each record revision")
    ordered = sorted(entries, key=lambda item: (item.record_revision, item.audit_event_id))
    if list(entries) != ordered:
        raise ValueError("audit entries are not in deterministic revision order")
    expected_revisions = list(range(1, record_revision + 1))
    if [item.record_revision for item in entries] != expected_revisions:
        raise ValueError("audit record revisions must be contiguous")
    for index, entry in enumerate(entries):
        if index == 0:
            if entry.before_record_fingerprint is not None:
                raise ValueError("creation audit must have no before fingerprint")
        elif entry.before_record_fingerprint != entries[index - 1].after_record_fingerprint:
            raise ValueError("audit fingerprint chain is broken")
