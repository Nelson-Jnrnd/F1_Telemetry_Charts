from __future__ import annotations

import copy
import locale
import unittest

from pydantic import ValidationError

from f1_telemetry_charts.analysis.investigations import (
    AnalyticalCapabilityRegistry,
    AnalyticalChoiceConfirmation,
    CapabilityDescriptor,
    CapabilityRegistryError,
    CoveragePredicate,
    DegradedMode,
    DependencyGoalContract,
    DeterministicPlanner,
    ParameterContract,
    ParameterInput,
    PlanningGoal,
    PlanningIntegrityError,
    PlanningRequest,
    SnapshotMetadata,
    SnapshotRequirement,
    built_in_capability_descriptors,
    compare_plan_currency,
)
from f1_telemetry_charts.analysis.investigations.serialization import semantic_fingerprint


class CapabilityRegistryTests(unittest.TestCase):
    def test_builtin_adapters_cover_existing_race_qualifying_and_practice_contracts(self) -> None:
        from f1_telemetry_charts.analysis.practice import PRACTICE_RESULT_TYPES
        from f1_telemetry_charts.analysis.publication import SESSION_SPINE_TYPES
        from f1_telemetry_charts.analysis.qualifying import QUALIFYING_RESULT_TYPES

        descriptors = built_in_capability_descriptors()
        result_types = {item.result_type for item in descriptors}
        self.assertTrue(set(SESSION_SPINE_TYPES).issubset(result_types))
        self.assertTrue(set(QUALIFYING_RESULT_TYPES).issubset(result_types))
        self.assertTrue(set(PRACTICE_RESULT_TYPES).issubset(result_types))
        self.assertEqual(
            {item.source for item in descriptors}, {"built_in"}
        )
        self.assertFalse(
            any(
                forbidden in item.model_dump(mode="json")
                for item in descriptors
                for forbidden in ("prompt", "model_name", "callable", "import_path")
            )
        )

    def test_descriptor_is_strict_and_semantic_display_split_is_deterministic(self) -> None:
        descriptor = _descriptor()
        with self.assertRaises(ValidationError):
            CapabilityDescriptor.model_validate(
                {**descriptor.model_dump(mode="python"), "callable": "os.system"}
            )
        display = descriptor.model_copy(
            update={"display_name": "Changed copy", "description": "Presentation only"}
        )
        semantic = descriptor.model_copy(update={"method_version": 2})
        self.assertEqual(descriptor.semantic_fingerprint, display.semantic_fingerprint)
        self.assertNotEqual(descriptor.semantic_fingerprint, semantic.semantic_fingerprint)

    def test_registry_rejects_duplicates_mutation_and_duplicate_defaults(self) -> None:
        descriptor = _descriptor()
        with self.assertRaises(CapabilityRegistryError):
            AnalyticalCapabilityRegistry((descriptor, descriptor))
        with self.assertRaises(CapabilityRegistryError):
            AnalyticalCapabilityRegistry(
                (descriptor, descriptor.model_copy(update={"method_version": 2}))
            )
        with self.assertRaises(CapabilityRegistryError):
            AnalyticalCapabilityRegistry(
                (
                    descriptor,
                    descriptor.model_copy(
                        update={"capability_id": "builtin.second", "capability_version": 1}
                    ),
                )
            )

    def test_registration_order_locale_and_pagination_do_not_change_identity(self) -> None:
        first = _descriptor()
        second = _descriptor(
            capability_id="builtin.beta", result_type="beta_result", built_in_default=True
        )
        left = AnalyticalCapabilityRegistry((first, second))
        right = AnalyticalCapabilityRegistry((second, first))
        self.assertEqual(left.fingerprint, right.fingerprint)
        old = locale.setlocale(locale.LC_ALL)
        try:
            locale.setlocale(locale.LC_ALL, "C")
            self.assertEqual(left.fingerprint, AnalyticalCapabilityRegistry((second, first)).fingerprint)
        finally:
            locale.setlocale(locale.LC_ALL, old)
        page = left.page(limit=1)
        self.assertIsNotNone(page.next_cursor)
        self.assertEqual(len(left.page(cursor=page.next_cursor, limit=1).items), 1)

    def test_extension_is_opt_in_non_default_and_requires_pin(self) -> None:
        built_in = _descriptor()
        extension = _descriptor(
            capability_id="extension.alpha",
            source="extension",
            built_in_default=False,
            method_id="alternative",
        )
        disabled = AnalyticalCapabilityRegistry((extension, built_in))
        request = _request()
        self.assertEqual(DeterministicPlanner(disabled).create_plan(request).nodes[0].capability_id, built_in.capability_id)
        enabled = AnalyticalCapabilityRegistry(
            (extension, built_in), enabled_extension_ids=(extension.capability_id,)
        )
        enabled_request = request.model_copy(
            update={"enabled_extension_ids": (extension.capability_id,)}
        )
        self.assertEqual(DeterministicPlanner(enabled).create_plan(enabled_request).nodes[0].capability_id, built_in.capability_id)
        pinned_goal = enabled_request.goals[0].model_copy(
            update={
                "pinned_capability_id": extension.capability_id,
                "pinned_capability_version": extension.capability_version,
            }
        )
        pinned = enabled_request.model_copy(update={"goals": (pinned_goal,)})
        self.assertEqual(DeterministicPlanner(enabled).create_plan(pinned).nodes[0].capability_id, extension.capability_id)

    def test_unresolved_builtin_alternatives_are_ambiguous_not_order_selected(self) -> None:
        first = _descriptor(capability_id="builtin.first", built_in_default=False)
        second = _descriptor(
            capability_id="builtin.second",
            built_in_default=False,
            method_id="second-method",
        )
        outcomes = []
        for values in ((first, second), (second, first)):
            plan = DeterministicPlanner(
                AnalyticalCapabilityRegistry(values)
            ).create_plan(_request())
            outcomes.append(plan)
        self.assertEqual([item.outcome for item in outcomes], ["needs_input", "needs_input"])
        self.assertEqual(outcomes[0].diagnostics, outcomes[1].diagnostics)
        self.assertEqual(outcomes[0].diagnostics[0].reason_code, "ambiguous_capability")


