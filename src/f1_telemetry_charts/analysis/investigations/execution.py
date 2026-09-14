"""Deterministic sequential executor and result reuse service."""

from __future__ import annotations

import json
import threading
from collections.abc import Callable
from datetime import datetime, timezone
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from f1_telemetry_charts.analysis.findings import AnalyticalResultRecord
from .capabilities import AnalyticalCapabilityRegistry, built_in_capability_registry
from .execution_models import (
    EXECUTION_POLICY_ID,
    EXECUTION_POLICY_VERSION,
    AdmissionDiagnostic,
    CancellationAudit,
    CleanupPreview,
    HistoricalReplayConfirmation,
    InvestigationRun,
    ProviderInvocation,
    ResultCurrency,
    RunPage,
    RunTaskRecord,
    SingleFlightLease,
    TaskAttemptRecord,
    TaskResultEnvelope,
    attempt_payload,
    lease_payload,
    result_envelope_payload,
    result_reuse_key,
    run_record_payload,
    run_terminal_payload,
)
from .execution_persistence import (
    DeterminismViolationError,
    ExecutionStore,
    InvalidCacheEntryError,
)
from .execution_providers import (
    ExecutionProviderError,
    ExecutionProviderRegistry,
    RegisteredExecutionProvider,
)
from .models import Actor, AuthorityReference, MutationResult, MutationToken
from .persistence import (
    InvestigationConflictError,
    InvestigationError,
    InvestigationIntegrityError,
    InvestigationNotFoundError,
)
from .plan_persistence import PlanAuthorityResolver, PlanStore
from .planner import compare_plan_currency
from .planning_models import AnalysisPlan, AnalysisTaskNode
from .serialization import opaque_id, semantic_fingerprint
from .service import AuthorityResolver, InvestigationService


class ExecutionAdmissionError(InvestigationError):
    def __init__(self, diagnostics: tuple[AdmissionDiagnostic, ...]):
        self.diagnostics = diagnostics
        super().__init__("; ".join(item.detail for item in diagnostics))


_ACTIVE_PROVIDER_CALLS: set[tuple[str, str, str]] = set()
_ACTIVE_PROVIDER_CALLS_LOCK = threading.Lock()


class CompositeAuthorityResolver:
    """Resolve references through each additive authority store."""

    def __init__(self, resolvers: tuple[AuthorityResolver, ...]):
        self.resolvers = resolvers

    def validate_reference(self, reference: AuthorityReference, analysis_id: str) -> bool:
        return any(
            resolver.validate_reference(reference, analysis_id)
            for resolver in self.resolvers
        )

    def dependent_investigations(
        self, object_kind: str, object_id: str, analysis_id: str
    ) -> tuple[str, ...]:
        return tuple(
            sorted(
                {
                    investigation_id
                    for resolver in self.resolvers
                    for investigation_id in resolver.dependent_investigations(
                        object_kind, object_id, analysis_id
                    )
                }
            )
        )


class RunAuthorityResolver:
    def __init__(self, store: ExecutionStore):
        self.store = store

    def validate_reference(self, reference: AuthorityReference, analysis_id: str) -> bool:
        if reference.authority_kind != "run" or reference.relative_path is None:
            return False
        try:
            parts = Path(reference.relative_path).parts
            if len(parts) != 5 or parts[0] != "investigations" or parts[2] != "runs":
                return False
            run = self.store.load_run(parts[1], reference.record_id)
        except (InvestigationError, OSError):
            return False
        return (
            parts[3] == run.run_id
            and parts[4] == "run.json"
            and run.analysis_id == analysis_id
            and run.terminal_fingerprint == reference.semantic_fingerprint
            and str(run.schema_version) == reference.governing_version
            and run.question_revision_id == reference.question_revision_id
        )

    def dependent_investigations(
        self, object_kind: str, object_id: str, analysis_id: str
    ) -> tuple[str, ...]:
        return ()


