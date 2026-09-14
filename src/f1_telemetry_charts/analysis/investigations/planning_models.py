"""Strict inert contracts for deterministic Investigation planning."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .serialization import semantic_fingerprint


CAPABILITY_SCHEMA_VERSION = 1
PLANNING_REQUEST_SCHEMA_VERSION = 1
FEASIBILITY_SCHEMA_VERSION = 1
TASK_SCHEMA_VERSION = 1
PLAN_SCHEMA_VERSION = 1
PLANNER_POLICY_ID = "investigation-planner"
PLANNER_POLICY_VERSION = 1
MAX_PLAN_NODES = 32
MAX_PLAN_DEPTH = 8
MAX_DIAGNOSTICS = 100
MAX_DETAIL_CHARS = 2_000

Fingerprint = str
JsonScalar = str | int | float | bool | None
CapabilitySource = Literal["built_in", "extension"]
DefaultClass = Literal["none", "safe_technical", "analytical_choice"]
GoalOrigin = Literal["analyst_selection", "catalogue_mapping"]
BindingOrigin = Literal[
    "analyst_selection",
    "confirmed_catalogue",
    "deterministic_derivation",
    "safe_technical_default",
]
FeasibilityState = Literal[
    "feasible", "degraded", "needs_input", "unavailable", "not_identifiable"
]
PlanOutcome = Literal[
    "ready", "degraded", "needs_input", "unavailable", "not_identifiable"
]


class PlanningModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ParameterContract(PlanningModel):
    name: str = Field(min_length=1, max_length=200)
    value_type: Literal["string", "integer", "number", "boolean", "string_list"]
    unit: str | None = Field(default=None, max_length=50)
    minimum: float | None = None
    maximum: float | None = None
    allowed_values: tuple[JsonScalar, ...] = ()
    canonicalization_id: str = Field(min_length=1, max_length=100)
    canonicalization_version: int = Field(ge=1)
    default_class: DefaultClass
    default_value: JsonScalar | tuple[str, ...] = None

    @model_validator(mode="after")
    def validate_default(self) -> "ParameterContract":
        if self.minimum is not None and self.maximum is not None and self.minimum > self.maximum:
            raise ValueError("parameter minimum exceeds maximum")
        if self.default_class == "none" and self.default_value is not None:
            raise ValueError("parameters without defaults cannot declare a default value")
        if self.default_class != "none" and self.default_value is None:
            raise ValueError("declared defaults require a value")
        return self


class CoveragePredicate(PlanningModel):
    field: str = Field(min_length=1, max_length=200)
    minimum: float = Field(ge=0)
    unit: str | None = Field(default=None, max_length=50)


class SnapshotRequirement(PlanningModel):
    dataset_fields: tuple[str, ...]
    metadata_fields: tuple[str, ...]
    coverage_predicates: tuple[CoveragePredicate, ...] = ()
    quality_preconditions: tuple[str, ...] = ()


class DependencyGoalContract(PlanningModel):
    result_type: str = Field(min_length=1, max_length=200)
    result_schema_version: int = Field(ge=1)
    optional: bool = False
    parameter_projection: tuple[tuple[str, str], ...] = ()


class DegradedMode(PlanningModel):
    reason_code: str = Field(pattern=r"^[a-z][a-z0-9_.-]{0,99}$")
    limitation: str = Field(min_length=1, max_length=MAX_DETAIL_CHARS)
    missing_fields: tuple[str, ...] = ()
    insufficient_coverage_fields: tuple[str, ...] = ()


class CapabilityDescriptor(PlanningModel):
    schema_version: Literal[1] = CAPABILITY_SCHEMA_VERSION
    capability_id: str = Field(pattern=r"^[a-z][a-z0-9_.-]{0,199}$")
    capability_version: int = Field(ge=1)
    source: CapabilitySource
    analysis_provider_id: str = Field(min_length=1, max_length=200)
    analysis_provider_version: int = Field(ge=1)
    method_id: str = Field(min_length=1, max_length=200)
    method_version: int = Field(ge=1)
    policy_id: str = Field(min_length=1, max_length=200)
    policy_version: int = Field(ge=1)
    result_type: str = Field(min_length=1, max_length=200)
    result_schema_version: int = Field(ge=1)
    measurement_category: Literal["measured", "derived", "descriptive"]
    supported_session_types: tuple[str, ...] = Field(min_length=1)
    subject_contract: tuple[str, ...]
    comparator_contract: tuple[str, ...]
    scope_contract: tuple[str, ...]
    parameters: tuple[ParameterContract, ...]
    snapshot_requirement: SnapshotRequirement
    dependencies: tuple[DependencyGoalContract, ...]
    output_contract: dict[str, JsonScalar | list[JsonScalar] | dict[str, JsonScalar]]
    degraded_modes: tuple[DegradedMode, ...]
    limitations: tuple[str, ...]
    non_identifiable_claim_classes: tuple[str, ...]
    resource_expectation: Literal["small", "medium", "large"]
    compatible_recipe_ids: tuple[str, ...] = ()
    built_in_default: bool = False
    display_name: str | None = Field(default=None, max_length=200)
    description: str | None = Field(default=None, max_length=MAX_DETAIL_CHARS)
    icon: str | None = Field(default=None, max_length=100)
    ui_order: int | None = None

    @model_validator(mode="after")
    def validate_contract(self) -> "CapabilityDescriptor":
        if self.source == "extension" and self.built_in_default:
            raise ValueError("extensions cannot be built-in defaults")
        _unique([item.name for item in self.parameters], "parameter names")
        _unique(self.supported_session_types, "session types")
        _unique(self.compatible_recipe_ids, "recipe IDs")
        _unique(
            [(item.result_type, item.result_schema_version) for item in self.dependencies],
            "dependency result contracts",
        )
        return self

    @property
    def semantic_fingerprint(self) -> Fingerprint:
        return semantic_fingerprint(capability_semantic_payload(self))


class PlanningGoal(PlanningModel):
    goal_id: str = Field(min_length=1, max_length=200)
    result_type: str = Field(min_length=1, max_length=200)
    result_schema_version: int = Field(ge=1)
    session_id: str = Field(min_length=1, max_length=200)
    origin: GoalOrigin
    claim_class: str | None = Field(default=None, max_length=200)
    catalogue_template_id: str | None = Field(default=None, max_length=200)
    catalogue_template_version: str | None = Field(default=None, min_length=1, max_length=100)
    catalogue_confirmed: bool = False
    catalogue_confirmation_id: str | None = Field(default=None, min_length=1, max_length=200)
    pinned_capability_id: str | None = Field(default=None, max_length=200)
    pinned_capability_version: int | None = Field(default=None, ge=1)

    @model_validator(mode="after")
    def validate_origin_and_pin(self) -> "PlanningGoal":
        if self.origin == "catalogue_mapping":
            if not (
                self.catalogue_template_id
                and self.catalogue_template_version
                and self.catalogue_confirmed
                and self.catalogue_confirmation_id
            ):
                raise ValueError(
                    "catalogue goals require a confirmed template ID, version, and confirmation record"
                )
        elif any(
            value is not None
            for value in (
                self.catalogue_template_id,
                self.catalogue_template_version,
                self.catalogue_confirmation_id,
            )
        ) or self.catalogue_confirmed:
            raise ValueError("analyst goals cannot claim catalogue provenance")
        if (self.pinned_capability_id is None) != (self.pinned_capability_version is None):
            raise ValueError("capability pins require both ID and version")
        return self


class ParameterInput(PlanningModel):
    goal_id: str = Field(min_length=1, max_length=200)
    name: str = Field(min_length=1, max_length=200)
    value: JsonScalar | tuple[str, ...]
    unit: str | None = Field(default=None, max_length=50)
    origin: Literal[
        "analyst_selection", "confirmed_catalogue", "deterministic_derivation"
    ]
    confirmed: bool = False
    confirmation_id: str | None = Field(default=None, max_length=200)
    derivation_rule_id: str | None = Field(default=None, max_length=200)
    derivation_rule_version: int | None = Field(default=None, ge=1)
    source_fingerprints: tuple[Fingerprint, ...] = ()

    @model_validator(mode="after")
    def validate_provenance(self) -> "ParameterInput":
        if self.origin in {"analyst_selection", "confirmed_catalogue"}:
            if not self.confirmed or not self.confirmation_id:
                raise ValueError("human-origin bindings require confirmation")
            if self.derivation_rule_id is not None or self.source_fingerprints:
                raise ValueError("human-origin bindings cannot claim derivation")
        elif not (
            self.derivation_rule_id
            and self.derivation_rule_version
            and self.source_fingerprints
        ):
            raise ValueError("derived bindings require rule version and source fingerprints")
        return self


class AnalyticalChoiceConfirmation(PlanningModel):
    goal_id: str = Field(min_length=1, max_length=200)
    parameter_name: str = Field(min_length=1, max_length=200)
    value_fingerprint: Fingerprint = Field(pattern=r"^[0-9a-f]{64}$")
    confirmation_id: str = Field(min_length=1, max_length=200)


class SnapshotMetadata(PlanningModel):
    session_id: str = Field(min_length=1, max_length=200)
    competitive_session_type: str = Field(min_length=1, max_length=100)
    snapshot_id: str | None = Field(default=None, max_length=200)
    dataset_hash: Fingerprint | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    dataset_fields: tuple[str, ...] = ()
    metadata: dict[str, JsonScalar] = Field(default_factory=dict)
    coverage: dict[str, float | int | bool] = Field(default_factory=dict)
    quality: dict[str, JsonScalar] = Field(default_factory=dict)


class PlanningRequest(PlanningModel):
    schema_version: Literal[1] = PLANNING_REQUEST_SCHEMA_VERSION
    analysis_id: str = Field(min_length=1, max_length=200)
    investigation_id: str = Field(pattern=r"^inv_[0-9a-f]{32}$")
    question_revision_id: str = Field(pattern=r"^qrev_[0-9a-f]{32}$")
    question_fingerprint: Fingerprint = Field(pattern=r"^[0-9a-f]{64}$")
    goals: tuple[PlanningGoal, ...] = ()
    parameter_inputs: tuple[ParameterInput, ...] = ()
    analytical_choice_confirmations: tuple[AnalyticalChoiceConfirmation, ...] = ()
    snapshots: tuple[SnapshotMetadata, ...] = ()
    enabled_extension_ids: tuple[str, ...] = ()

    @model_validator(mode="after")
    def validate_request(self) -> "PlanningRequest":
        _unique([item.goal_id for item in self.goals], "goal IDs")
        goal_ids = {item.goal_id for item in self.goals}
        if any(item.goal_id not in goal_ids for item in self.parameter_inputs):
            raise ValueError("parameter input references an unknown goal")
        if any(item.goal_id not in goal_ids for item in self.analytical_choice_confirmations):
            raise ValueError("confirmation references an unknown goal")
        _unique([item.session_id for item in self.snapshots], "snapshot session IDs")
        _unique(self.enabled_extension_ids, "enabled extension IDs")
        return self


class CanonicalParameterBinding(PlanningModel):
    name: str
    value: JsonScalar | tuple[str, ...]
    unit: str | None = None
    origin: BindingOrigin
    confirmation_id: str | None = None
    derivation_rule_id: str | None = None
    derivation_rule_version: int | None = None
    source_fingerprints: tuple[Fingerprint, ...] = ()
    canonicalization_id: str
    canonicalization_version: int = Field(ge=1)


class FeasibilityDiagnostic(PlanningModel):
    schema_version: Literal[1] = FEASIBILITY_SCHEMA_VERSION
    state: Literal["degraded", "needs_input", "unavailable", "not_identifiable"]
    reason_code: str = Field(pattern=r"^[a-z][a-z0-9_.-]{0,99}$")
    affected_path: str = Field(min_length=1, max_length=500)
    detail: str = Field(min_length=1, max_length=MAX_DETAIL_CHARS)
    limitation: str | None = Field(default=None, max_length=MAX_DETAIL_CHARS)
    recovery_input: str | None = Field(default=None, max_length=500)
    candidate_capabilities: tuple[str, ...] = ()
    candidate_total: int = Field(default=0, ge=0)
    candidates_truncated: bool = False

    @model_validator(mode="after")
    def validate_reason_state(self) -> "FeasibilityDiagnostic":
        if self.reason_code == "non_identifiable_claim" and self.state != "not_identifiable":
            raise ValueError("non-identifiable claims require the matching state")
        if self.reason_code == "unconfirmed_analytical_choice" and self.state != "needs_input":
            raise ValueError("unconfirmed choices require needs_input")
        if self.state == "degraded" and not self.limitation:
            raise ValueError("degraded diagnostics require a limitation")
        if len(self.candidate_capabilities) > MAX_DIAGNOSTICS:
            raise ValueError("diagnostic candidates exceed response bound")
        if self.candidate_total < len(self.candidate_capabilities):
            raise ValueError("candidate total is smaller than returned candidates")
        if self.candidates_truncated != (
            self.candidate_total > len(self.candidate_capabilities)
        ):
            raise ValueError("candidate truncation metadata is inconsistent")
        return self


class FeasibilityResult(PlanningModel):
    state: FeasibilityState
    diagnostics: tuple[FeasibilityDiagnostic, ...] = ()

    @model_validator(mode="after")
    def validate_diagnostics(self) -> "FeasibilityResult":
        if self.state != "feasible" and not self.diagnostics:
            raise ValueError("non-feasible states require diagnostics")
        if self.state == "feasible" and self.diagnostics:
            raise ValueError("feasible states cannot contain diagnostics")
        return self


class AnalysisTaskNode(PlanningModel):
    schema_version: Literal[1] = TASK_SCHEMA_VERSION
    task_id: str = Field(pattern=r"^task-[0-9a-f]{64}$")
    task_fingerprint: Fingerprint = Field(pattern=r"^[0-9a-f]{64}$")
    goal_ids: tuple[str, ...] = Field(min_length=1)
    capability_id: str
    capability_version: int = Field(ge=1)
    capability_fingerprint: Fingerprint
    analysis_provider_id: str
    analysis_provider_version: int = Field(ge=1)
    method_id: str
    method_version: int = Field(ge=1)
    policy_id: str
    policy_version: int = Field(ge=1)
    result_type: str
    result_schema_version: int = Field(ge=1)
    measurement_category: Literal["measured", "derived", "descriptive"]
    session_id: str
    snapshot_id: str
    dataset_hash: Fingerprint
    parameters: tuple[CanonicalParameterBinding, ...]
    dependency_task_ids: tuple[str, ...]
    feasibility: FeasibilityResult
    limitations: tuple[str, ...]
    resource_expectation: Literal["small", "medium", "large"]

    @model_validator(mode="after")
    def validate_identity(self) -> "AnalysisTaskNode":
        calculated = semantic_fingerprint(task_semantic_payload(self))
        if calculated != self.task_fingerprint or self.task_id != f"task-{calculated}":
            raise ValueError("task identity does not match semantic content")
        return self


class AnalysisPlan(PlanningModel):
    schema_version: Literal[1] = PLAN_SCHEMA_VERSION
    plan_id: str = Field(pattern=r"^plan-[0-9a-f]{64}$")
    plan_fingerprint: Fingerprint = Field(pattern=r"^[0-9a-f]{64}$")
    analysis_id: str
    investigation_id: str = Field(pattern=r"^inv_[0-9a-f]{32}$")
    question_revision_id: str = Field(pattern=r"^qrev_[0-9a-f]{32}$")
    question_fingerprint: Fingerprint
    planning_request: PlanningRequest
    registry_fingerprint: Fingerprint
    planner_policy_id: str
    planner_policy_version: int = Field(ge=1)
    planner_limits: dict[str, int]
    outcome: PlanOutcome
    executable: bool
    nodes: tuple[AnalysisTaskNode, ...]
    edges: tuple[tuple[str, str], ...]
    diagnostics: tuple[FeasibilityDiagnostic, ...]
    diagnostic_total: int = Field(ge=0)
    diagnostics_truncated: bool = False

    @model_validator(mode="after")
    def validate_plan(self) -> "AnalysisPlan":
        if self.executable != (self.outcome in {"ready", "degraded"}):
            raise ValueError("plan executable state does not match outcome")
        if len(self.diagnostics) > MAX_DIAGNOSTICS:
            raise ValueError("plan diagnostics exceed response bound")
        if self.diagnostic_total < len(self.diagnostics):
            raise ValueError("diagnostic total is smaller than returned diagnostics")
        if self.diagnostics_truncated != (self.diagnostic_total > len(self.diagnostics)):
            raise ValueError("diagnostic truncation metadata is inconsistent")
        if (
            self.analysis_id != self.planning_request.analysis_id
            or self.investigation_id != self.planning_request.investigation_id
            or self.question_revision_id != self.planning_request.question_revision_id
            or self.question_fingerprint != self.planning_request.question_fingerprint
        ):
            raise ValueError("plan authorities do not match the planning request")
        ids = [node.task_id for node in self.nodes]
        _unique(ids, "task IDs")
        known = set(ids)
        positions = {task_id: index for index, task_id in enumerate(ids)}
        for source, target in self.edges:
            if source not in known or target not in known or positions[source] >= positions[target]:
                raise ValueError("plan edges must reference earlier dependency nodes")
        for node in self.nodes:
            if any(item not in known for item in node.dependency_task_ids):
                raise ValueError("task dependency is missing")
            expected_edges = {(item, node.task_id) for item in node.dependency_task_ids}
            if expected_edges != {edge for edge in self.edges if edge[1] == node.task_id}:
                raise ValueError("plan edges do not match task dependencies")
        calculated = semantic_fingerprint(plan_semantic_payload(self))
        if calculated != self.plan_fingerprint or self.plan_id != f"plan-{calculated}":
            raise ValueError("plan identity does not match semantic content")
        return self


class PlanCurrency(PlanningModel):
    status: Literal["current", "outdated"]
    mismatch_reasons: tuple[str, ...] = ()
    current_plan_id: str | None = None


class CapabilityPage(PlanningModel):
    items: tuple[CapabilityDescriptor, ...]
    next_cursor: str | None = None
    registry_fingerprint: Fingerprint


def capability_semantic_payload(descriptor: CapabilityDescriptor) -> dict[str, Any]:
    payload = descriptor.model_dump(mode="json")
    for field in ("display_name", "description", "icon", "ui_order"):
        payload.pop(field, None)
    return payload


def task_semantic_payload(node: AnalysisTaskNode | dict[str, Any]) -> dict[str, Any]:
    payload = node.model_dump(mode="json") if isinstance(node, BaseModel) else _jsonify(node)
    payload.pop("task_id", None)
    payload.pop("task_fingerprint", None)
    # Goal ownership belongs to the plan request; one computation shared by
    # multiple goals must retain one task identity.
    payload.pop("goal_ids", None)
    payload["parameters"] = sorted(payload.get("parameters", []), key=lambda item: item["name"])
    payload["dependency_task_ids"] = sorted(payload.get("dependency_task_ids", []))
    return payload


def plan_semantic_payload(plan: AnalysisPlan | dict[str, Any]) -> dict[str, Any]:
    payload = plan.model_dump(mode="json") if isinstance(plan, BaseModel) else _jsonify(plan)
    payload.pop("plan_id", None)
    payload.pop("plan_fingerprint", None)
    diagnostics = []
    for item in payload.get("diagnostics", []):
        semantic = dict(item)
        semantic.pop("detail", None)
        diagnostics.append(semantic)
    payload["diagnostics"] = diagnostics
    return payload


def _unique(values, label: str) -> None:
    values = list(values)
    if len(values) != len(set(values)):
        raise ValueError(f"{label} must be unique")


def _jsonify(value: Any) -> Any:
    if isinstance(value, BaseModel):
        return value.model_dump(mode="json")
    if isinstance(value, dict):
        return {key: _jsonify(child) for key, child in value.items()}
    if isinstance(value, (tuple, list)):
        return [_jsonify(child) for child in value]
    return value