class DeterministicPlannerTests(unittest.TestCase):
    def test_free_text_has_no_bridge_and_every_valid_attempt_is_immutable(self) -> None:
        plan = DeterministicPlanner(AnalyticalCapabilityRegistry((_descriptor(),))).create_plan(
            _request(goals=())
        )
        self.assertEqual(plan.outcome, "needs_input")
        self.assertFalse(plan.executable)
        self.assertEqual(plan.diagnostics[0].reason_code, "missing_goal")
        with self.assertRaises(ValidationError):
            plan.outcome = "ready"

    def test_catalogue_goal_requires_confirmation(self) -> None:
        with self.assertRaises(ValidationError):
            PlanningGoal(
                goal_id="goal",
                result_type="test_result",
                result_schema_version=1,
                session_id="session",
                origin="catalogue_mapping",
                catalogue_template_id="template",
                catalogue_template_version="1",
            )
        confirmed = PlanningGoal(
            goal_id="goal",
            result_type="test_result",
            result_schema_version=1,
            session_id="session",
            origin="catalogue_mapping",
            catalogue_template_id="template",
            catalogue_template_version="1",
            catalogue_confirmed=True,
            catalogue_confirmation_id="selection-confirmation",
        )
        plan = DeterministicPlanner(
            AnalyticalCapabilityRegistry((_descriptor(),))
        ).create_plan(_request(goals=(confirmed,)))
        self.assertEqual(plan.outcome, "ready")

    def test_parameter_precedence_units_provenance_conflict_and_bounds(self) -> None:
        parameter = ParameterContract(
            name="window",
            value_type="number",
            unit="s",
            minimum=0,
            maximum=10,
            canonicalization_id="duration-seconds",
            canonicalization_version=1,
            default_class="safe_technical",
            default_value=1,
        )
        registry = AnalyticalCapabilityRegistry((_descriptor(parameters=(parameter,)),))
        one_second = ParameterInput(
            goal_id="goal",
            name="window",
            value=1000,
            unit="ms",
            origin="analyst_selection",
            confirmed=True,
            confirmation_id="confirm",
        )
        plan = DeterministicPlanner(registry).create_plan(
            _request(parameter_inputs=(one_second,))
        )
        binding = plan.nodes[0].parameters[0]
        self.assertEqual((binding.value, binding.unit, binding.origin), (1.0, "s", "analyst_selection"))
        conflicting = one_second.model_copy(update={"value": 2, "unit": "s"})
        blocked = DeterministicPlanner(registry).create_plan(
            _request(parameter_inputs=(one_second, conflicting))
        )
        self.assertEqual(blocked.outcome, "needs_input")
        self.assertIn("conflicting_parameter_binding", {item.reason_code for item in blocked.diagnostics})

    def test_analytical_default_requires_exact_confirmation(self) -> None:
        parameter = ParameterContract(
            name="interval",
            value_type="number",
            unit="s",
            canonicalization_id="duration-seconds",
            canonicalization_version=1,
            default_class="analytical_choice",
            default_value=5,
        )
        planner = DeterministicPlanner(
            AnalyticalCapabilityRegistry((_descriptor(parameters=(parameter,)),))
        )
        blocked = planner.create_plan(_request())
        self.assertEqual(blocked.outcome, "needs_input")
        fingerprint = semantic_fingerprint({"value": 5.0, "unit": "s"})
        confirmed = _request(
            confirmations=(
                AnalyticalChoiceConfirmation(
                    goal_id="goal",
                    parameter_name="interval",
                    value_fingerprint=fingerprint,
                    confirmation_id="confirmation",
                ),
            )
        )
        self.assertEqual(planner.create_plan(confirmed).outcome, "ready")

    def test_all_five_feasibility_states_and_stable_reason_codes(self) -> None:
        base = _descriptor()
        planner = DeterministicPlanner(AnalyticalCapabilityRegistry((base,)))
        self.assertEqual(planner.create_plan(_request()).nodes[0].feasibility.state, "feasible")
        no_goal = planner.create_plan(_request(goals=()))
        self.assertEqual(no_goal.outcome, "needs_input")
        missing = planner.create_plan(_request(dataset_fields=()))
        self.assertEqual(missing.outcome, "unavailable")
        self.assertIn("missing_dataset_field", {item.reason_code for item in missing.diagnostics})
        epistemic = planner.create_plan(_request(claim_class="causal_attribution"))
        self.assertEqual(epistemic.outcome, "not_identifiable")
        degraded_descriptor = base.model_copy(
            update={
                "degraded_modes": (
                    DegradedMode(
                        reason_code="test.missing_laps",
                        limitation="Lap coverage is partial.",
                        missing_fields=("laps",),
                    ),
                )
            }
        )
        degraded = DeterministicPlanner(
            AnalyticalCapabilityRegistry((degraded_descriptor,))
        ).create_plan(_request(dataset_fields=()))
        self.assertEqual(degraded.outcome, "degraded")

    def test_dependency_deduplication_order_cycles_and_bounds(self) -> None:
        dependency = _descriptor(
            capability_id="builtin.dependency",
            result_type="dependency_result",
        )
        parent = _descriptor(
            dependencies=(
                DependencyGoalContract(
                    result_type="dependency_result", result_schema_version=1
                ),
            )
        )
        registry = AnalyticalCapabilityRegistry((parent, dependency))
        goals = (
            _goal(goal_id="a"),
            _goal(goal_id="b"),
        )
        plan = DeterministicPlanner(registry).create_plan(_request(goals=goals))
        self.assertEqual(len(plan.nodes), 2)
        self.assertEqual(plan.edges[0][0], plan.nodes[0].task_id)
        self.assertEqual(plan.nodes[1].goal_ids, ("a", "b"))

        cyclic_dependency = dependency.model_copy(
            update={
                "dependencies": (
                    DependencyGoalContract(result_type="test_result", result_schema_version=1),
                )
            }
        )
        with self.assertRaises(PlanningIntegrityError):
            DeterministicPlanner(
                AnalyticalCapabilityRegistry((parent, cyclic_dependency))
            ).create_plan(_request())
        limited = DeterministicPlanner(registry, max_nodes=1).create_plan(_request())
        self.assertEqual(limited.outcome, "unavailable")
        self.assertIn("policy_limit_exceeded", {item.reason_code for item in limited.diagnostics})

    def test_exact_and_over_node_and_depth_policy_boundaries(self) -> None:
        def chain(size: int):
            values = []
            for index in range(size):
                dependencies = (
                    DependencyGoalContract(
                        result_type=f"chain_{index + 1}", result_schema_version=1
                    ),
                ) if index + 1 < size else ()
                values.append(
                    _descriptor(
                        capability_id=f"builtin.chain.{index}",
                        result_type=f"chain_{index}",
                        dependencies=dependencies,
                    )
                )
            return tuple(values)

        goal = (_goal(result_type="chain_0"),)
        depth_eight = DeterministicPlanner(
            AnalyticalCapabilityRegistry(chain(8)), max_nodes=32, max_depth=8
        ).create_plan(_request(goals=goal))
        self.assertEqual(depth_eight.outcome, "ready")
        depth_nine = DeterministicPlanner(
            AnalyticalCapabilityRegistry(chain(9)), max_nodes=32, max_depth=8
        ).create_plan(_request(goals=goal))
        self.assertEqual(depth_nine.outcome, "unavailable")
        nodes_32 = DeterministicPlanner(
            AnalyticalCapabilityRegistry(chain(32)), max_nodes=32, max_depth=40
        ).create_plan(_request(goals=goal))
        self.assertEqual(nodes_32.outcome, "ready")
        nodes_33 = DeterministicPlanner(
            AnalyticalCapabilityRegistry(chain(33)), max_nodes=32, max_depth=40
        ).create_plan(_request(goals=goal))
        self.assertEqual(nodes_33.outcome, "unavailable")
        self.assertEqual(len(nodes_33.nodes), 33)

    def test_plan_task_identity_repeatability_and_currency_matrix(self) -> None:
        registry = AnalyticalCapabilityRegistry((_descriptor(),))
        planner = DeterministicPlanner(registry)
        request = _request()
        first = planner.create_plan(request)
        second = planner.create_plan(copy.deepcopy(request))
        self.assertEqual(first, second)
        self.assertEqual(compare_plan_currency(first, request, registry).status, "current")
        changed = request.model_copy(update={"question_fingerprint": "9" * 64})
        currency = compare_plan_currency(first, changed, registry)
        self.assertEqual(currency.status, "outdated")
        self.assertIn("question_fingerprint_changed", currency.mismatch_reasons)
        semantic_registry = AnalyticalCapabilityRegistry(
            (_descriptor(method_version=2),)
        )
        currency = compare_plan_currency(first, request, semantic_registry)
        self.assertIn("registry_fingerprint_changed", currency.mismatch_reasons)

    def test_diagnostics_are_bounded_without_hiding_total(self) -> None:
        descriptors = tuple(
            _descriptor(
                capability_id=f"builtin.r{index}",
                result_type=f"result_{index}",
            )
            for index in range(105)
        )
        goals = tuple(
            _goal(goal_id=f"goal-{index}", result_type=f"missing_{index}")
            for index in range(105)
        )
        plan = DeterministicPlanner(AnalyticalCapabilityRegistry(descriptors)).create_plan(
            _request(goals=goals)
        )
        self.assertEqual(len(plan.diagnostics), 100)
        self.assertEqual(plan.diagnostic_total, 105)
        self.assertTrue(plan.diagnostics_truncated)


