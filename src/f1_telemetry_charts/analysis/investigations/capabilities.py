"""Deterministic analytical capability registry and built-in adapters."""

from __future__ import annotations

from collections.abc import Iterable

from f1_telemetry_charts.analysis.practice import (
    PRACTICE_COMPARISON_POLICY_ID,
    PRACTICE_COMPARISON_POLICY_VERSION,
    PRACTICE_RESULT_SCHEMA_VERSION,
    PRACTICE_RESULT_TYPES,
    PRACTICE_RUN_POLICY_ID,
    PRACTICE_RUN_POLICY_VERSION,
)
from f1_telemetry_charts.analysis.publication import SESSION_SPINE_TYPES
from f1_telemetry_charts.analysis.qualifying import (
    QUALIFYING_RESULT_SCHEMA_VERSION,
    QUALIFYING_RESULT_TYPES,
    QUALIFYING_TEMPORAL_POLICY_ID,
    QUALIFYING_TEMPORAL_POLICY_VERSION,
)
from f1_telemetry_charts.strategy import STRATEGY_ANALYSIS_SCHEMA_VERSION

from .planning_models import (
    CapabilityDescriptor,
    CapabilityPage,
    DegradedMode,
    ParameterContract,
    SnapshotRequirement,
    capability_semantic_payload,
)
from .serialization import semantic_fingerprint


class CapabilityRegistryError(ValueError):
    pass


class AnalyticalCapabilityRegistry:
    """Immutable, order-independent registry of inert capability descriptors."""

    def __init__(
        self,
        descriptors: Iterable[CapabilityDescriptor],
        *,
        enabled_extension_ids: Iterable[str] = (),
    ):
        values = tuple(descriptors)
        enabled = frozenset(enabled_extension_ids)
        by_key: dict[tuple[str, int], CapabilityDescriptor] = {}
        for descriptor in values:
            key = (descriptor.capability_id, descriptor.capability_version)
            prior = by_key.get(key)
            if prior is not None:
                if prior.semantic_fingerprint != descriptor.semantic_fingerprint:
                    raise CapabilityRegistryError(
                        "semantic descriptor mutation reused a capability ID/version"
                    )
                raise CapabilityRegistryError("duplicate capability ID/version")
            by_key[key] = descriptor
        unknown_enabled = enabled - {
            item.capability_id for item in values if item.source == "extension"
        }
        if unknown_enabled:
            raise CapabilityRegistryError(
                f"unknown extension capability: {', '.join(sorted(unknown_enabled))}"
            )
        defaults: set[tuple[str, int, str]] = set()
        for descriptor in values:
            if not descriptor.built_in_default:
                continue
            for session_type in descriptor.supported_session_types:
                key = (descriptor.result_type, descriptor.result_schema_version, session_type)
                if key in defaults:
                    raise CapabilityRegistryError(
                        "duplicate built-in default for semantic result and scope"
                    )
                defaults.add(key)
        self._descriptors = tuple(
            sorted(values, key=lambda item: (item.capability_id, item.capability_version))
        )
        self._by_key = by_key
        self.enabled_extension_ids = enabled
        self.fingerprint = semantic_fingerprint(
            {
                "schema_version": 1,
                "descriptors": [
                    capability_semantic_payload(item) for item in self._descriptors
                ],
                "enabled_extension_ids": sorted(enabled),
            }
        )

    def get(self, capability_id: str, capability_version: int) -> CapabilityDescriptor:
        try:
            return self._by_key[(capability_id, capability_version)]
        except KeyError as exc:
            raise CapabilityRegistryError("unknown capability ID/version") from exc

    @property
    def descriptors(self) -> tuple[CapabilityDescriptor, ...]:
        return self._descriptors

    def candidates(
        self, result_type: str, result_schema_version: int, session_type: str
    ) -> tuple[CapabilityDescriptor, ...]:
        return tuple(
            item
            for item in self._descriptors
            if item.result_type == result_type
            and item.result_schema_version == result_schema_version
            and session_type in item.supported_session_types
            and (
                item.source == "built_in"
                or item.capability_id in self.enabled_extension_ids
            )
        )

    def page(self, *, cursor: str | None = None, limit: int = 50) -> CapabilityPage:
        if limit < 1 or limit > 200:
            raise ValueError("capability page limit must be between 1 and 200")
        values = [item for item in self._descriptors if cursor is None or _cursor(item) > cursor]
        page = values[:limit]
        return CapabilityPage(
            items=tuple(page),
            next_cursor=_cursor(page[-1]) if len(values) > limit else None,
            registry_fingerprint=self.fingerprint,
        )


