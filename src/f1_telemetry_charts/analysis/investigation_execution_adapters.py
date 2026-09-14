"""Dataset-aware built-in adapters around the data-agnostic execution kernel."""

from __future__ import annotations

from collections.abc import Iterable

from f1_telemetry_charts.analysis.findings import AnalyticalResultRecord
from f1_telemetry_charts.analysis.practice import materialize_practice_results
from f1_telemetry_charts.analysis.publication import materialize_session_spine
from f1_telemetry_charts.analysis.qualifying import materialize_qualifying_results
from f1_telemetry_charts.data import SessionDataset

from .investigations.capabilities import built_in_capability_descriptors
from .investigations.execution_models import ProviderInvocation
from .investigations.execution_providers import (
    ExecutionProviderError,
    ExecutionProviderRegistry,
    ProviderCallable,
    RegisteredExecutionProvider,
)
from .investigations.planning_models import CapabilityDescriptor


def built_in_execution_provider_registry() -> ExecutionProviderRegistry:
    providers: list[RegisteredExecutionProvider] = []
    adapters = {
        "race-session-spine": _race_provider,
        "qualifying-result-provider": _qualifying_provider,
        "practice-result-provider": _practice_provider,
    }
    for descriptor in built_in_capability_descriptors():
        if (
            descriptor.result_type in {"position_change_interval", "race_classification"}
            and descriptor.capability_version == 1
        ):
            continue
        adapter = adapters.get(descriptor.analysis_provider_id)
        if adapter is not None:
            providers.append(_registered(descriptor, adapter))
    return ExecutionProviderRegistry(providers)


def _registered(
    descriptor: CapabilityDescriptor, adapter: ProviderCallable
) -> RegisteredExecutionProvider:
    return RegisteredExecutionProvider(
        capability_id=descriptor.capability_id,
        capability_version=descriptor.capability_version,
        analysis_provider_id=descriptor.analysis_provider_id,
        analysis_provider_version=descriptor.analysis_provider_version,
        method_id=descriptor.method_id,
        method_version=descriptor.method_version,
        policy_id=descriptor.policy_id,
        policy_version=descriptor.policy_version,
        result_type=descriptor.result_type,
        result_schema_version=descriptor.result_schema_version,
        invoke=adapter,
    )


def _race_provider(invocation, raw_dataset, _dependencies):
    dataset = SessionDataset.model_validate(raw_dataset)
    return _select_exact(
        invocation, materialize_session_spine(invocation.session_id, dataset)
    )


def _qualifying_provider(invocation, raw_dataset, _dependencies):
    dataset = SessionDataset.model_validate(raw_dataset)
    return _select_exact(
        invocation, materialize_qualifying_results(invocation.session_id, dataset)
    )


def _practice_provider(invocation, raw_dataset, _dependencies):
    dataset = SessionDataset.model_validate(raw_dataset)
    return _select_exact(
        invocation, materialize_practice_results(invocation.session_id, dataset)
    )


def _select_exact(
    invocation: ProviderInvocation, results: Iterable[AnalyticalResultRecord]
) -> AnalyticalResultRecord:
    matches = [
        item
        for item in results
        if item.result_type == invocation.result_type
        and item.result_schema_version == invocation.result_schema_version
        and item.target_session_id == invocation.session_id
    ]
    if len(matches) != 1:
        raise ExecutionProviderError(
            f"provider returned {len(matches)} exact results; one was required"
        )
    return matches[0]