def _descriptor(
    *,
    capability_id: str = "builtin.test",
    result_type: str = "test_result",
    source: str = "built_in",
    built_in_default: bool = True,
    method_id: str = "test-method",
    method_version: int = 1,
    parameters: tuple[ParameterContract, ...] = (),
    dependencies: tuple[DependencyGoalContract, ...] = (),
) -> CapabilityDescriptor:
    return CapabilityDescriptor(
        capability_id=capability_id,
        capability_version=1,
        source=source,
        analysis_provider_id="test-provider",
        analysis_provider_version=1,
        method_id=method_id,
        method_version=method_version,
        policy_id="test-policy",
        policy_version=1,
        result_type=result_type,
        result_schema_version=1,
        measurement_category="derived",
        supported_session_types=("race",),
        subject_contract=("driver",),
        comparator_contract=("driver",),
        scope_contract=("session",),
        parameters=parameters,
        snapshot_requirement=SnapshotRequirement(
            dataset_fields=("laps",), metadata_fields=("session",)
        ),
        dependencies=dependencies,
        output_contract={"result_type": result_type, "schema_version": 1},
        degraded_modes=(),
        limitations=(),
        non_identifiable_claim_classes=("causal_attribution",),
        resource_expectation="small",
        built_in_default=built_in_default,
        display_name="Test",
    )


