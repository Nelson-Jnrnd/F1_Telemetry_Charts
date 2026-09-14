"""Exact-version trusted provider adapters for Investigation execution."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass

from f1_telemetry_charts.analysis.findings import AnalyticalResultRecord
from .execution_models import ProviderInvocation
from .planning_models import CapabilityDescriptor


ProviderCallable = Callable[
    [ProviderInvocation, object, tuple[AnalyticalResultRecord, ...]],
    AnalyticalResultRecord,
]


class ExecutionProviderError(ValueError):
    pass


@dataclass(frozen=True)
class RegisteredExecutionProvider:
    capability_id: str
    capability_version: int
    analysis_provider_id: str
    analysis_provider_version: int
    method_id: str
    method_version: int
    policy_id: str
    policy_version: int
    result_type: str
    result_schema_version: int
    invoke: ProviderCallable
    deterministic_reuse: bool = True
    cancellation_checkpoints: bool = False

    @property
    def identity(self) -> tuple[object, ...]:
        return (
            self.capability_id,
            self.capability_version,
            self.analysis_provider_id,
            self.analysis_provider_version,
            self.method_id,
            self.method_version,
            self.policy_id,
            self.policy_version,
            self.result_type,
            self.result_schema_version,
        )


class ExecutionProviderRegistry:
    """Allow-list of trusted callables resolved by complete Plan identity."""

    def __init__(self, providers: Iterable[RegisteredExecutionProvider] = ()):
        self._providers: dict[tuple[object, ...], RegisteredExecutionProvider] = {}
        for provider in providers:
            if provider.identity in self._providers:
                raise ExecutionProviderError("duplicate execution provider identity")
            self._providers[provider.identity] = provider

    def resolve(self, descriptor: CapabilityDescriptor) -> RegisteredExecutionProvider:
        key = (
            descriptor.capability_id,
            descriptor.capability_version,
            descriptor.analysis_provider_id,
            descriptor.analysis_provider_version,
            descriptor.method_id,
            descriptor.method_version,
            descriptor.policy_id,
            descriptor.policy_version,
            descriptor.result_type,
            descriptor.result_schema_version,
        )
        try:
            return self._providers[key]
        except KeyError as exc:
            raise ExecutionProviderError(
                "exact capability/provider/method/policy/result implementation is unavailable"
            ) from exc