class ExecutionService:
    def __init__(
        self,
        analysis_root: Path | str,
        *,
        capability_registry: AnalyticalCapabilityRegistry | None = None,
        provider_registry: ExecutionProviderRegistry | None = None,
        store: ExecutionStore | None = None,
        clock: Callable[[], datetime] | None = None,
        build_id: str | None = None,
    ):
        self.store = store or ExecutionStore(analysis_root)
        self.plan_store = PlanStore(self.store.root)
        self.capabilities = capability_registry or built_in_capability_registry()
        if provider_registry is None:
            from f1_telemetry_charts.analysis.investigation_execution_adapters import (
                built_in_execution_provider_registry,
            )

            provider_registry = built_in_execution_provider_registry()
        self.providers = provider_registry
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        self._build_id = build_id or _application_build_id()

    def start(
        self,
        investigation_id: str,
        plan_id: str,
        *,
        mode: str = "normal",
        historical_replay: HistoricalReplayConfirmation | None = None,
        force_recompute: bool = False,
        request_token: str | None = None,
        retry_of_run_id: str | None = None,
        retry_reason: str | None = None,
    ) -> InvestigationRun:
        plan = self.plan_store.load(investigation_id, plan_id)
        self._admit(plan, mode=mode, historical_replay=historical_replay)
        if retry_of_run_id is not None:
            prior = self.store.load_run(investigation_id, retry_of_run_id)
            if prior.lifecycle not in {"succeeded", "partially_succeeded", "failed", "cancelled"}:
                raise ExecutionAdmissionError((_diagnostic("retry_run_active", "Only a terminal Run may be retried", retry_of_run_id),))
            if prior.plan_id != plan.plan_id or not retry_reason:
                raise ExecutionAdmissionError((_diagnostic("retry_plan_mismatch", "Retry requires the same exact Plan and an explicit reason", plan_id),))
        elif retry_reason is not None:
            raise ExecutionAdmissionError((_diagnostic("retry_lineage_missing", "Retry reason requires a prior Run", plan_id),))
        now = self._clock()
        run_id = opaque_id("run")
        payload = {
            "run_id": run_id,
            "analysis_id": plan.analysis_id,
            "investigation_id": plan.investigation_id,
            "question_revision_id": plan.question_revision_id,
            "plan_id": plan.plan_id,
            "plan_fingerprint": plan.plan_fingerprint,
            "mode": mode,
            "historical_replay": historical_replay,
            "force_recompute": force_recompute,
            "request_token": request_token,
            "execution_policy_id": EXECUTION_POLICY_ID,
            "execution_policy_version": EXECUTION_POLICY_VERSION,
            "lifecycle": "queued",
            "tasks": tuple(RunTaskRecord(task_id=node.task_id) for node in plan.nodes),
            "retry_of_run_id": retry_of_run_id,
            "retry_reason": retry_reason,
            "created_at": now,
            "updated_at": now,
            "record_revision": 1,
        }
        run = _make_run(payload)
        created = self.store.create_run(run)
        if created.run_id != run_id:
            return created
        return self.continue_run(investigation_id, run_id)

    def continue_run(self, investigation_id: str, run_id: str) -> InvestigationRun:
        run = self.store.load_run(investigation_id, run_id)
        if run.lifecycle in {"succeeded", "partially_succeeded", "failed", "cancelled"}:
            return run
        plan = self.plan_store.load(investigation_id, run.plan_id)
        if run.lifecycle == "queued":
            run = self._update(run, lifecycle="running")
        while True:
            current = self.store.load_run(investigation_id, run_id)
            if current.lifecycle == "cancelling":
                return self._finalize_cancelled(current, plan)
            task_map = {item.task_id: item for item in current.tasks}
            progressed = False
            for node in plan.nodes:
                state = task_map[node.task_id]
                if state.state in {"reused", "succeeded", "failed", "blocked", "cancelled"}:
                    continue
                failed_dependencies = tuple(
                    dep for dep in node.dependency_task_ids
                    if task_map[dep].state in {"failed", "blocked", "cancelled"}
                )
                if failed_dependencies:
                    current = self._set_task(
                        current,
                        node.task_id,
                        RunTaskRecord(
                            task_id=node.task_id,
                            state="blocked",
                            blocked_by_task_ids=failed_dependencies,
                        ),
                    )
                    task_map = {item.task_id: item for item in current.tasks}
                    progressed = True
                    continue
                if any(task_map[dep].state not in {"reused", "succeeded"} for dep in node.dependency_task_ids):
                    continue
                current, completed = self._execute_task(current, plan, node)
                task_map = {item.task_id: item for item in current.tasks}
                progressed = progressed or completed
                if self.store.load_run(investigation_id, run_id).lifecycle == "cancelling":
                    break
            task_states = {item.state for item in current.tasks}
            if task_states.issubset({"reused", "succeeded", "failed", "blocked", "cancelled"}):
                return self._finalize(current, plan)
            if not progressed:
                return current

    def inspect(self, investigation_id: str, run_id: str) -> InvestigationRun:
        return self.store.load_run(investigation_id, run_id)

    def list(
        self, investigation_id: str, *, cursor: str | None = None, limit: int = 50
    ) -> RunPage:
        items, next_cursor = self.store.list_runs(investigation_id, cursor=cursor, limit=limit)
        return RunPage(items=items, next_cursor=next_cursor)

    def cancel(
        self, investigation_id: str, run_id: str, *, requested_by: str, reason: str
    ) -> InvestigationRun:
        run = self.store.load_run(investigation_id, run_id)
        if run.lifecycle in {"succeeded", "partially_succeeded", "failed", "cancelled"}:
            raise InvestigationConflictError("Terminal Runs cannot be cancelled")
        if run.lifecycle == "cancelling":
            return run
        return self._update(
            run,
            lifecycle="cancelling",
            cancellation=CancellationAudit(
                requested_by=requested_by,
                requested_at=self._clock(),
                reason=reason,
            ),
        )

    def retry(
        self, investigation_id: str, run_id: str, *, reason: str
    ) -> InvestigationRun:
        prior = self.store.load_run(investigation_id, run_id)
        return self.start(
            investigation_id,
            prior.plan_id,
            mode=prior.mode,
            historical_replay=prior.historical_replay,
            force_recompute=prior.force_recompute,
            retry_of_run_id=run_id,
            retry_reason=reason,
        )

    def recover(self, investigation_id: str, run_id: str) -> InvestigationRun:
        run = self.store.load_run(investigation_id, run_id)
        if run.lifecycle not in {"running", "cancelling"}:
            raise InvestigationConflictError("Only an interrupted active Run may be recovered")
        with _ACTIVE_PROVIDER_CALLS_LOCK:
            if any(
                root == str(self.store.root) and active_run_id == run_id
                for root, active_run_id, _task_id in _ACTIVE_PROVIDER_CALLS
            ):
                raise InvestigationConflictError(
                    "A local executor still owns this Run; recovery is unsafe"
                )
        plan = self.plan_store.load(investigation_id, run.plan_id)
        nodes = {item.task_id: item for item in plan.nodes}
        replacements: list[RunTaskRecord] = []
        for task in run.tasks:
            if task.reuse_key:
                try:
                    lease = self.store.load_lease(task.reuse_key)
                except InvestigationNotFoundError:
                    lease = None
                if lease is not None and lease.owner_run_id == run.run_id:
                    self.store.release_lease(
                        task.reuse_key,
                        owner_run_id=run.run_id,
                        owner_task_id=lease.owner_task_id,
                    )
            if task.state in {"running", "waiting_for_result", "ready", "pending"}:
                if task.state == "running" and task.attempt_id is not None:
                    node = nodes[task.task_id]
                    dependencies = tuple(
                        self.store.load_result(item.reuse_key)
                        for item in run.tasks
                        if item.task_id in node.dependency_task_ids
                        and item.reuse_key is not None
                        and item.state in {"reused", "succeeded"}
                    )
                    invocation = self._invocation_for_node(
                        node, plan, dependencies, analysis_id=run.analysis_id
                    )
                    interrupted = _make_attempt(
                        attempt_id=task.attempt_id,
                        run_id=run.run_id,
                        task_id=task.task_id,
                        invocation=invocation,
                        started_at=run.updated_at,
                        completed_at=self._clock(),
                        outcome="interrupted",
                        failure_code="interrupted",
                        failure_detail="Explicit recovery finalized an interrupted provider attempt",
                    )
                    self.store.save_attempt(investigation_id, interrupted)
                replacements.append(
                    task.model_copy(
                        update={
                            "state": "cancelled" if run.cancellation else "failed",
                            "failure_code": None if run.cancellation else "interrupted",
                        }
                    )
                )
            else:
                replacements.append(task)
        lifecycle = "cancelled" if run.cancellation else "failed"
        return self._update(run, tasks=tuple(replacements), lifecycle=lifecycle, terminal=True)

    def result_currency(self, node: AnalysisTaskNode, envelope: TaskResultEnvelope) -> ResultCurrency:
        reasons: list[str] = []
        invocation = self._invocation_for_node(node, None, (), analysis_id=envelope.analysis_id)
        invocation = invocation.model_copy(
            update={
                "dependency_result_ids": tuple(
                    f"dependency-{index}"
                    for index, _value in enumerate(
                        envelope.dependency_result_fingerprints
                    )
                ),
                "dependency_result_fingerprints": envelope.dependency_result_fingerprints,
            }
        )
        expected = result_reuse_key(invocation)
        if envelope.reuse_key != expected:
            reasons.append("reuse_key_changed")
        if envelope.task_fingerprint != node.task_fingerprint:
            reasons.append("task_fingerprint_changed")
        return ResultCurrency(
            status="current" if not reasons else "outdated",
            mismatch_reasons=tuple(reasons),
        )

    def result_currency_for_key(
        self, node: AnalysisTaskNode, reuse_key: str
    ) -> ResultCurrency:
        try:
            envelope = self.store.load_result(reuse_key)
        except InvestigationNotFoundError:
            return ResultCurrency(status="missing", mismatch_reasons=("result_missing",))
        except InvalidCacheEntryError:
            return ResultCurrency(status="invalid", mismatch_reasons=("invalid_cache_entry",))
        return self.result_currency(node, envelope)

    def attach(
        self,
        investigation_id: str,
        run_id: str,
        *,
        actor: Actor,
        token: MutationToken,
        reason: str,
    ) -> MutationResult:
        run = self.store.load_run(investigation_id, run_id)
        if run.terminal_fingerprint is None:
            raise InvestigationConflictError("Only terminal Runs may be attached")
        reference = AuthorityReference(
            authority_reference_id=opaque_id("aref"),
            authority_kind="run",
            record_id=run.run_id,
            governing_version=str(run.schema_version),
            semantic_fingerprint=run.terminal_fingerprint,
            question_revision_id=run.question_revision_id,
            relative_path=self.store.relative_run_path(investigation_id, run_id),
            attached_at=self._clock(),
            attached_by=actor,
        )
        resolver = CompositeAuthorityResolver(
            (PlanAuthorityResolver(self.plan_store), RunAuthorityResolver(self.store))
        )
        service = InvestigationService(
            self.store.root,
            store=self.store.investigations,
            authority_resolver=resolver,
            clock=self._clock,
        )
        return service.attach_reference(
            investigation_id, reference=reference, actor=actor, token=token, reason=reason
        )

    def cleanup_preview(self, *, limit: int = 100) -> CleanupPreview:
        return self.store.cleanup_preview(limit=limit)

    def confirm_cleanup(self, preview: CleanupPreview, reuse_keys: tuple[str, ...]) -> int:
        return self.store.confirm_cleanup(preview, reuse_keys)

    def _admit(
        self,
        plan: AnalysisPlan,
        *,
        mode: str,
        historical_replay: HistoricalReplayConfirmation | None,
    ) -> None:
        diagnostics: list[AdmissionDiagnostic] = []
        if mode not in {"normal", "historical_replay"}:
            diagnostics.append(_diagnostic("invalid_execution_mode", "Execution mode is unsupported", mode))
        if not plan.executable or plan.outcome not in {"ready", "degraded"}:
            diagnostics.append(_diagnostic("plan_not_executable", "Plan outcome is not executable", plan.plan_id))
        record = self.store.investigations.load_record(plan.investigation_id)
        attached = any(
            item.authority_kind == "plan"
            and item.record_id == plan.plan_id
            and item.semantic_fingerprint == plan.plan_fingerprint
            and item.attachment_state == "active"
            for item in record.authority_references
        )
        if not attached:
            diagnostics.append(_diagnostic("plan_not_attached", "Exact Plan is not actively attached", plan.plan_id))
        snapshot_errors = self._validate_snapshots(plan)
        outdated = historical_replay_outdated_reasons(
            plan,
            record.current_question_revision_id,
            self.capabilities,
        )
        if mode == "normal" and outdated:
            diagnostics.append(_diagnostic("plan_outdated", "Normal execution requires a current Plan: " + ", ".join(outdated), plan.plan_id))
        if mode == "historical_replay":
            if historical_replay is None:
                diagnostics.append(_diagnostic("historical_replay_unconfirmed", "Historical replay requires explicit confirmation", plan.plan_id))
            elif tuple(historical_replay.outdated_reasons) != tuple(outdated):
                diagnostics.append(_diagnostic("historical_replay_reasons_changed", "Historical replay reasons do not match current comparison", plan.plan_id))
        elif historical_replay is not None:
            diagnostics.append(_diagnostic("unexpected_replay_confirmation", "Normal execution cannot carry replay confirmation", plan.plan_id))
        diagnostics.extend(snapshot_errors)
        for node in plan.nodes:
            try:
                descriptor = self.capabilities.get(node.capability_id, node.capability_version)
                if descriptor.semantic_fingerprint != node.capability_fingerprint:
                    raise ExecutionProviderError("capability fingerprint changed")
                self.providers.resolve(descriptor)
            except (ValueError, ExecutionProviderError) as exc:
                diagnostics.append(_diagnostic("provider_unavailable", str(exc), node.task_id))
        if diagnostics:
            raise ExecutionAdmissionError(tuple(diagnostics[:100]))

    def _validate_snapshots(self, plan: AnalysisPlan) -> tuple[AdmissionDiagnostic, ...]:
        try:
            raw = json.loads((self.store.root / "analysis.json").read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return (_diagnostic("analysis_unavailable", "Analysis authority cannot be read", plan.analysis_id),)
        sessions = {item.get("session_id"): item for item in raw.get("sessions", []) if isinstance(item, dict)}
        diagnostics: list[AdmissionDiagnostic] = []
        for node in plan.nodes:
            session = sessions.get(node.session_id)
            snapshot = session.get("snapshot") if isinstance(session, dict) else None
            if not isinstance(snapshot, dict) or snapshot.get("snapshot_id") != node.snapshot_id or snapshot.get("dataset_hash") != node.dataset_hash:
                diagnostics.append(_diagnostic("snapshot_identity_changed", "Exact snapshot identity is unavailable", node.task_id))
                continue
            try:
                path = self.store.investigations._contained_path(snapshot["dataset_path"])
                payload = json.loads(path.read_text(encoding="utf-8"))
                if semantic_fingerprint(payload) != node.dataset_hash:
                    diagnostics.append(_diagnostic("dataset_hash_mismatch", "Snapshot dataset content changed", node.task_id))
            except (KeyError, OSError, json.JSONDecodeError, ValueError):
                diagnostics.append(_diagnostic("snapshot_dataset_unavailable", "Exact snapshot dataset cannot be loaded", node.task_id))
        return tuple(diagnostics)

    def _execute_task(
        self, run: InvestigationRun, plan: AnalysisPlan, node: AnalysisTaskNode
    ) -> tuple[InvestigationRun, bool]:
        dependency_envelopes = tuple(
            self.store.load_result(task.reuse_key)
            for dep in node.dependency_task_ids
            for task in run.tasks
            if task.task_id == dep and task.reuse_key is not None
        )
        invocation = self._invocation_for_node(
            node, plan, dependency_envelopes, analysis_id=run.analysis_id
        )
        reuse_key = result_reuse_key(invocation)
        descriptor = self.capabilities.get(node.capability_id, node.capability_version)
        provider = self.providers.resolve(descriptor)
        if not run.force_recompute and provider.deterministic_reuse:
            try:
                envelope = self.store.load_result(reuse_key)
            except InvestigationNotFoundError:
                envelope = None
            except InvalidCacheEntryError as exc:
                return self._fail_task(run, node, reuse_key, "invalid_cache_entry", str(exc)), True
            if envelope is not None:
                return self._set_task(
                    run,
                    node.task_id,
                    _successful_task(node, reuse_key, envelope, "reused"),
                ), True
        attempt_id = opaque_id("attempt")
        acquired_at = self._clock()
        lease_payload_value = {
            "schema_version": 1,
            "reuse_key": reuse_key,
            "owner_run_id": run.run_id,
            "owner_task_id": node.task_id,
            "owner_attempt_id": attempt_id,
            "acquired_at": acquired_at,
        }
        provisional_lease = SingleFlightLease.model_construct(
            **lease_payload_value, lease_fingerprint="0" * 64
        )
        lease = SingleFlightLease(
            **lease_payload_value,
            lease_fingerprint=semantic_fingerprint(lease_payload(provisional_lease)),
        )
        waiters = tuple(sorted({*self.store.waiting_run_ids(reuse_key), run.run_id}))
        if waiters and waiters[0] != run.run_id:
            waiting = RunTaskRecord(
                task_id=node.task_id,
                state="waiting_for_result",
                reuse_key=reuse_key,
            )
            return self._set_task(run, node.task_id, waiting), False
        if not self.store.acquire_lease(lease):
            waiting = RunTaskRecord(task_id=node.task_id, state="waiting_for_result", reuse_key=reuse_key)
            return self._set_task(run, node.task_id, waiting), False
        running = RunTaskRecord(
            task_id=node.task_id,
            state="running",
            reuse_key=reuse_key,
            attempt_id=attempt_id,
        )
        run = self._set_task(run, node.task_id, running)
        started = self._clock()
        active_key = (str(self.store.root), run.run_id, node.task_id)
        with _ACTIVE_PROVIDER_CALLS_LOCK:
            _ACTIVE_PROVIDER_CALLS.add(active_key)
        try:
            dataset = self._load_dataset(node)
            result = provider.invoke(
                invocation, dataset, tuple(item.result for item in dependency_envelopes)
            )
            self._validate_provider_result(node, result)
            envelope_payload_value = {
                "reuse_key": reuse_key,
                "analysis_id": run.analysis_id,
                "task_fingerprint": node.task_fingerprint,
                "execution_contract_version": 1,
                "capability_id": node.capability_id,
                "capability_version": node.capability_version,
                "analysis_provider_id": node.analysis_provider_id,
                "analysis_provider_version": node.analysis_provider_version,
                "method_id": node.method_id,
                "method_version": node.method_version,
                "policy_id": node.policy_id,
                "policy_version": node.policy_version,
                "result_type": node.result_type,
                "result_schema_version": node.result_schema_version,
                "session_id": node.session_id,
                "snapshot_id": node.snapshot_id,
                "dataset_hash": node.dataset_hash,
                "parameters": node.parameters,
                "dependency_result_fingerprints": tuple(item.result_fingerprint for item in dependency_envelopes),
                "result_id": result.result_id,
                "result_fingerprint": result.result_fingerprint,
                "result": result,
            }
            provisional_envelope = TaskResultEnvelope.model_construct(
                **envelope_payload_value, envelope_fingerprint="0" * 64
            )
            complete_envelope_payload = result_envelope_payload(provisional_envelope)
            envelope = TaskResultEnvelope(
                **envelope_payload_value,
                envelope_fingerprint=semantic_fingerprint(complete_envelope_payload),
            )
            persisted, _reused = self.store.save_result(envelope)
            completed = self._clock()
            attempt = _make_attempt(
                attempt_id=attempt_id,
                run_id=run.run_id,
                task_id=node.task_id,
                invocation=invocation,
                started_at=started,
                completed_at=completed,
                outcome="succeeded",
                result_id=persisted.result_id,
                result_fingerprint=persisted.result_fingerprint,
            )
            self.store.save_attempt(run.investigation_id, attempt)
            run = self.store.load_run(run.investigation_id, run.run_id)
            run = self._set_task(
                run,
                node.task_id,
                _successful_task(node, reuse_key, persisted, "succeeded", attempt_id),
            )
        except DeterminismViolationError as exc:
            self.store.quarantine(run.investigation_id, run.run_id, {"code": "determinism_violation", "reuse_key": reuse_key, "detail": str(exc)})
            run = self.store.load_run(run.investigation_id, run.run_id)
            run = self._record_failure(run, node, invocation, attempt_id, started, reuse_key, "determinism_violation", str(exc))
        except Exception as exc:  # provider boundary: failures are data, not escaped conclusions
            self.store.quarantine(run.investigation_id, run.run_id, {"code": "provider_failure", "reuse_key": reuse_key, "detail": str(exc)[:2000]})
            run = self.store.load_run(run.investigation_id, run.run_id)
            run = self._record_failure(run, node, invocation, attempt_id, started, reuse_key, "provider_failure", str(exc))
        finally:
            with _ACTIVE_PROVIDER_CALLS_LOCK:
                _ACTIVE_PROVIDER_CALLS.discard(active_key)
            self.store.release_lease(reuse_key, owner_run_id=run.run_id, owner_task_id=node.task_id)
        return run, True

    def _record_failure(
        self,
        run: InvestigationRun,
        node: AnalysisTaskNode,
        invocation: ProviderInvocation,
        attempt_id: str,
        started: datetime,
        reuse_key: str,
        code: str,
        detail: str,
    ) -> InvestigationRun:
        attempt = _make_attempt(
            attempt_id=attempt_id,
            run_id=run.run_id,
            task_id=node.task_id,
            invocation=invocation,
            started_at=started,
            completed_at=self._clock(),
            outcome="failed",
            failure_code=code,
            failure_detail=detail[:2000],
        )
        self.store.save_attempt(run.investigation_id, attempt)
        return self._set_task(
            run,
            node.task_id,
            RunTaskRecord(
                task_id=node.task_id,
                state="failed",
                reuse_key=reuse_key,
                attempt_id=attempt_id,
                failure_code=code,
            ),
        )

    def _fail_task(
        self, run: InvestigationRun, node: AnalysisTaskNode, reuse_key: str, code: str, detail: str
    ) -> InvestigationRun:
        self.store.quarantine(run.investigation_id, run.run_id, {"code": code, "reuse_key": reuse_key, "detail": detail[:2000]})
        return self._set_task(
            run,
            node.task_id,
            RunTaskRecord(task_id=node.task_id, state="failed", reuse_key=reuse_key, failure_code=code),
        )

    def _load_dataset(self, node: AnalysisTaskNode) -> dict[str, Any]:
        raw = json.loads((self.store.root / "analysis.json").read_text(encoding="utf-8"))
        session = next(item for item in raw["sessions"] if item["session_id"] == node.session_id)
        snapshot = session["snapshot"]
        path = self.store.investigations._contained_path(snapshot["dataset_path"])
        payload = json.loads(path.read_text(encoding="utf-8"))
        if semantic_fingerprint(payload) != node.dataset_hash:
            raise InvestigationIntegrityError("snapshot dataset hash changed before invocation")
        return payload

    def _validate_provider_result(
        self, node: AnalysisTaskNode, result: AnalyticalResultRecord
    ) -> None:
        if (
            result.result_type != node.result_type
            or result.result_schema_version != node.result_schema_version
            or result.target_session_id != node.session_id
            or result.measurement_category != node.measurement_category
        ):
            raise InvestigationIntegrityError("provider result semantic identity mismatch")
        if len(result.result_fingerprint) != 64:
            raise InvestigationIntegrityError("provider result fingerprint is invalid")
        int(result.result_fingerprint, 16)
        # Canonical serialization rejects non-finite values anywhere in the result.
        semantic_fingerprint(result)

    def _invocation_for_node(
        self,
        node: AnalysisTaskNode,
        plan: AnalysisPlan | None,
        dependencies: tuple[TaskResultEnvelope, ...],
        *,
        analysis_id: str,
    ) -> ProviderInvocation:
        return ProviderInvocation(
            application_build_id=self._build_id,
            analysis_id=analysis_id,
            plan_id=plan.plan_id if plan is not None else "plan-" + "0" * 64,
            plan_fingerprint=plan.plan_fingerprint if plan is not None else "0" * 64,
            task_id=node.task_id,
            task_fingerprint=node.task_fingerprint,
            capability_id=node.capability_id,
            capability_version=node.capability_version,
            analysis_provider_id=node.analysis_provider_id,
            analysis_provider_version=node.analysis_provider_version,
            method_id=node.method_id,
            method_version=node.method_version,
            policy_id=node.policy_id,
            policy_version=node.policy_version,
            result_type=node.result_type,
            result_schema_version=node.result_schema_version,
            measurement_category=node.measurement_category,
            session_id=node.session_id,
            snapshot_id=node.snapshot_id,
            dataset_hash=node.dataset_hash,
            parameters=node.parameters,
            dependency_result_ids=tuple(item.result_id for item in dependencies),
            dependency_result_fingerprints=tuple(item.result_fingerprint for item in dependencies),
        )

    def _set_task(
        self, run: InvestigationRun, task_id: str, replacement: RunTaskRecord
    ) -> InvestigationRun:
        tasks = tuple(replacement if item.task_id == task_id else item for item in run.tasks)
        return self._update(run, tasks=tasks)

    def _update(self, run: InvestigationRun, *, terminal: bool = False, **changes: Any) -> InvestigationRun:
        payload = run.model_dump(mode="python")
        payload.update(changes)
        payload["record_revision"] = run.record_revision + 1
        payload["updated_at"] = self._clock()
        payload.pop("record_fingerprint", None)
        payload.pop("terminal_fingerprint", None)
        if terminal or payload.get("lifecycle") in {"succeeded", "partially_succeeded", "failed", "cancelled"}:
            payload["terminal_at"] = self._clock()
        updated = _make_run(payload)
        return self.store.update_run(updated, expected_revision=run.record_revision)

    def _finalize(self, run: InvestigationRun, plan: AnalysisPlan) -> InvestigationRun:
        if run.cancellation is not None:
            return self._finalize_cancelled(run, plan)
        goal_states = self._goal_states(run, plan)
        successes = sum(state in {"reused", "succeeded"} for state in goal_states)
        if successes == len(goal_states) and goal_states:
            lifecycle = "succeeded"
        elif successes:
            lifecycle = "partially_succeeded"
        else:
            lifecycle = "failed"
        retained = self._retained_goal_results(run, plan)
        return self._update(run, lifecycle=lifecycle, retained_goal_result_ids=retained, terminal=True)

    def _finalize_cancelled(self, run: InvestigationRun, plan: AnalysisPlan) -> InvestigationRun:
        tasks = tuple(
            item.model_copy(update={"state": "cancelled"})
            if item.state in {"pending", "ready", "waiting_for_result", "running"}
            else item
            for item in run.tasks
        )
        return self._update(
            run,
            tasks=tasks,
            lifecycle="cancelled",
            retained_goal_result_ids=self._retained_goal_results(run, plan),
            terminal=True,
        )

    @staticmethod
    def _goal_states(run: InvestigationRun, plan: AnalysisPlan) -> tuple[str, ...]:
        task_map = {item.task_id: item for item in run.tasks}
        values = []
        for goal in plan.planning_request.goals:
            node = next(
                item for item in plan.nodes
                if goal.goal_id in item.goal_ids
                and item.result_type == goal.result_type
                and item.session_id == goal.session_id
            )
            values.append(task_map[node.task_id].state)
        return tuple(values)

    @staticmethod
    def _retained_goal_results(run: InvestigationRun, plan: AnalysisPlan) -> tuple[str, ...]:
        task_map = {item.task_id: item for item in run.tasks}
        values: list[str] = []
        for goal in plan.planning_request.goals:
            node = next(
                item for item in plan.nodes
                if goal.goal_id in item.goal_ids
                and item.result_type == goal.result_type
                and item.session_id == goal.session_id
            )
            result_id = task_map[node.task_id].result_id
            if result_id:
                values.append(result_id)
        return tuple(sorted(set(values)))


def _successful_task(
    node: AnalysisTaskNode,
    reuse_key: str,
    envelope: TaskResultEnvelope,
    state: str,
    attempt_id: str | None = None,
) -> RunTaskRecord:
    return RunTaskRecord(
        task_id=node.task_id,
        state=state,
        reuse_key=reuse_key,
        attempt_id=attempt_id,
        result_id=envelope.result_id,
        result_fingerprint=envelope.result_fingerprint,
        analytical_status=envelope.result.analytical_status,
        limitations=tuple(envelope.result.limitations),
    )


def _make_attempt(**payload: Any) -> TaskAttemptRecord:
    provisional = TaskAttemptRecord.model_construct(
        **payload, attempt_fingerprint="0" * 64
    )
    fingerprint = semantic_fingerprint(attempt_payload(provisional))
    return TaskAttemptRecord(**payload, attempt_fingerprint=fingerprint)


def historical_replay_outdated_reasons(
    plan: AnalysisPlan,
    current_question_revision_id: str | None,
    capabilities: AnalyticalCapabilityRegistry,
) -> tuple[str, ...]:
    """Return the exact reason tuple required by historical replay admission."""
    currency = compare_plan_currency(plan, plan.planning_request, capabilities)
    return tuple(currency.mismatch_reasons) + (
        ()
        if current_question_revision_id == plan.question_revision_id
        else ("question_revision_changed",)
    )


def _make_run(payload: dict[str, Any]) -> InvestigationRun:
    candidate = dict(payload)
    candidate.pop("record_fingerprint", None)
    candidate.pop("terminal_fingerprint", None)
    candidate["tasks"] = tuple(
        item if isinstance(item, RunTaskRecord) else RunTaskRecord.model_validate(item)
        for item in candidate.get("tasks", ())
    )
    if isinstance(candidate.get("historical_replay"), dict):
        candidate["historical_replay"] = HistoricalReplayConfirmation.model_validate(
            candidate["historical_replay"]
        )
    if isinstance(candidate.get("cancellation"), dict):
        candidate["cancellation"] = CancellationAudit.model_validate(
            candidate["cancellation"]
        )
    provisional = InvestigationRun.model_construct(
        **candidate,
        record_fingerprint="0" * 64,
        terminal_fingerprint=None,
    )
    complete = provisional.model_dump(mode="json")
    complete.pop("record_fingerprint", None)
    complete.pop("terminal_fingerprint", None)
    terminal = complete.get("lifecycle") in {
        "succeeded", "partially_succeeded", "failed", "cancelled"
    }
    complete["terminal_fingerprint"] = (
        semantic_fingerprint(run_terminal_payload(complete)) if terminal else None
    )
    complete["record_fingerprint"] = semantic_fingerprint(run_record_payload(complete))
    return InvestigationRun.model_validate(complete)


def _diagnostic(code: str, detail: str, identity: str | None = None) -> AdmissionDiagnostic:
    return AdmissionDiagnostic(code=code, detail=detail[:2000], affected_identity=identity)


def _application_build_id() -> str:
    try:
        return version("f1-telemetry-charts")
    except PackageNotFoundError:
        return "0.0.0+local"