def _goal(
    *, goal_id: str = "goal", result_type: str = "test_result", claim_class: str | None = None
) -> PlanningGoal:
    return PlanningGoal(
        goal_id=goal_id,
        result_type=result_type,
        result_schema_version=1,
        session_id="session",
        origin="analyst_selection",
        claim_class=claim_class,
    )


def _request(
    *,
    goals: tuple[PlanningGoal, ...] | None = None,
    parameter_inputs: tuple[ParameterInput, ...] = (),
    confirmations: tuple[AnalyticalChoiceConfirmation, ...] = (),
    dataset_fields: tuple[str, ...] = ("laps",),
    claim_class: str | None = None,
) -> PlanningRequest:
    return PlanningRequest(
        analysis_id="analysis",
        investigation_id="inv_" + "1" * 32,
        question_revision_id="qrev_" + "2" * 32,
        question_fingerprint="3" * 64,
        goals=goals if goals is not None else (_goal(claim_class=claim_class),),
        parameter_inputs=parameter_inputs,
        analytical_choice_confirmations=confirmations,
        snapshots=(
            SnapshotMetadata(
                session_id="session",
                competitive_session_type="race",
                snapshot_id="snapshot",
                dataset_hash="4" * 64,
                dataset_fields=dataset_fields,
                metadata={"session": "R"},
                coverage={"laps": 10},
            ),
        ),
    )


if __name__ == "__main__":
    unittest.main()
