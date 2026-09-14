"""Strict inert contracts for deterministic Investigation execution."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from f1_telemetry_charts.analysis.findings import AnalyticalResultRecord

from .planning_models import CanonicalParameterBinding
from .serialization import semantic_fingerprint


EXECUTION_CONTRACT_VERSION = 1
EXECUTION_POLICY_ID = "investigation-execution-policy"
EXECUTION_POLICY_VERSION = 1
RUN_SCHEMA_VERSION = 1
ATTEMPT_SCHEMA_VERSION = 1
RESULT_ENVELOPE_SCHEMA_VERSION = 1
LEASE_SCHEMA_VERSION = 1
MAX_RUN_TASKS = 32
MAX_RUN_PAGE = 100
MAX_CLEANUP_KEYS = 100

ExecutionMode = Literal["normal", "historical_replay"]
RunLifecycle = Literal[
    "queued",
    "running",
    "cancelling",
    "succeeded",
    "partially_succeeded",
    "failed",
    "cancelled",
]
TaskRunState = Literal[
    "pending",
    "ready",
    "waiting_for_result",
    "running",
    "reused",
    "succeeded",
    "failed",
    "blocked",
    "cancelled",
]
AttemptOutcome = Literal["succeeded", "failed", "interrupted"]
ResultCurrencyStatus = Literal["current", "outdated", "missing", "invalid"]


class ExecutionModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class AdmissionDiagnostic(ExecutionModel):
    code: str = Field(pattern=r"^[a-z][a-z0-9_.-]{0,99}$")
    detail: str = Field(min_length=1, max_length=2_000)
    affected_identity: str | None = Field(default=None, max_length=500)


class HistoricalReplayConfirmation(ExecutionModel):
    confirmed_by: str = Field(min_length=1, max_length=200)
    confirmed_at: AwareDatetime
    reason: str = Field(min_length=1, max_length=2_000)
    outdated_reasons: tuple[str, ...] = Field(min_length=1)


class ProviderInvocation(ExecutionModel):
    schema_version: Literal[1] = EXECUTION_CONTRACT_VERSION
    execution_contract_version: Literal[1] = EXECUTION_CONTRACT_VERSION
    application_build_id: str = Field(min_length=1, max_length=200)
    analysis_id: str = Field(min_length=1, max_length=200)
    plan_id: str = Field(pattern=r"^plan-[0-9a-f]{64}$")
    plan_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    task_id: str = Field(pattern=r"^task-[0-9a-f]{64}$")
    task_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    capability_id: str
    capability_version: int = Field(ge=1)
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
    dataset_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    parameters: tuple[CanonicalParameterBinding, ...]
    dependency_result_ids: tuple[str, ...] = ()
    dependency_result_fingerprints: tuple[str, ...] = ()

    @model_validator(mode="after")
    def validate_dependencies(self) -> "ProviderInvocation":
        if len(self.dependency_result_ids) != len(self.dependency_result_fingerprints):
            raise ValueError("dependency result identities are incomplete")
        return self


class TaskResultEnvelope(ExecutionModel):
    schema_version: Literal[1] = RESULT_ENVELOPE_SCHEMA_VERSION
    reuse_key: str = Field(pattern=r"^[0-9a-f]{64}$")
    analysis_id: str
    task_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    execution_contract_version: Literal[1] = EXECUTION_CONTRACT_VERSION
    capability_id: str
    capability_version: int = Field(ge=1)
    analysis_provider_id: str
    analysis_provider_version: int = Field(ge=1)
    method_id: str
    method_version: int = Field(ge=1)
    policy_id: str
    policy_version: int = Field(ge=1)
    result_type: str
    result_schema_version: int = Field(ge=1)
    session_id: str
    snapshot_id: str
    dataset_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    parameters: tuple[CanonicalParameterBinding, ...]
    dependency_result_fingerprints: tuple[str, ...] = ()
    result_id: str
    result_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    result: AnalyticalResultRecord
    envelope_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")

    @model_validator(mode="after")
    def validate_identity(self) -> "TaskResultEnvelope":
        if (
            self.result_id != self.result.result_id
            or self.result_fingerprint != self.result.result_fingerprint
            or self.result_type != self.result.result_type
            or self.result_schema_version != self.result.result_schema_version
            or self.session_id != self.result.target_session_id
        ):
            raise ValueError("result envelope identity does not match its result")
        if self.envelope_fingerprint != semantic_fingerprint(
            result_envelope_payload(self)
        ):
            raise ValueError("result envelope fingerprint is invalid")
        return self


class TaskAttemptRecord(ExecutionModel):
    schema_version: Literal[1] = ATTEMPT_SCHEMA_VERSION
    attempt_id: str = Field(pattern=r"^attempt_[0-9a-f]{32}$")
    run_id: str = Field(pattern=r"^run_[0-9a-f]{32}$")
    task_id: str = Field(pattern=r"^task-[0-9a-f]{64}$")
    invocation: ProviderInvocation
    started_at: AwareDatetime
    completed_at: AwareDatetime
    outcome: AttemptOutcome
    result_id: str | None = None
    result_fingerprint: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    failure_code: str | None = Field(default=None, max_length=100)
    failure_detail: str | None = Field(default=None, max_length=2_000)
    attempt_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")

    @model_validator(mode="after")
    def validate_attempt(self) -> "TaskAttemptRecord":
        if self.completed_at < self.started_at:
            raise ValueError("attempt completion precedes its start")
        if self.outcome == "succeeded":
            if not self.result_id or not self.result_fingerprint or self.failure_code:
                raise ValueError("successful attempts require only result identity")
        elif not self.failure_code or self.result_id or self.result_fingerprint:
            raise ValueError("failed attempts require only failure identity")
        if self.attempt_fingerprint != semantic_fingerprint(attempt_payload(self)):
            raise ValueError("attempt fingerprint is invalid")
        return self


class RunTaskRecord(ExecutionModel):
    task_id: str = Field(pattern=r"^task-[0-9a-f]{64}$")
    state: TaskRunState = "pending"
    reuse_key: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    attempt_id: str | None = Field(default=None, pattern=r"^attempt_[0-9a-f]{32}$")
    result_id: str | None = None
    result_fingerprint: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    blocked_by_task_ids: tuple[str, ...] = ()
    failure_code: str | None = Field(default=None, max_length=100)
    analytical_status: str | None = Field(default=None, max_length=100)
    limitations: tuple[str, ...] = ()

    @model_validator(mode="after")
    def validate_state(self) -> "RunTaskRecord":
        if self.state in {"reused", "succeeded"} and not (
            self.reuse_key and self.result_id and self.result_fingerprint
        ):
            raise ValueError("successful task states require exact result identity")
        if self.state == "blocked" and not self.blocked_by_task_ids:
            raise ValueError("blocked tasks require failed dependency identities")
        if self.state == "failed" and not self.failure_code:
            raise ValueError("failed tasks require a failure code")
        return self


class CancellationAudit(ExecutionModel):
    requested_by: str = Field(min_length=1, max_length=200)
    requested_at: AwareDatetime
    reason: str = Field(min_length=1, max_length=2_000)


class InvestigationRun(ExecutionModel):
    schema_version: Literal[1] = RUN_SCHEMA_VERSION
    run_id: str = Field(pattern=r"^run_[0-9a-f]{32}$")
    analysis_id: str
    investigation_id: str = Field(pattern=r"^inv_[0-9a-f]{32}$")
    question_revision_id: str = Field(pattern=r"^qrev_[0-9a-f]{32}$")
    plan_id: str = Field(pattern=r"^plan-[0-9a-f]{64}$")
    plan_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    mode: ExecutionMode
    historical_replay: HistoricalReplayConfirmation | None = None
    force_recompute: bool = False
    request_token: str | None = Field(default=None, min_length=1, max_length=200)
    execution_policy_id: Literal["investigation-execution-policy"] = EXECUTION_POLICY_ID
    execution_policy_version: Literal[1] = EXECUTION_POLICY_VERSION
    lifecycle: RunLifecycle
    tasks: tuple[RunTaskRecord, ...] = Field(max_length=MAX_RUN_TASKS)
    retry_of_run_id: str | None = Field(default=None, pattern=r"^run_[0-9a-f]{32}$")
    retry_reason: str | None = Field(default=None, max_length=2_000)
    cancellation: CancellationAudit | None = None
    retained_goal_result_ids: tuple[str, ...] = ()
    created_at: AwareDatetime
    updated_at: AwareDatetime
    terminal_at: AwareDatetime | None = None
    record_revision: int = Field(ge=1)
    record_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    terminal_fingerprint: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")

    @model_validator(mode="after")
    def validate_run(self) -> "InvestigationRun":
        terminal = self.lifecycle in {
            "succeeded", "partially_succeeded", "failed", "cancelled"
        }
        if terminal != (self.terminal_at is not None and self.terminal_fingerprint is not None):
            raise ValueError("terminal metadata does not match Run lifecycle")
        if self.mode == "historical_replay" and self.historical_replay is None:
            raise ValueError("historical replay requires explicit confirmation")
        if self.mode == "normal" and self.historical_replay is not None:
            raise ValueError("normal execution cannot carry replay confirmation")
        if (self.retry_of_run_id is None) != (self.retry_reason is None):
            raise ValueError("retry lineage and reason must be recorded together")
        if self.lifecycle == "cancelling" and self.cancellation is None:
            raise ValueError("cancelling Runs require cancellation audit")
        if self.record_fingerprint != semantic_fingerprint(run_record_payload(self)):
            raise ValueError("Run record fingerprint is invalid")
        if terminal and self.terminal_fingerprint != semantic_fingerprint(
            run_terminal_payload(self)
        ):
            raise ValueError("terminal Run fingerprint is invalid")
        return self


class SingleFlightLease(ExecutionModel):
    schema_version: Literal[1] = LEASE_SCHEMA_VERSION
    reuse_key: str = Field(pattern=r"^[0-9a-f]{64}$")
    owner_run_id: str = Field(pattern=r"^run_[0-9a-f]{32}$")
    owner_task_id: str = Field(pattern=r"^task-[0-9a-f]{64}$")
    owner_attempt_id: str = Field(pattern=r"^attempt_[0-9a-f]{32}$")
    acquired_at: AwareDatetime
    lease_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")

    @model_validator(mode="after")
    def validate_lease(self) -> "SingleFlightLease":
        if self.lease_fingerprint != semantic_fingerprint(lease_payload(self)):
            raise ValueError("lease fingerprint is invalid")
        return self


class ResultCurrency(ExecutionModel):
    status: ResultCurrencyStatus
    mismatch_reasons: tuple[str, ...] = ()


class RunPage(ExecutionModel):
    items: tuple[InvestigationRun, ...]
    next_cursor: str | None = None


class CleanupPreview(ExecutionModel):
    preview_id: str = Field(pattern=r"^cleanup_[0-9a-f]{32}$")
    unreferenced_reuse_keys: tuple[str, ...] = Field(max_length=MAX_CLEANUP_KEYS)
    total_unreferenced: int = Field(ge=0)
    truncated: bool
    preview_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")

    @model_validator(mode="after")
    def validate_preview(self) -> "CleanupPreview":
        if self.preview_fingerprint != semantic_fingerprint(cleanup_preview_payload(self)):
            raise ValueError("cleanup preview fingerprint is invalid")
        return self


def result_reuse_key(invocation: ProviderInvocation) -> str:
    payload = invocation.model_dump(mode="json")
    for field in (
        "application_build_id",
        "analysis_id",
        "plan_id",
        "plan_fingerprint",
        "task_id",
        "dependency_result_ids",
    ):
        payload.pop(field, None)
    payload["parameters"] = sorted(payload["parameters"], key=lambda item: item["name"])
    return semantic_fingerprint(payload)


def result_envelope_payload(value: TaskResultEnvelope | dict[str, Any]) -> dict[str, Any]:
    payload = value.model_dump(mode="json") if isinstance(value, BaseModel) else dict(value)
    payload.pop("envelope_fingerprint", None)
    return payload


def attempt_payload(value: TaskAttemptRecord | dict[str, Any]) -> dict[str, Any]:
    payload = value.model_dump(mode="json") if isinstance(value, BaseModel) else dict(value)
    payload.pop("attempt_fingerprint", None)
    return payload


def run_record_payload(value: InvestigationRun | dict[str, Any]) -> dict[str, Any]:
    payload = value.model_dump(mode="json") if isinstance(value, BaseModel) else dict(value)
    payload.pop("record_fingerprint", None)
    payload.pop("terminal_fingerprint", None)
    return payload


def run_terminal_payload(value: InvestigationRun | dict[str, Any]) -> dict[str, Any]:
    payload = run_record_payload(value)
    payload.pop("record_revision", None)
    payload.pop("updated_at", None)
    return payload


def lease_payload(value: SingleFlightLease | dict[str, Any]) -> dict[str, Any]:
    payload = value.model_dump(mode="json") if isinstance(value, BaseModel) else dict(value)
    payload.pop("lease_fingerprint", None)
    return payload


def cleanup_preview_payload(value: CleanupPreview | dict[str, Any]) -> dict[str, Any]:
    payload = value.model_dump(mode="json") if isinstance(value, BaseModel) else dict(value)
    payload.pop("preview_id", None)
    payload.pop("preview_fingerprint", None)
    return payload