def built_in_capability_registry() -> AnalyticalCapabilityRegistry:
    return AnalyticalCapabilityRegistry(built_in_capability_descriptors())


def built_in_capability_descriptors() -> tuple[CapabilityDescriptor, ...]:
    descriptors: list[CapabilityDescriptor] = []
    for result_type in SESSION_SPINE_TYPES:
        measurement = {
            "grid_to_finish_movement": "derived",
            "neutralisation_periods": "measured",
            "pit_stop_sequence": "measured",
            "position_change_interval": "measured",
            "race_classification": "derived",
            "retirement_status": "measured",
        }[result_type]
        descriptors.append(
            _descriptor(
                result_type,
                session_type="race",
                provider="race-session-spine",
                method="recorded-race-chronology",
                policy="race-publication-session-spine",
                measurement=measurement,
                fields=("laps", "drivers"),
                recipes=("driver_battle",) if result_type == "position_change_interval" else (),
                capability_version=(
                    2
                    if result_type in {"position_change_interval", "race_classification"}
                    else 1
                ),
            )
        )
        if result_type in {"position_change_interval", "race_classification"}:
            descriptors.append(
                _descriptor(
                    result_type,
                    session_type="race",
                    provider="race-session-spine",
                    method="recorded-race-chronology",
                    policy="race-publication-session-spine",
                    measurement=(
                        "derived" if result_type == "position_change_interval" else "measured"
                    ),
                    fields=("laps", "drivers"),
                    recipes=("driver_battle",)
                    if result_type == "position_change_interval"
                    else (),
                    capability_version=1,
                    built_in_default=False,
                )
            )
    race_strategy = (
        "strategy_timeline",
        "stint_pace",
        "observed_pace_evolution",
        "observed_sector_time_evolution",
        "unrestricted_descriptive_distribution",
        "descriptive_within_driver_difference",
        "matched_driver_descriptive_difference",
        "measured_gap_change",
        "derived_cumulative_pace_delta",
        "measured_pit_cycle_comparison",
        "driver_battle",
    )
    for result_type in race_strategy:
        parameters: tuple[ParameterContract, ...] = ()
        if result_type in {
            "matched_driver_descriptive_difference",
            "measured_gap_change",
            "derived_cumulative_pace_delta",
            "driver_battle",
        }:
            parameters = (_driver_comparator_parameter(),)
        descriptors.append(
            _descriptor(
                result_type,
                session_type="race",
                provider="strategy-analysis-service",
                provider_version=STRATEGY_ANALYSIS_SCHEMA_VERSION,
                method="shared-retrospective-strategy",
                policy="strategy-exclusion-policy",
                measurement="derived",
                fields=("laps",),
                parameters=parameters,
                limitations=("Retrospective recorded-data analysis; no strategy intent or counterfactual inference.",),
            )
        )
    for result_type in QUALIFYING_RESULT_TYPES:
        method = (
            QUALIFYING_TEMPORAL_POLICY_ID
            if result_type == "qualifying_temporal_evolution"
            else "qualifying-recorded-result-materialization"
        )
        method_version = (
            QUALIFYING_TEMPORAL_POLICY_VERSION
            if result_type == "qualifying_temporal_evolution"
            else 1
        )
        fields = ["laps", "drivers", "qualifying_segments"]
        if result_type == "qualifying_conditions":
            fields.append("weather")
        if result_type == "qualifying_interruptions":
            fields.append("session_status")
        descriptors.append(
            _descriptor(
                result_type,
                session_type="qualifying",
                provider="qualifying-result-provider",
                provider_version=QUALIFYING_RESULT_SCHEMA_VERSION,
                method=method,
                method_version=method_version,
                policy="standard-qualifying-only",
                measurement={
                    "qualifying_segment_classification": "measured",
                    "qualifying_attempt_progression": "derived",
                    "qualifying_margin_comparison": "derived",
                    "qualifying_sector_contribution": "derived",
                    "qualifying_temporal_evolution": "descriptive",
                    "qualifying_interruptions": "measured",
                    "qualifying_traffic_context": "descriptive",
                    "qualifying_deleted_laps": "derived",
                    "qualifying_conditions": "measured",
                }[result_type],
                fields=tuple(fields),
                limitations=("Standard Qualifying only; Sprint formats remain unsupported.",),
            )
        )
    for result_type in PRACTICE_RESULT_TYPES:
        fields = ["laps", "drivers"]
        if result_type == "practice_conditions":
            fields.append("weather")
        if result_type == "practice_interruptions":
            fields.append("session_status")
        if result_type == "practice_traffic_context":
            fields.append("timing")
        descriptors.append(
            _descriptor(
                result_type,
                session_type="practice",
                provider="practice-result-provider",
                provider_version=PRACTICE_RESULT_SCHEMA_VERSION,
                method=PRACTICE_COMPARISON_POLICY_ID,
                method_version=PRACTICE_COMPARISON_POLICY_VERSION,
                policy=PRACTICE_RUN_POLICY_ID,
                policy_version=PRACTICE_RUN_POLICY_VERSION,
                measurement={
                    "practice_classification": "measured",
                    "practice_run_chronology": "derived",
                    "practice_long_run_pace": "derived",
                    "practice_observed_pace_evolution": "derived",
                    "practice_long_run_comparison": "derived",
                    "practice_conditions": "measured",
                    "practice_interruptions": "measured",
                    "practice_traffic_context": "derived",
                }[result_type],
                fields=tuple(fields),
                limitations=(
                    "Fuel load, engine mode, setup, tyre preparation, and programme intent are unknown.",
                ),
                non_identifiable=(
                    "fuel_corrected_pace",
                    "setup_attribution",
                    "causal_degradation",
                    "programme_intent",
                ),
            )
        )
    return tuple(descriptors)


