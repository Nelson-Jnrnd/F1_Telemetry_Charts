"""Versioned, inert F1 question catalogue defined by SPEC-019."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .capabilities import AnalyticalCapabilityRegistry, built_in_capability_registry
from .serialization import semantic_fingerprint


CATALOGUE_ID = "f1-question-catalogue"
CATALOGUE_VERSION = 1
CATALOGUE_SCHEMA_VERSION = 1
TEMPLATE_SCHEMA_VERSION = 1
RELATIONSHIP_RULE_SCHEMA_VERSION = 1
ACCEPTANCE_MANIFEST_SCHEMA_VERSION = 1
MAX_CATALOGUE_ITEMS = 6
MAX_RULE_ITEMS = 7
MAX_TEXT_CHARS = 2_000

CatalogueState = Literal["compatible", "unsupported"]
ProposalState = Literal["ready", "needs_input", "unavailable", "not_identifiable"]
ClaimKind = Literal[
    "factual", "descriptive", "comparative", "causal", "intent", "counterfactual", "prediction"
]
ParameterOrigin = Literal["analyst_selection", "catalogue_default", "deterministic_derivation"]
DefaultClass = Literal["none", "analytical_choice"]


class CatalogueModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class CatalogueGoalMapping(CatalogueModel):
    result_type: str = Field(pattern=r"^[a-z][a-z0-9_]{0,199}$")
    result_schema_version: int = Field(default=1, ge=1)
    optional: bool = False
    condition: str | None = Field(default=None, max_length=MAX_TEXT_CHARS)

    @model_validator(mode="after")
    def require_optional_condition(self) -> "CatalogueGoalMapping":
        if self.optional != (self.condition is not None):
            raise ValueError("only optional catalogue goals declare a condition")
        return self


class CatalogueParameterDescriptor(CatalogueModel):
    name: str = Field(pattern=r"^[a-z][a-z0-9_]{0,99}$")
    value_type: Literal["string", "integer", "string_list"]
    origin: ParameterOrigin
    default_class: DefaultClass = "none"
    default_value: str | int | tuple[str, ...] | None = None
    confirmation_required: bool = True
    derivation_rule_id: str | None = Field(default=None, max_length=200)
    derivation_rule_version: int | None = Field(default=None, ge=1)
    minimum: int | None = None
    maximum: int | None = None
    label: str = Field(min_length=1, max_length=200)

    @model_validator(mode="after")
    def validate_proposal(self) -> "CatalogueParameterDescriptor":
        if self.minimum is not None and self.maximum is not None and self.minimum > self.maximum:
            raise ValueError("parameter minimum exceeds maximum")
        if self.origin == "deterministic_derivation":
            if not self.derivation_rule_id or not self.derivation_rule_version or self.confirmation_required:
                raise ValueError("derived parameters require a versioned rule and no confirmation")
        elif self.derivation_rule_id is not None or self.derivation_rule_version is not None:
            raise ValueError("human parameters cannot claim a derivation rule")
        if self.default_class == "analytical_choice":
            if self.default_value is None or not self.confirmation_required:
                raise ValueError("analytical defaults require a value and confirmation")
        elif self.default_value is not None:
            raise ValueError("parameters without defaults cannot declare a value")
        return self


class EvaluationTargetShape(CatalogueModel):
    allowed_claim_kinds: tuple[ClaimKind, ...] = Field(min_length=1)
    answer_fields: tuple[str, ...] = Field(min_length=1)
    measurement_categories: tuple[Literal["measured", "derived", "descriptive"], ...] = Field(
        min_length=1
    )
    sign_convention: str | None = Field(default=None, max_length=MAX_TEXT_CHARS)
    unit_conventions: tuple[str, ...] = ()


class QuestionTemplateDescriptor(CatalogueModel):
    schema_version: Literal[1] = TEMPLATE_SCHEMA_VERSION
    template_id: str = Field(pattern=r"^f1\.(race|qualifying|practice)\.[a-z0-9-]+$")
    template_version: int = Field(ge=1)
    order: int = Field(ge=1, le=MAX_CATALOGUE_ITEMS)
    enabled: bool = True
    display_name: str = Field(min_length=1, max_length=200)
    question_text: str = Field(min_length=1, max_length=500)
    supported_session_types: tuple[str, ...] = Field(min_length=1)
    one_session_only: Literal[True] = True
    required_goals: tuple[CatalogueGoalMapping, ...] = Field(min_length=1)
    optional_goals: tuple[CatalogueGoalMapping, ...] = ()
    parameters: tuple[CatalogueParameterDescriptor, ...]
    target_shape: EvaluationTargetShape
    relationship_rule_ids: tuple[str, ...] = Field(min_length=1)
    limitations: tuple[str, ...] = Field(min_length=1)
    non_identifiable_claim_classes: tuple[str, ...] = Field(min_length=1)
    safe_answer_boundary: str = Field(min_length=1, max_length=MAX_TEXT_CHARS)
    acceptance_fixture_ids: tuple[str, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_descriptor(self) -> "QuestionTemplateDescriptor":
        _unique([goal.result_type for goal in (*self.required_goals, *self.optional_goals)], "goals")
        if any(not goal.optional for goal in self.optional_goals):
            raise ValueError("optional goal mappings must be marked optional")
        if any(goal.optional for goal in self.required_goals):
            raise ValueError("required goal mappings cannot be optional")
        _unique([item.name for item in self.parameters], "parameters")
        _unique(self.relationship_rule_ids, "relationship rules")
        return self

    @property
    def semantic_fingerprint(self) -> str:
        payload = self.model_dump(mode="json", exclude={"display_name", "question_text", "order"})
        return semantic_fingerprint(payload)


class RelationshipRuleDescriptor(CatalogueModel):
    schema_version: Literal[1] = RELATIONSHIP_RULE_SCHEMA_VERSION
    rule_id: str = Field(pattern=r"^f1\.[a-z][a-z0-9-]+$")
    rule_version: int = Field(ge=1)
    eligible_template_ids: tuple[str, ...] = Field(min_length=1)
    eligible_result_types: tuple[str, ...] = ()
    eligible_claim_kinds: tuple[ClaimKind, ...] = Field(min_length=1)
    permitted_roles: tuple[
        Literal["supports", "challenges", "contradicts", "contextualizes", "confounds", "insufficient"],
        ...,
    ] = Field(min_length=1)
    precedence: int = Field(ge=1)
    requires_expected_observation: bool = False
    rationale_template: str = Field(min_length=1, max_length=MAX_TEXT_CHARS)

    @property
    def semantic_fingerprint(self) -> str:
        return semantic_fingerprint(self.model_dump(mode="json", exclude={"rationale_template"}))


class CatalogueInspection(CatalogueModel):
    catalogue_id: Literal["f1-question-catalogue"] = CATALOGUE_ID
    catalogue_version: Literal[1] = CATALOGUE_VERSION
    schema_version: Literal[1] = CATALOGUE_SCHEMA_VERSION
    compatibility: CatalogueState = "compatible"
    items: tuple[QuestionTemplateDescriptor, ...]
    relationship_rules: tuple[RelationshipRuleDescriptor, ...]
    semantic_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")

    @model_validator(mode="after")
    def validate_catalogue(self) -> "CatalogueInspection":
        if len(self.items) != MAX_CATALOGUE_ITEMS or len(self.relationship_rules) != MAX_RULE_ITEMS:
            raise ValueError("catalogue v1 requires exactly six templates and seven rules")
        if tuple(item.order for item in self.items) != tuple(range(1, MAX_CATALOGUE_ITEMS + 1)):
            raise ValueError("catalogue templates are not in the approved order")
        _unique([item.template_id for item in self.items], "template IDs")
        _unique([item.rule_id for item in self.relationship_rules], "rule IDs")
        template_ids = {item.template_id for item in self.items}
        rule_ids = {item.rule_id for item in self.relationship_rules}
        if any(set(item.relationship_rule_ids) - rule_ids for item in self.items):
            raise ValueError("template references an unknown relationship rule")
        if any(set(item.eligible_template_ids) - template_ids for item in self.relationship_rules):
            raise ValueError("relationship rule references an unknown template")
        expected = semantic_fingerprint(catalogue_semantic_payload(self.items, self.relationship_rules))
        if self.semantic_fingerprint != expected:
            raise ValueError("catalogue semantic fingerprint is invalid")
        return self


class CatalogueParameterValue(CatalogueModel):
    name: str = Field(pattern=r"^[a-z][a-z0-9_]{0,99}$")
    value: str | int | tuple[str, ...]
    confirmed: bool = False
    confirmation_id: str | None = Field(default=None, min_length=1, max_length=200)

    @model_validator(mode="after")
    def validate_confirmation(self) -> "CatalogueParameterValue":
        if self.confirmed != (self.confirmation_id is not None):
            raise ValueError("parameter confirmation requires both status and identity")
        return self


class CatalogueSelectionRequest(CatalogueModel):
    template_id: str = Field(min_length=1, max_length=200)
    template_version: int = Field(default=1, ge=1)
    competitive_session_type: str = Field(min_length=1, max_length=100)
    claim_kind: ClaimKind
    parameter_values: tuple[CatalogueParameterValue, ...] = ()

    @model_validator(mode="after")
    def validate_unique_parameters(self) -> "CatalogueSelectionRequest":
        _unique([item.name for item in self.parameter_values], "parameter values")
        return self


class CatalogueProposal(CatalogueModel):
    state: ProposalState
    template_id: str
    template_version: int
    template_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    catalogue_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    required_goals: tuple[CatalogueGoalMapping, ...]
    optional_goals: tuple[CatalogueGoalMapping, ...]
    target_shape: EvaluationTargetShape
    proposed_parameters: tuple[CatalogueParameterValue, ...]
    diagnostics: tuple[str, ...]
    limitations: tuple[str, ...]
    relationship_rule_ids: tuple[str, ...]

    @model_validator(mode="after")
    def validate_state(self) -> "CatalogueProposal":
        if self.state == "ready" and self.diagnostics:
            raise ValueError("ready proposals cannot contain diagnostics")
        if self.state != "ready" and not self.diagnostics:
            raise ValueError("non-ready proposals require diagnostics")
        return self


class AcceptanceSelection(CatalogueModel):
    name: str = Field(pattern=r"^[a-z][a-z0-9_]{0,99}$")
    value: str | int | tuple[str, ...]
    origin: Literal["analyst_selection", "deterministic_derivation"]
    rationale: str = Field(min_length=1, max_length=MAX_TEXT_CHARS)
    confirmed_by: str | None = Field(default=None, min_length=1, max_length=200)

    @model_validator(mode="after")
    def validate_selection_authority(self) -> "AcceptanceSelection":
        if self.origin == "analyst_selection" and self.confirmed_by is None:
            raise ValueError("analyst acceptance selections require confirmation")
        if self.origin == "deterministic_derivation" and self.confirmed_by is not None:
            raise ValueError("derived acceptance selections cannot claim human confirmation")
        return self


class AcceptanceCapabilityReference(CatalogueModel):
    capability_id: str
    capability_version: int = Field(ge=1)
    capability_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    result_type: str
    result_schema_version: int = Field(ge=1)
    provider_id: str
    provider_version: int = Field(ge=1)
    method_id: str
    method_version: int = Field(ge=1)
    policy_id: str
    policy_version: int = Field(ge=1)


class AcceptanceResultReference(CatalogueModel):
    result_type: str
    result_schema_version: int = Field(ge=1)
    result_id: str
    result_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    analytical_status: str


class CatalogueAcceptanceManifest(CatalogueModel):
    schema_version: Literal[1] = ACCEPTANCE_MANIFEST_SCHEMA_VERSION
    spec_id: Literal["SPEC-019"] = "SPEC-019"
    case_id: str = Field(pattern=r"^[a-z0-9-]+$")
    session_label: str = Field(min_length=1, max_length=300)
    session_type: Literal["race", "qualifying", "practice"]
    source_artifact: str = Field(min_length=1, max_length=500)
    source_artifact_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    source_snapshot_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    catalogue_id: Literal["f1-question-catalogue"] = CATALOGUE_ID
    catalogue_version: Literal[1] = CATALOGUE_VERSION
    catalogue_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    template_references: tuple[tuple[str, int, str], ...] = Field(min_length=1)
    capability_registry_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    planner_policy_id: Literal["investigation-planner"] = "investigation-planner"
    planner_policy_version: Literal[1] = 1
    capability_references: tuple[AcceptanceCapabilityReference, ...] = Field(min_length=1)
    rule_references: tuple[tuple[str, int, str], ...] = Field(min_length=1)
    selections: tuple[AcceptanceSelection, ...] = ()
    result_references: tuple[AcceptanceResultReference, ...] = Field(min_length=1)
    expected_outcomes: tuple[str, ...] = Field(min_length=1)
    automated_verdict: Literal["passed", "failed"]
    human_analytical_verdict: Literal["pending", "accepted", "rejected"] = "pending"
    manifest_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")

    @model_validator(mode="after")
    def validate_manifest_identity(self) -> "CatalogueAcceptanceManifest":
        _unique([item[0] for item in self.template_references], "manifest templates")
        _unique(
            [f"{item.capability_id}@{item.capability_version}" for item in self.capability_references],
            "manifest capabilities",
        )
        _unique([item[0] for item in self.rule_references], "manifest rules")
        _unique([item.name for item in self.selections], "manifest selections")
        _unique([item.result_id for item in self.result_references], "manifest results")
        payload = self.model_dump(mode="json", exclude={"manifest_fingerprint"})
        if self.manifest_fingerprint != semantic_fingerprint(payload):
            raise ValueError("acceptance manifest fingerprint is invalid")
        return self


class QuestionCatalogue:
    """Bounded read-only catalogue with capability compatibility checks."""

    def __init__(
        self,
        templates: tuple[QuestionTemplateDescriptor, ...],
        rules: tuple[RelationshipRuleDescriptor, ...],
        *,
        capabilities: AnalyticalCapabilityRegistry | None = None,
    ):
        self._templates = tuple(sorted(templates, key=lambda item: item.order))
        self._rules = tuple(sorted(rules, key=lambda item: (item.precedence, item.rule_id)))
        self._capabilities = capabilities or built_in_capability_registry()
        fingerprint = semantic_fingerprint(catalogue_semantic_payload(self._templates, self._rules))
        self._inspection = CatalogueInspection(
            items=self._templates,
            relationship_rules=self._rules,
            semantic_fingerprint=fingerprint,
        )
        self._validate_capability_mappings()

    def inspect(self) -> CatalogueInspection:
        return self._inspection

    def get(self, template_id: str, template_version: int = 1) -> QuestionTemplateDescriptor:
        for item in self._templates:
            if item.template_id == template_id and item.template_version == template_version:
                return item
        raise KeyError(f"unsupported catalogue template: {template_id}@{template_version}")

    def compatibility(self, template_id: str, template_version: int = 1) -> CatalogueState:
        try:
            self.get(template_id, template_version)
        except KeyError:
            return "unsupported"
        return "compatible"

    def propose(self, request: CatalogueSelectionRequest) -> CatalogueProposal:
        try:
            template = self.get(request.template_id, request.template_version)
        except KeyError:
            return _unsupported_proposal(request, self._inspection.semantic_fingerprint)
        diagnostics: list[str] = []
        state: ProposalState = "ready"
        if request.competitive_session_type not in template.supported_session_types:
            diagnostics.append("unsupported_session_type")
            state = "unavailable"
        if request.claim_kind not in template.target_shape.allowed_claim_kinds:
            diagnostics.append(
                "non_identifiable_claim"
                if request.claim_kind in {"causal", "intent", "counterfactual", "prediction"}
                else "unsupported_claim_kind"
            )
            state = "not_identifiable" if "non_identifiable_claim" in diagnostics else "unavailable"
        values = {item.name: item for item in request.parameter_values}
        proposed: list[CatalogueParameterValue] = []
        expected_names = {item.name for item in template.parameters}
        if set(values) - expected_names:
            diagnostics.append("unknown_parameter")
            if state == "ready":
                state = "needs_input"
        for contract in template.parameters:
            supplied = values.get(contract.name)
            if contract.origin == "deterministic_derivation":
                continue
            if supplied is None and contract.default_value is not None:
                supplied = CatalogueParameterValue(name=contract.name, value=contract.default_value)
            if supplied is None:
                diagnostics.append(f"missing_parameter:{contract.name}")
                if state == "ready":
                    state = "needs_input"
                continue
            problem = _parameter_problem(contract, supplied)
            if problem:
                diagnostics.append(f"{problem}:{contract.name}")
                if state == "ready":
                    state = "needs_input"
            elif contract.confirmation_required and not supplied.confirmed:
                diagnostics.append(f"unconfirmed_parameter:{contract.name}")
                if state == "ready":
                    state = "needs_input"
            proposed.append(supplied)
        return CatalogueProposal(
            state=state,
            template_id=template.template_id,
            template_version=template.template_version,
            template_fingerprint=template.semantic_fingerprint,
            catalogue_fingerprint=self._inspection.semantic_fingerprint,
            required_goals=template.required_goals,
            optional_goals=template.optional_goals,
            target_shape=template.target_shape,
            proposed_parameters=tuple(proposed),
            diagnostics=tuple(diagnostics),
            limitations=template.limitations,
            relationship_rule_ids=template.relationship_rule_ids,
        )

    def _validate_capability_mappings(self) -> None:
        for template in self._templates:
            for goal in (*template.required_goals, *template.optional_goals):
                if not any(
                    descriptor.result_type == goal.result_type
                    and descriptor.result_schema_version == goal.result_schema_version
                    and any(
                        session_type in descriptor.supported_session_types
                        for session_type in template.supported_session_types
                    )
                    for descriptor in self._capabilities.descriptors
                ):
                    raise ValueError(
                        f"catalogue goal has no compatible capability: {template.template_id}/{goal.result_type}"
                    )


def catalogue_semantic_payload(
    templates: tuple[QuestionTemplateDescriptor, ...],
    rules: tuple[RelationshipRuleDescriptor, ...],
) -> dict[str, object]:
    return {
        "catalogue_id": CATALOGUE_ID,
        "catalogue_version": CATALOGUE_VERSION,
        "schema_version": CATALOGUE_SCHEMA_VERSION,
        "templates": [
            {
                "template_id": item.template_id,
                "template_version": item.template_version,
                "semantic_fingerprint": item.semantic_fingerprint,
            }
            for item in sorted(templates, key=lambda value: value.order)
        ],
        "relationship_rules": [
            {
                "rule_id": item.rule_id,
                "rule_version": item.rule_version,
                "semantic_fingerprint": item.semantic_fingerprint,
            }
            for item in sorted(rules, key=lambda value: (value.precedence, value.rule_id))
        ],
    }


def built_in_question_catalogue() -> QuestionCatalogue:
    return QuestionCatalogue(_built_in_templates(), _built_in_rules())


def _unsupported_proposal(
    request: CatalogueSelectionRequest, catalogue_fingerprint: str
) -> CatalogueProposal:
    empty_shape = EvaluationTargetShape(
        allowed_claim_kinds=("factual",),
        answer_fields=("unsupported",),
        measurement_categories=("measured",),
    )
    return CatalogueProposal(
        state="unavailable",
        template_id=request.template_id,
        template_version=request.template_version,
        template_fingerprint="0" * 64,
        catalogue_fingerprint=catalogue_fingerprint,
        required_goals=(),
        optional_goals=(),
        target_shape=empty_shape,
        proposed_parameters=(),
        diagnostics=("unsupported_template_version",),
        limitations=("No fallback template is guessed.",),
        relationship_rule_ids=(),
    )


def _parameter_problem(
    contract: CatalogueParameterDescriptor, value: CatalogueParameterValue
) -> str | None:
    if contract.value_type == "string" and not isinstance(value.value, str):
        return "invalid_parameter_type"
    if contract.value_type == "integer" and (
        not isinstance(value.value, int) or isinstance(value.value, bool)
    ):
        return "invalid_parameter_type"
    if contract.value_type == "string_list" and not (
        isinstance(value.value, tuple)
        and bool(value.value)
        and all(isinstance(item, str) and item for item in value.value)
    ):
        return "invalid_parameter_type"
    if isinstance(value.value, int):
        if contract.minimum is not None and value.value < contract.minimum:
            return "parameter_below_minimum"
        if contract.maximum is not None and value.value > contract.maximum:
            return "parameter_above_maximum"
    return None


_ALL_RULES = (
    "f1.authoritative-fact-match",
    "f1.bounded-delta-direction",
    "f1.descriptive-sample-alignment",
    "f1.recorded-context-intersection",
    "f1.provider-confounder",
    "f1.required-evidence-insufficient",
    "f1.causal-restraint",
)

_NON_IDENTIFIABLE = (
    "strategy_intent",
    "counterfactual_strategy",
    "pure_tyre_degradation",
    "fuel_corrected_pace",
    "setup_attribution",
    "damage_attribution",
    "engine_or_deployment_mode",
    "practice_programme_intent",
    "race_prediction",
)

_PRACTICE_LIMIT = (
    "Fuel load, engine or deployment mode, setup, tyre preparation, cooling, traffic, programme, management, damage, and intent are unknown."
)


def _goal(result_type: str, *, optional: bool = False, condition: str | None = None) -> CatalogueGoalMapping:
    return CatalogueGoalMapping(result_type=result_type, optional=optional, condition=condition)


def _parameter(
    name: str,
    label: str,
    *,
    value_type: Literal["string", "integer", "string_list"] = "string",
    default: int | None = None,
    minimum: int | None = None,
    maximum: int | None = None,
    derived: str | None = None,
) -> CatalogueParameterDescriptor:
    if derived:
        return CatalogueParameterDescriptor(
            name=name,
            label=label,
            value_type=value_type,
            origin="deterministic_derivation",
            confirmation_required=False,
            derivation_rule_id=derived,
            derivation_rule_version=1,
            minimum=minimum,
            maximum=maximum,
        )
    return CatalogueParameterDescriptor(
        name=name,
        label=label,
        value_type=value_type,
        origin="catalogue_default" if default is not None else "analyst_selection",
        default_class="analytical_choice" if default is not None else "none",
        default_value=default,
        minimum=minimum,
        maximum=maximum,
    )


def _shape(
    claim: ClaimKind,
    fields: tuple[str, ...],
    categories: tuple[Literal["measured", "derived", "descriptive"], ...],
    *,
    sign: str | None = None,
    units: tuple[str, ...] = (),
) -> EvaluationTargetShape:
    return EvaluationTargetShape(
        allowed_claim_kinds=(claim,),
        answer_fields=fields,
        measurement_categories=categories,
        sign_convention=sign,
        unit_conventions=units,
    )


def _built_in_templates() -> tuple[QuestionTemplateDescriptor, ...]:
    return (
        QuestionTemplateDescriptor(
            template_id="f1.race.recorded-chronology", template_version=1, order=1,
            display_name="Recorded race chronology",
            question_text="What recorded events accompanied [driver]'s grid-to-finish and position changes in [Race]?",
            supported_session_types=("race",),
            required_goals=tuple(_goal(value) for value in (
                "race_classification", "grid_to_finish_movement", "position_change_interval",
                "pit_stop_sequence", "neutralisation_periods", "retirement_status",
            )),
            parameters=(_parameter("focal_driver", "Driver"),),
            target_shape=_shape("factual", ("official_outcome", "position_changes", "recorded_context"), ("measured", "derived")),
            relationship_rule_ids=("f1.authoritative-fact-match", "f1.recorded-context-intersection", "f1.provider-confounder", "f1.required-evidence-insufficient", "f1.causal-restraint"),
            limitations=("Recorded co-occurrence does not establish cause.",),
            non_identifiable_claim_classes=_NON_IDENTIFIABLE,
            safe_answer_boundary="Recorded official outcome and chronology; co-occurrence is not cause.",
            acceptance_fixture_ids=("2023-bahrain-race",),
        ),
        QuestionTemplateDescriptor(
            template_id="f1.race.direct-gap-interval", template_version=1, order=2,
            display_name="Direct gap over a declared interval",
            question_text="What was the measured direct-gap change between [focal] and [reference] over laps [start]-[end] in [Race]?",
            supported_session_types=("race",),
            required_goals=(_goal("measured_gap_change"),),
            optional_goals=tuple(_goal(value, optional=True, condition="when source coverage exists") for value in ("pit_stop_sequence", "neutralisation_periods", "position_change_interval")),
            parameters=(_parameter("focal_driver", "Focal driver"), _parameter("reference_driver", "Reference driver"), _parameter("start_lap", "Start lap", value_type="integer", minimum=1), _parameter("end_lap", "End lap", value_type="integer", minimum=1)),
            target_shape=_shape("comparative", ("start_gap", "end_gap", "gap_change", "context"), ("measured",), sign="Positive means the focal driver lost time; negative means gained.", units=("seconds", "laps")),
            relationship_rule_ids=("f1.bounded-delta-direction", "f1.recorded-context-intersection", "f1.provider-confounder", "f1.required-evidence-insufficient", "f1.causal-restraint"),
            limitations=("Direct timing is required; cumulative representative pace is not a substitute.",),
            non_identifiable_claim_classes=_NON_IDENTIFIABLE,
            safe_answer_boundary="Direct timing-stream change for the declared interval with exact context.",
            acceptance_fixture_ids=("2023-bahrain-race",),
        ),
        QuestionTemplateDescriptor(
            template_id="f1.race.pit-cycle-comparison", template_version=1, order=3,
            display_name="Declared pit-cycle comparison",
            question_text="What was the measured direct-gap change between [focal] and [rival] across [focal stop], and was the window confounded?",
            supported_session_types=("race",),
            required_goals=tuple(_goal(value) for value in ("measured_pit_cycle_comparison", "pit_stop_sequence", "neutralisation_periods")),
            parameters=(_parameter("focal_driver", "Focal driver"), _parameter("rival_driver", "Rival driver"), _parameter("focal_stop", "Focal stop"), _parameter("post_stop_window", "Post-stop search window", value_type="integer", default=3, minimum=3, maximum=5)),
            target_shape=_shape("comparative", ("pre_gap", "post_gap", "gap_change", "position_crossing", "confounders"), ("measured", "derived"), sign="Positive means the focal driver lost time; negative means gained.", units=("seconds", "race laps")),
            relationship_rule_ids=("f1.bounded-delta-direction", "f1.recorded-context-intersection", "f1.provider-confounder", "f1.required-evidence-insufficient", "f1.causal-restraint"),
            limitations=("The measurement is not an undercut verdict, strategy-success judgment, or no-stop estimate.",),
            non_identifiable_claim_classes=_NON_IDENTIFIABLE,
            safe_answer_boundary="Measured change across one declared pit cycle, with confounders retained.",
            acceptance_fixture_ids=("2023-bahrain-race",),
        ),
        QuestionTemplateDescriptor(
            template_id="f1.race.stint-pace-evolution", template_version=1, order=4,
            display_name="Selected stint pace and evolution",
            question_text="What do [selected driver-stints] show about representative pace and observed pace evolution in [Race]?",
            supported_session_types=("race",),
            required_goals=(_goal("stint_pace"),),
            optional_goals=(_goal("observed_pace_evolution", optional=True, condition="for every eligible selected stint"), _goal("unrestricted_descriptive_distribution", optional=True, condition="when two selected stints need a joint non-scalar view")),
            parameters=(_parameter("selected_driver_stints", "Driver-stints", value_type="string_list"),),
            target_shape=_shape("descriptive", ("representative_samples", "pace_summary", "observed_evolution", "basis", "limitations"), ("derived", "descriptive"), units=("seconds", "seconds per tyre-age lap", "seconds per stint-progress lap")),
            relationship_rule_ids=("f1.descriptive-sample-alignment", "f1.provider-confounder", "f1.required-evidence-insufficient", "f1.causal-restraint"),
            limitations=("No fuel correction, pure-degradation claim, automatic ranking, or generic cross-driver scalar.",),
            non_identifiable_claim_classes=_NON_IDENTIFIABLE,
            safe_answer_boundary="Independent representative samples and basis-compatible observed slopes.",
            acceptance_fixture_ids=("2023-bahrain-race",),
        ),
        QuestionTemplateDescriptor(
            template_id="f1.qualifying.margins-sectors", template_version=1, order=5,
            display_name="Official qualifying margins and sectors",
            question_text="What were the recorded Q1/Q2/Q3 margins and, when comparable, how did Q3 sectors contribute to the pole-to-P2 gap?",
            supported_session_types=("qualifying",),
            required_goals=tuple(_goal(value) for value in ("qualifying_segment_classification", "qualifying_margin_comparison")),
            optional_goals=tuple(_goal(value, optional=True, condition="when the governed source and comparability contract permits it") for value in ("qualifying_sector_contribution", "qualifying_conditions", "qualifying_interruptions", "qualifying_deleted_laps")),
            parameters=(_parameter("q3_pole_p2_lap_pair", "Official Q3 pole/P2 lap pair", derived="official-q3-pole-p2-best-laps"),),
            target_shape=_shape("factual", ("official_segment_outcomes", "within_segment_margins", "q3_sector_contribution", "omissions"), ("measured", "derived"), units=("seconds",)),
            relationship_rule_ids=("f1.authoritative-fact-match", "f1.bounded-delta-direction", "f1.recorded-context-intersection", "f1.provider-confounder", "f1.required-evidence-insufficient", "f1.causal-restraint"),
            limitations=("Only official within-segment margins; sector contribution requires a comparable reconciled Q3 pair.",),
            non_identifiable_claim_classes=_NON_IDENTIFIABLE,
            safe_answer_boundary="Official within-segment outcomes; sectors only for the governed comparable Q3 pair.",
            acceptance_fixture_ids=("2024-bahrain-qualifying", "2022-austria-qualifying", "2021-belgium-qualifying"),
        ),
        QuestionTemplateDescriptor(
            template_id="f1.practice.matched-long-runs", template_version=1, order=6,
            display_name="Matched Practice long runs",
            question_text="Are [focal run] and [reference run] comparable on shared tyre age, and what observed paired difference do they show?",
            supported_session_types=("practice",),
            required_goals=tuple(_goal(value) for value in ("practice_run_chronology", "practice_long_run_pace", "practice_long_run_comparison", "practice_conditions", "practice_interruptions")),
            optional_goals=(_goal("practice_observed_pace_evolution", optional=True, condition="when supported"), _goal("practice_traffic_context", optional=True, condition="when supported")),
            parameters=(_parameter("focal_driver", "Focal driver"), _parameter("reference_driver", "Reference driver"), _parameter("focal_run", "Focal run"), _parameter("reference_run", "Reference run")),
            target_shape=_shape("comparative", ("run_observations", "comparability", "shared_tyre_ages", "paired_median", "limitations"), ("derived", "descriptive"), units=("seconds", "tyre-age laps")),
            relationship_rule_ids=("f1.bounded-delta-direction", "f1.descriptive-sample-alignment", "f1.recorded-context-intersection", "f1.provider-confounder", "f1.required-evidence-insufficient", "f1.causal-restraint"),
            limitations=(_PRACTICE_LIMIT,),
            non_identifiable_claim_classes=_NON_IDENTIFIABLE,
            safe_answer_boundary="Observed paired difference only after same-compound shared-tyre-age comparability passes.",
            acceptance_fixture_ids=("2024-bahrain-fp2", "2023-netherlands-fp2", "2022-japan-fp2"),
        ),
    )


def _built_in_rules() -> tuple[RelationshipRuleDescriptor, ...]:
    all_templates = tuple(item.template_id for item in _built_in_templates())
    return (
        RelationshipRuleDescriptor(rule_id="f1.authoritative-fact-match", rule_version=1, eligible_template_ids=all_templates, eligible_claim_kinds=("factual",), permitted_roles=("supports", "contradicts"), precedence=1, requires_expected_observation=True, rationale_template="The authoritative fact matches or conflicts with the exact factual target."),
        RelationshipRuleDescriptor(rule_id="f1.bounded-delta-direction", rule_version=1, eligible_template_ids=all_templates, eligible_claim_kinds=("comparative",), permitted_roles=("supports", "challenges", "contradicts"), precedence=2, requires_expected_observation=True, rationale_template="The governed bounded delta is compared with the confirmed expected observation."),
        RelationshipRuleDescriptor(rule_id="f1.descriptive-sample-alignment", rule_version=1, eligible_template_ids=all_templates, eligible_claim_kinds=("descriptive",), permitted_roles=("supports", "challenges"), precedence=3, requires_expected_observation=True, rationale_template="The descriptive sample matches the confirmed sample and method basis."),
        RelationshipRuleDescriptor(rule_id="f1.recorded-context-intersection", rule_version=1, eligible_template_ids=all_templates, eligible_claim_kinds=("factual", "descriptive", "comparative", "causal", "intent", "counterfactual", "prediction"), permitted_roles=("contextualizes",), precedence=4, rationale_template="Recorded context intersects the exact confirmed scope."),
        RelationshipRuleDescriptor(rule_id="f1.provider-confounder", rule_version=1, eligible_template_ids=all_templates, eligible_claim_kinds=("factual", "descriptive", "comparative", "causal", "intent", "counterfactual", "prediction"), permitted_roles=("confounds",), precedence=5, rationale_template="A provider-owned material mismatch confounds the affected interpretation."),
        RelationshipRuleDescriptor(rule_id="f1.required-evidence-insufficient", rule_version=1, eligible_template_ids=all_templates, eligible_claim_kinds=("factual", "descriptive", "comparative", "causal", "intent", "counterfactual", "prediction"), permitted_roles=("insufficient",), precedence=6, rationale_template="Required evidence is unavailable, partial, conflicting, or non-identifying."),
        RelationshipRuleDescriptor(rule_id="f1.causal-restraint", rule_version=1, eligible_template_ids=all_templates, eligible_claim_kinds=("causal", "intent", "counterfactual", "prediction"), permitted_roles=("contextualizes", "confounds", "insufficient"), precedence=7, rationale_template="Initial public-data evidence cannot directionally establish cause, intent, counterfactual, or prediction."),
    )


def _unique(values: list[str] | tuple[str, ...], label: str) -> None:
    if len(values) != len(set(values)):
        raise ValueError(f"{label} must be unique")
