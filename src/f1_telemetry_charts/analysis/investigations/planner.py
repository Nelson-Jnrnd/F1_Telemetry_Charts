"""Metadata-only deterministic capability resolution and immutable planning."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from .capabilities import AnalyticalCapabilityRegistry, CapabilityRegistryError
from .planning_models import (
    MAX_DIAGNOSTICS,
    MAX_PLAN_DEPTH,
    MAX_PLAN_NODES,
    PLANNER_POLICY_ID,
    PLANNER_POLICY_VERSION,
    AnalysisPlan,
    AnalysisTaskNode,
    CanonicalParameterBinding,
    CapabilityDescriptor,
    FeasibilityDiagnostic,
    FeasibilityResult,
    ParameterContract,
    ParameterInput,
    PlanCurrency,
    PlanningGoal,
    PlanningRequest,
    SnapshotMetadata,
    plan_semantic_payload,
    task_semantic_payload,
)
from .serialization import semantic_fingerprint


class PlanningIntegrityError(ValueError):
    pass


_PRECEDENCE = {
    "analyst_selection": 0,
    "confirmed_catalogue": 1,
    "deterministic_derivation": 2,
}
_OUTCOME_PRECEDENCE = {
    "not_identifiable": 0,
    "needs_input": 1,
    "unavailable": 2,
    "degraded": 3,
    "ready": 4,
}


class DeterministicPlanner:
    def __init__(
        self,
        registry: AnalyticalCapabilityRegistry,
        *,
        planner_policy_id: str = PLANNER_POLICY_ID,
        planner_policy_version: int = PLANNER_POLICY_VERSION,
        max_nodes: int = MAX_PLAN_NODES,
        max_depth: int = MAX_PLAN_DEPTH,
        max_diagnostics: int = MAX_DIAGNOSTICS,
    ):
        if min(planner_policy_version, max_nodes, max_depth, max_diagnostics) < 1:
            raise ValueError("planner policy versions and bounds must be positive")
        self.registry = registry
        self.planner_policy_id = planner_policy_id
        self.planner_policy_version = planner_policy_version
        self.max_nodes = max_nodes
        self.max_depth = max_depth
        self.max_diagnostics = min(max_diagnostics, MAX_DIAGNOSTICS)

    def preflight(self, request: PlanningRequest) -> AnalysisPlan:
        return self._plan(request)

    def create_plan(self, request: PlanningRequest) -> AnalysisPlan:
        return self._plan(request)

    def _plan(self, request: PlanningRequest) -> AnalysisPlan:
        diagnostics: list[FeasibilityDiagnostic] = []
        nodes_by_semantic: dict[str, dict[str, Any]] = {}
        goal_nodes: dict[str, str] = {}
        visiting: list[tuple[str, int, str]] = []
        maximum_depth = 0

        if not request.goals:
            diagnostics.append(
                _diagnostic(
                    "needs_input",
                    "missing_goal",
                    "goals",
                    "An analyst-selected goal or confirmed catalogue mapping is required.",
                    recovery="goal",
                )
            )

        snapshots = {item.session_id: item for item in request.snapshots}
        inputs_by_goal: dict[str, list[ParameterInput]] = defaultdict(list)
        for item in request.parameter_inputs:
            inputs_by_goal[item.goal_id].append(item)

        def expand(
            goal: PlanningGoal,
            inherited_inputs: tuple[ParameterInput, ...] = (),
            depth: int = 1,
        ) -> str | None:
            nonlocal maximum_depth
            maximum_depth = max(maximum_depth, depth)
            snapshot = snapshots.get(goal.session_id)
            descriptor, resolution_diagnostics = self._resolve(goal, snapshot)
            diagnostics.extend(resolution_diagnostics)
            if descriptor is None:
                return None
            cycle_key = (
                descriptor.capability_id,
                descriptor.capability_version,
                goal.session_id,
            )
            if cycle_key in visiting:
                chain = " -> ".join(item[0] for item in (*visiting, cycle_key))
                raise PlanningIntegrityError(f"capability dependency cycle: {chain}")
            visiting.append(cycle_key)
            bindings, binding_diagnostics = self._bind_parameters(
                descriptor,
                goal,
                tuple(inputs_by_goal.get(goal.goal_id, ())) + inherited_inputs,
                request,
            )
            diagnostics.extend(binding_diagnostics)
            feasibility = self._feasibility(descriptor, goal, snapshot, bindings)
            diagnostics.extend(feasibility.diagnostics)

            dependency_ids: list[str] = []
            for index, dependency in enumerate(descriptor.dependencies):
                dependency_goal_id = "dependency-" + semantic_fingerprint(
                    {
                        "parent_goal_id": goal.goal_id,
                        "index": index,
                        "contract": dependency.model_dump(mode="json"),
                    }
                )
                projected: list[ParameterInput] = []
                parent_values = {item.name: item for item in bindings}
                for parent_name, child_name in dependency.parameter_projection:
                    if parent_name not in parent_values:
                        raise PlanningIntegrityError(
                            f"missing dependency projection source: {parent_name}"
                        )
                    parent = parent_values[parent_name]
                    projected.append(
                        ParameterInput(
                            goal_id=dependency_goal_id,
                            name=child_name,
                            value=parent.value,
                            unit=parent.unit,
                            origin="deterministic_derivation",
                            derivation_rule_id="dependency-parameter-projection",
                            derivation_rule_version=1,
                            source_fingerprints=(semantic_fingerprint(parent),),
                        )
                    )
                child_goal = PlanningGoal(
                    goal_id=dependency_goal_id,
                    result_type=dependency.result_type,
                    result_schema_version=dependency.result_schema_version,
                    session_id=goal.session_id,
                    origin="analyst_selection",
                    claim_class=goal.claim_class,
                )
                child_id = expand(child_goal, tuple(projected), depth + 1)
                if child_id is None:
                    if dependency.optional and descriptor.degraded_modes:
                        mode = descriptor.degraded_modes[0]
                        diagnostic = _diagnostic(
                            "degraded",
                            mode.reason_code,
                            f"goals.{goal.goal_id}.dependencies.{index}",
                            "Optional dependency is unavailable under a declared degraded mode.",
                            limitation=mode.limitation,
                        )
                        diagnostics.append(diagnostic)
                        feasibility = FeasibilityResult(
                            state="degraded", diagnostics=(diagnostic,)
                        )
                        continue
                    visiting.pop()
                    return None
                dependency_ids.append(child_id)

            visiting.pop()
            if snapshot is None or snapshot.snapshot_id is None or snapshot.dataset_hash is None:
                return None
            node_payload: dict[str, Any] = {
                "schema_version": 1,
                "goal_ids": (goal.goal_id,),
                "capability_id": descriptor.capability_id,
                "capability_version": descriptor.capability_version,
                "capability_fingerprint": descriptor.semantic_fingerprint,
                "analysis_provider_id": descriptor.analysis_provider_id,
                "analysis_provider_version": descriptor.analysis_provider_version,
                "method_id": descriptor.method_id,
                "method_version": descriptor.method_version,
                "policy_id": descriptor.policy_id,
                "policy_version": descriptor.policy_version,
                "result_type": descriptor.result_type,
                "result_schema_version": descriptor.result_schema_version,
                "measurement_category": descriptor.measurement_category,
                "session_id": goal.session_id,
                "snapshot_id": snapshot.snapshot_id,
                "dataset_hash": snapshot.dataset_hash,
                "parameters": tuple(sorted(bindings, key=lambda item: item.name)),
                "dependency_task_ids": tuple(sorted(dependency_ids)),
                "feasibility": feasibility,
                "limitations": descriptor.limitations,
                "resource_expectation": descriptor.resource_expectation,
            }
            task_fingerprint = semantic_fingerprint(task_semantic_payload(node_payload))
            semantic_key = task_fingerprint
            if semantic_key in nodes_by_semantic:
                existing = nodes_by_semantic[semantic_key]
                existing["goal_ids"] = tuple(sorted(set(existing["goal_ids"]) | {goal.goal_id}))
            else:
                node_payload["task_fingerprint"] = task_fingerprint
                node_payload["task_id"] = f"task-{task_fingerprint}"
                nodes_by_semantic[semantic_key] = node_payload
            goal_nodes[goal.goal_id] = nodes_by_semantic[semantic_key]["task_id"]
            return nodes_by_semantic[semantic_key]["task_id"]

        for goal in sorted(request.goals, key=lambda item: item.goal_id):
            expand(goal)

        if len(nodes_by_semantic) > self.max_nodes or maximum_depth > self.max_depth:
            diagnostics.append(
                _diagnostic(
                    "unavailable",
                    "policy_limit_exceeded",
                    "planner_policy",
                    f"Plan requires {len(nodes_by_semantic)} nodes at depth {maximum_depth}; "
                    f"policy permits {self.max_nodes} nodes and depth {self.max_depth}.",
                )
            )

        nodes = self._topological_nodes(nodes_by_semantic)
        edges = tuple(
            sorted(
                (dependency_id, node.task_id)
                for node in nodes
                for dependency_id in node.dependency_task_ids
            )
        )
        outcome = _aggregate_outcome(diagnostics)
        if not diagnostics and any(goal.goal_id not in goal_nodes for goal in request.goals):
            outcome = "unavailable"
        semantic_diagnostics = sorted(
            diagnostics,
            key=lambda item: (
                _OUTCOME_PRECEDENCE[item.state],
                item.reason_code,
                item.affected_path,
                semantic_fingerprint(item.model_dump(mode="json")),
            ),
        )
        returned = tuple(semantic_diagnostics[: self.max_diagnostics])
        plan_payload: dict[str, Any] = {
            "schema_version": 1,
            "analysis_id": request.analysis_id,
            "investigation_id": request.investigation_id,
            "question_revision_id": request.question_revision_id,
            "question_fingerprint": request.question_fingerprint,
            "planning_request": request,
            "registry_fingerprint": self.registry.fingerprint,
            "planner_policy_id": self.planner_policy_id,
            "planner_policy_version": self.planner_policy_version,
            "planner_limits": {
                "max_nodes": self.max_nodes,
                "max_depth": self.max_depth,
                "max_diagnostics": self.max_diagnostics,
            },
            "outcome": outcome,
            "executable": outcome in {"ready", "degraded"},
            "nodes": nodes,
            "edges": edges,
            "diagnostics": returned,
            "diagnostic_total": len(semantic_diagnostics),
            "diagnostics_truncated": len(semantic_diagnostics) > len(returned),
        }
        plan_fingerprint = semantic_fingerprint(plan_semantic_payload(plan_payload))
        plan_payload["plan_fingerprint"] = plan_fingerprint
        plan_payload["plan_id"] = f"plan-{plan_fingerprint}"
        return AnalysisPlan.model_validate(plan_payload)

    def _resolve(
        self, goal: PlanningGoal, snapshot: SnapshotMetadata | None
    ) -> tuple[CapabilityDescriptor | None, list[FeasibilityDiagnostic]]:
        session_type = snapshot.competitive_session_type if snapshot else "unknown"
        candidates = self.registry.candidates(
            goal.result_type, goal.result_schema_version, session_type
        )
        if goal.pinned_capability_id:
            try:
                pinned = self.registry.get(
                    goal.pinned_capability_id, goal.pinned_capability_version or 0
                )
            except CapabilityRegistryError:
                return None, [
                    _diagnostic(
                        "unavailable",
                        "unsupported_provider",
                        f"goals.{goal.goal_id}.pin",
                        "The pinned capability ID/version is not registered.",
                    )
                ]
            if pinned not in candidates:
                return None, [
                    _diagnostic(
                        "unavailable",
                        "incompatible_scope",
                        f"goals.{goal.goal_id}.pin",
                        "The pinned capability is not eligible for the exact goal and session.",
                    )
                ]
            if pinned.source == "extension" and pinned.capability_id not in self.registry.enabled_extension_ids:
                return None, [
                    _diagnostic(
                        "unavailable",
                        "extension_disabled",
                        f"goals.{goal.goal_id}.pin",
                        "The pinned extension is not enabled.",
                    )
                ]
            return pinned, []
        defaults = [item for item in candidates if item.source == "built_in" and item.built_in_default]
        if len(defaults) == 1:
            return defaults[0], []
        if candidates:
            return None, [
                _diagnostic(
                    "needs_input",
                    "ambiguous_capability",
                    f"goals.{goal.goal_id}",
                    "Multiple eligible capabilities require an exact analyst pin.",
                    recovery="capability_pin",
                    candidates=tuple(
                        f"{item.capability_id}@{item.capability_version}" for item in candidates
                    ),
                )
            ]
        known_result = any(
            item.result_type == goal.result_type
            and item.result_schema_version == goal.result_schema_version
            for item in self.registry.descriptors
        )
        return None, [
            _diagnostic(
                "unavailable",
                "unsupported_session_type" if known_result else "unsupported_provider",
                f"goals.{goal.goal_id}",
                "No eligible capability supports the exact requested result and session.",
            )
        ]

    def _bind_parameters(
        self,
        descriptor: CapabilityDescriptor,
        goal: PlanningGoal,
        inputs: tuple[ParameterInput, ...],
        request: PlanningRequest,
    ) -> tuple[tuple[CanonicalParameterBinding, ...], list[FeasibilityDiagnostic]]:
        diagnostics: list[FeasibilityDiagnostic] = []
        bindings: list[CanonicalParameterBinding] = []
        for contract in descriptor.parameters:
            candidates = [item for item in inputs if item.name == contract.name]
            selected: ParameterInput | None = None
            if candidates:
                best = min(_PRECEDENCE[item.origin] for item in candidates)
                at_level = [item for item in candidates if _PRECEDENCE[item.origin] == best]
                canonical_values = {
                    semantic_fingerprint(_canonical_value(contract, item.value, item.unit))
                    for item in at_level
                }
                if len(canonical_values) > 1:
                    diagnostics.append(
                        _diagnostic(
                            "needs_input",
                            "conflicting_parameter_binding",
                            f"goals.{goal.goal_id}.parameters.{contract.name}",
                            "Conflicting values exist at the same binding precedence.",
                            recovery=contract.name,
                        )
                    )
                    continue
                selected = at_level[0]
            if selected is None and contract.default_class == "none":
                diagnostics.append(
                    _diagnostic(
                        "needs_input",
                        "missing_required_parameter",
                        f"goals.{goal.goal_id}.parameters.{contract.name}",
                        "A required parameter has no explicit or derived value.",
                        recovery=contract.name,
                    )
                )
                continue
            if selected is None:
                value, unit = _canonical_value(contract, contract.default_value, contract.unit)
                confirmation_id = None
                origin = "safe_technical_default"
                if contract.default_class == "analytical_choice":
                    confirmation = next(
                        (
                            item
                            for item in request.analytical_choice_confirmations
                            if item.goal_id == goal.goal_id
                            and item.parameter_name == contract.name
                            and item.value_fingerprint
                            == semantic_fingerprint({"value": value, "unit": unit})
                        ),
                        None,
                    )
                    if confirmation is None:
                        diagnostics.append(
                            _diagnostic(
                                "needs_input",
                                "unconfirmed_analytical_choice",
                                f"goals.{goal.goal_id}.parameters.{contract.name}",
                                "The analytical default requires explicit confirmation.",
                                recovery=contract.name,
                            )
                        )
                        continue
                    confirmation_id = confirmation.confirmation_id
                    origin = "confirmed_catalogue"
                bindings.append(
                    CanonicalParameterBinding(
                        name=contract.name,
                        value=value,
                        unit=unit,
                        origin=origin,
                        confirmation_id=confirmation_id,
                        canonicalization_id=contract.canonicalization_id,
                        canonicalization_version=contract.canonicalization_version,
                    )
                )
                continue
            try:
                value, unit = _canonical_value(contract, selected.value, selected.unit)
                _validate_bound_value(contract, value)
            except ValueError as exc:
                diagnostics.append(
                    _diagnostic(
                        "needs_input",
                        "invalid_parameter_binding",
                        f"goals.{goal.goal_id}.parameters.{contract.name}",
                        str(exc),
                        recovery=contract.name,
                    )
                )
                continue
            bindings.append(
                CanonicalParameterBinding(
                    name=contract.name,
                    value=value,
                    unit=unit,
                    origin=selected.origin,
                    confirmation_id=selected.confirmation_id,
                    derivation_rule_id=selected.derivation_rule_id,
                    derivation_rule_version=selected.derivation_rule_version,
                    source_fingerprints=tuple(sorted(selected.source_fingerprints)),
                    canonicalization_id=contract.canonicalization_id,
                    canonicalization_version=contract.canonicalization_version,
                )
            )
        return tuple(bindings), diagnostics

    def _feasibility(
        self,
        descriptor: CapabilityDescriptor,
        goal: PlanningGoal,
        snapshot: SnapshotMetadata | None,
        bindings: tuple[CanonicalParameterBinding, ...],
    ) -> FeasibilityResult:
        diagnostics: list[FeasibilityDiagnostic] = []
        if goal.claim_class in descriptor.non_identifiable_claim_classes:
            diagnostics.append(
                _diagnostic(
                    "not_identifiable",
                    "non_identifiable_claim",
                    f"goals.{goal.goal_id}.claim_class",
                    "The declared public evidence cannot identify this claim class.",
                )
            )
        if snapshot is None or snapshot.snapshot_id is None or snapshot.dataset_hash is None:
            diagnostics.append(
                _diagnostic(
                    "needs_input" if snapshot is None else "unavailable",
                    "missing_snapshot",
                    f"goals.{goal.goal_id}.snapshot",
                    "The exact local snapshot reference is missing.",
                    recovery="snapshot_selection" if snapshot is None else None,
                )
            )
        else:
            missing = sorted(
                set(descriptor.snapshot_requirement.dataset_fields) - set(snapshot.dataset_fields)
            )
            for field in missing:
                mode = next(
                    (item for item in descriptor.degraded_modes if field in item.missing_fields),
                    None,
                )
                diagnostics.append(
                    _diagnostic(
                        "degraded" if mode else "unavailable",
                        mode.reason_code if mode else "missing_dataset_field",
                        f"snapshots.{snapshot.session_id}.dataset_fields.{field}",
                        f"Required recorded dataset field is absent: {field}.",
                        limitation=mode.limitation if mode else None,
                    )
                )
            for field in descriptor.snapshot_requirement.metadata_fields:
                if field not in snapshot.metadata:
                    diagnostics.append(
                        _diagnostic(
                            "unavailable",
                            "missing_metadata_field",
                            f"snapshots.{snapshot.session_id}.metadata.{field}",
                            f"Required snapshot metadata is absent: {field}.",
                        )
                    )
            for predicate in descriptor.snapshot_requirement.coverage_predicates:
                value = snapshot.coverage.get(predicate.field)
                if not isinstance(value, (int, float)) or float(value) < predicate.minimum:
                    mode = next(
                        (
                            item
                            for item in descriptor.degraded_modes
                            if predicate.field in item.insufficient_coverage_fields
                        ),
                        None,
                    )
                    diagnostics.append(
                        _diagnostic(
                            "degraded" if mode else "unavailable",
                            mode.reason_code if mode else "insufficient_coverage",
                            f"snapshots.{snapshot.session_id}.coverage.{predicate.field}",
                            f"Recorded coverage does not meet minimum {predicate.minimum}.",
                            limitation=mode.limitation if mode else None,
                        )
                    )
            for precondition in descriptor.snapshot_requirement.quality_preconditions:
                if not snapshot.quality.get(precondition):
                    diagnostics.append(
                        _diagnostic(
                            "unavailable",
                            "quality_precondition_failed",
                            f"snapshots.{snapshot.session_id}.quality.{precondition}",
                            f"Required snapshot quality precondition is not satisfied: {precondition}.",
                        )
                    )
        state = _aggregate_state(diagnostics)
        return FeasibilityResult(state=state, diagnostics=tuple(diagnostics))

    def _topological_nodes(
        self, values: dict[str, dict[str, Any]]
    ) -> tuple[AnalysisTaskNode, ...]:
        remaining = {payload["task_id"]: payload for payload in values.values()}
        ordered: list[AnalysisTaskNode] = []
        emitted: set[str] = set()
        while remaining:
            ready = sorted(
                task_id
                for task_id, payload in remaining.items()
                if set(payload["dependency_task_ids"]).issubset(emitted)
            )
            if not ready:
                raise PlanningIntegrityError("task graph is cyclic or references a missing node")
            for task_id in ready:
                payload = remaining.pop(task_id)
                ordered.append(AnalysisTaskNode.model_validate(payload))
                emitted.add(task_id)
        return tuple(ordered)


def compare_plan_currency(
    plan: AnalysisPlan,
    request: PlanningRequest,
    registry: AnalyticalCapabilityRegistry,
    *,
    planner_policy_id: str = PLANNER_POLICY_ID,
    planner_policy_version: int = PLANNER_POLICY_VERSION,
    max_nodes: int = MAX_PLAN_NODES,
    max_depth: int = MAX_PLAN_DEPTH,
    max_diagnostics: int = MAX_DIAGNOSTICS,
) -> PlanCurrency:
    try:
        current = DeterministicPlanner(
            registry,
            planner_policy_id=planner_policy_id,
            planner_policy_version=planner_policy_version,
            max_nodes=max_nodes,
            max_depth=max_depth,
            max_diagnostics=max_diagnostics,
        ).preflight(request)
    except PlanningIntegrityError:
        return PlanCurrency(
            status="outdated",
            mismatch_reasons=("current_planning_contract_invalid",),
            current_plan_id=None,
        )
    reasons: set[str] = set()
    if plan.analysis_id != request.analysis_id or plan.investigation_id != request.investigation_id:
        reasons.add("ownership_changed")
    if plan.question_revision_id != request.question_revision_id:
        reasons.add("question_revision_changed")
    if plan.question_fingerprint != request.question_fingerprint:
        reasons.add("question_fingerprint_changed")
    if plan.planning_request != request:
        reasons.add("planning_request_changed")
    if plan.planning_request.goals != request.goals:
        reasons.add("goals_or_pins_changed")
    if (
        plan.planning_request.parameter_inputs != request.parameter_inputs
        or plan.planning_request.analytical_choice_confirmations
        != request.analytical_choice_confirmations
    ):
        reasons.add("parameter_authority_changed")
    if plan.planning_request.enabled_extension_ids != request.enabled_extension_ids:
        reasons.add("extension_enablement_changed")
    if plan.registry_fingerprint != registry.fingerprint:
        reasons.add("registry_fingerprint_changed")
    if (plan.planner_policy_id, plan.planner_policy_version, plan.planner_limits) != (
        planner_policy_id,
        planner_policy_version,
        {
            "max_nodes": max_nodes,
            "max_depth": max_depth,
            "max_diagnostics": min(max_diagnostics, MAX_DIAGNOSTICS),
        },
    ):
        reasons.add("planner_policy_changed")
    old_snapshots = {(item.session_id, item.snapshot_id, item.dataset_hash) for item in plan.planning_request.snapshots}
    new_snapshots = {(item.session_id, item.snapshot_id, item.dataset_hash) for item in request.snapshots}
    if old_snapshots != new_snapshots:
        reasons.add("snapshot_identity_changed")
    old_capabilities = {
        (
            item.capability_id,
            item.capability_version,
            item.capability_fingerprint,
            item.analysis_provider_id,
            item.analysis_provider_version,
            item.method_id,
            item.method_version,
            item.policy_id,
            item.policy_version,
        )
        for item in plan.nodes
    }
    new_capabilities = {
        (
            item.capability_id,
            item.capability_version,
            item.capability_fingerprint,
            item.analysis_provider_id,
            item.analysis_provider_version,
            item.method_id,
            item.method_version,
            item.policy_id,
            item.policy_version,
        )
        for item in current.nodes
    }
    if old_capabilities != new_capabilities:
        reasons.add("capability_provider_method_policy_changed")
    if [item.parameters for item in plan.nodes] != [item.parameters for item in current.nodes]:
        reasons.add("canonical_parameters_changed")
    if plan.edges != current.edges:
        reasons.add("dependencies_changed")
    if plan.outcome != current.outcome:
        reasons.add("outcome_changed")
    if plan.plan_id != current.plan_id and not reasons:
        reasons.add("semantic_plan_changed")
    return PlanCurrency(
        status="outdated" if reasons else "current",
        mismatch_reasons=tuple(sorted(reasons)),
        current_plan_id=current.plan_id,
    )


def _diagnostic(
    state: str,
    reason: str,
    path: str,
    detail: str,
    *,
    limitation: str | None = None,
    recovery: str | None = None,
    candidates: tuple[str, ...] = (),
) -> FeasibilityDiagnostic:
    bounded_candidates = tuple(sorted(candidates))[:MAX_DIAGNOSTICS]
    return FeasibilityDiagnostic(
        state=state,
        reason_code=reason,
        affected_path=path,
        detail=detail,
        limitation=limitation,
        recovery_input=recovery,
        candidate_capabilities=bounded_candidates,
        candidate_total=len(candidates),
        candidates_truncated=len(candidates) > len(bounded_candidates),
    )


def _aggregate_state(diagnostics: list[FeasibilityDiagnostic]):
    if not diagnostics:
        return "feasible"
    return min((item.state for item in diagnostics), key=lambda item: _OUTCOME_PRECEDENCE[item])


def _aggregate_outcome(diagnostics: list[FeasibilityDiagnostic]):
    if not diagnostics:
        return "ready"
    state = _aggregate_state(diagnostics)
    return "degraded" if state == "degraded" else state


def _canonical_value(
    contract: ParameterContract, value: Any, unit: str | None
) -> tuple[Any, str | None]:
    target_unit = contract.unit
    if contract.value_type == "string" and isinstance(value, str):
        if contract.canonicalization_id == "trim-uppercase":
            value = value.strip().upper()
        elif contract.canonicalization_id in {"identity", "trim"}:
            value = value.strip() if contract.canonicalization_id == "trim" else value
    if contract.value_type in {"integer", "number"}:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError("parameter must be numeric")
        conversions = {
            ("ms", "s"): 0.001,
            ("milliseconds", "s"): 0.001,
            ("seconds", "s"): 1.0,
            ("s", "s"): 1.0,
            ("m", "m"): 1.0,
            (None, target_unit): 1.0,
        }
        if unit != target_unit:
            key = (unit, target_unit)
            if key not in conversions:
                raise ValueError(f"incompatible unit: {unit!r} for {target_unit!r}")
            value = float(value) * conversions[key]
        value = int(value) if contract.value_type == "integer" and float(value).is_integer() else float(value)
    elif contract.value_type == "boolean" and not isinstance(value, bool):
        raise ValueError("parameter must be boolean")
    elif contract.value_type == "string" and not isinstance(value, str):
        raise ValueError("parameter must be text")
    elif contract.value_type == "string_list":
        if not isinstance(value, (tuple, list)) or not all(isinstance(item, str) for item in value):
            raise ValueError("parameter must be a text list")
        value = tuple(value)
    return value, target_unit


def _validate_bound_value(contract: ParameterContract, value: Any) -> None:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if contract.minimum is not None and value < contract.minimum:
            raise ValueError("parameter is below its minimum")
        if contract.maximum is not None and value > contract.maximum:
            raise ValueError("parameter is above its maximum")
    if contract.allowed_values and value not in contract.allowed_values:
        raise ValueError("parameter value is not allowed")