def _descriptor(
    result_type: str,
    *,
    session_type: str,
    provider: str,
    method: str,
    policy: str,
    measurement: str,
    fields: tuple[str, ...],
    capability_version: int = 1,
    built_in_default: bool = True,
    provider_version: int = 1,
    method_version: int = 1,
    policy_version: int = 1,
    parameters: tuple[ParameterContract, ...] = (),
    recipes: tuple[str, ...] = (),
    limitations: tuple[str, ...] = (),
    non_identifiable: tuple[str, ...] = (
        "causal_attribution",
        "counterfactual_strategy",
        "hidden_state_inference",
    ),
) -> CapabilityDescriptor:
    return CapabilityDescriptor(
        capability_id=f"builtin.{result_type}",
        capability_version=capability_version,
        source="built_in",
        analysis_provider_id=provider,
        analysis_provider_version=provider_version,
        method_id=method,
        method_version=method_version,
        policy_id=policy,
        policy_version=policy_version,
        result_type=result_type,
        result_schema_version=1,
        measurement_category=measurement,
        supported_session_types=(session_type,),
        subject_contract=("question_focal_subjects",),
        comparator_contract=("question_comparison_subjects",),
        scope_contract=("exact_question_session", "declared_interval"),
        parameters=parameters,
        snapshot_requirement=SnapshotRequirement(
            dataset_fields=fields,
            metadata_fields=("session",),
        ),
        dependencies=(),
        output_contract={"result_type": result_type, "result_schema_version": 1},
        degraded_modes=(),
        limitations=limitations,
        non_identifiable_claim_classes=non_identifiable,
        resource_expectation="medium",
        compatible_recipe_ids=recipes,
        built_in_default=built_in_default,
        display_name=result_type.replace("_", " ").title(),
    )


def _driver_comparator_parameter() -> ParameterContract:
    return ParameterContract(
        name="comparator_driver",
        value_type="string",
        unit=None,
        canonicalization_id="trim-uppercase",
        canonicalization_version=1,
        default_class="none",
    )


def _cursor(item: CapabilityDescriptor) -> str:
    return f"{item.capability_id}@{item.capability_version:010d}"
