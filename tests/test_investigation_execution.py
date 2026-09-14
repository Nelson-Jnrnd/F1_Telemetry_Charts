from __future__ import annotations

import tempfile
import threading
import unittest
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from f1_telemetry_charts.analysis.investigations import (
    AnalyticalCapabilityRegistry,
    Actor,
    CanonicalParameterBinding,
    CapabilityDescriptor,
    CleanupPreview,
    DependencyGoalContract,
    ExecutionAdmissionError,
    ExecutionProviderRegistry,
    ExecutionService,
    HistoricalReplayConfirmation,
    InvestigationConflictError,
    MutationToken,
    ProviderInvocation,
    PlanningGoal,
    PlanningRequest,
    RegisteredExecutionProvider,
    QuestionContent,
    SelectionProvenance,
    SessionSelection,
    SnapshotMetadata,
    SubjectSelection,
    SnapshotRequirement,
    result_reuse_key,
)
from f1_telemetry_charts.analysis.findings import AnalyticalResultRecord, canonical_fingerprint
from f1_telemetry_charts.analysis.workspace import AnalysisService
from f1_telemetry_charts.config.models import DataCacheConfig, SessionConfig
from f1_telemetry_charts.data import SessionDataset
from f1_telemetry_charts.ui.server import create_app
from fastapi.testclient import TestClient


class InvestigationExecutionTests(unittest.TestCase):
    def test_normal_execution_requires_attachment_and_reuses_exact_result(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            context = _context(Path(directory))
            execution = context["service"].execution()
            with self.assertRaises(ExecutionAdmissionError) as raised:
                execution.start(context["investigation_id"], context["plan"].plan_id)
            self.assertEqual(raised.exception.diagnostics[0].code, "plan_not_attached")
            self.assertFalse(
                (
                    context["root"]
                    / "investigations"
                    / context["investigation_id"]
                    / "runs"
                ).exists()
            )

            attachment = context["service"].planning().attach(
                context["investigation_id"],
                context["plan"].plan_id,
                actor=_actor(),
                token=context["token"],
                reason="Attach executable Plan",
            )
            first = execution.start(context["investigation_id"], context["plan"].plan_id)
            self.assertEqual(first.lifecycle, "succeeded")
            self.assertEqual(first.tasks[0].state, "succeeded")
            self.assertEqual(first.tasks[0].analytical_status, "available")
            self.assertIsNotNone(first.terminal_fingerprint)

            second = execution.start(context["investigation_id"], context["plan"].plan_id)
            self.assertEqual(second.lifecycle, "succeeded")
            self.assertEqual(second.tasks[0].state, "reused")
            self.assertEqual(second.tasks[0].result_id, first.tasks[0].result_id)
            attempts = list(
                (
                    context["root"]
                    / "investigations"
                    / context["investigation_id"]
                    / "runs"
                ).glob("run_*/attempts/*.json")
            )
            self.assertEqual(len(attempts), 1)
            self.assertEqual(attachment.next_safe_action, "inspect")

    def test_retry_is_a_new_run_and_reuses_prior_success(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            context = _attached_context(Path(directory))
            execution = context["service"].execution()
            first = execution.start(context["investigation_id"], context["plan"].plan_id)
            retried = execution.retry(
                context["investigation_id"], first.run_id, reason="Explicit verification retry"
            )
            self.assertNotEqual(first.run_id, retried.run_id)
            self.assertEqual(retried.retry_of_run_id, first.run_id)
            self.assertEqual(retried.tasks[0].state, "reused")
            self.assertEqual(first.lifecycle, "succeeded")

    def test_historical_replay_requires_exact_reasons_and_confirmation(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            context = _attached_context(Path(directory))
            investigations = context["service"].investigations()
            record = investigations.inspect(context["investigation_id"])
            token = _token_from_record(context["service"], record)
            investigations.add_question_revision(
                context["investigation_id"],
                content=_question(context["session_id"], text="What is the final classification?"),
                actor=_actor(),
                token=token,
                revision_reason="Refine wording",
            )
            execution = context["service"].execution()
            with self.assertRaises(ExecutionAdmissionError):
                execution.start(context["investigation_id"], context["plan"].plan_id)
            confirmation = HistoricalReplayConfirmation(
                confirmed_by="nelson",
                confirmed_at=datetime(2026, 9, 7, tzinfo=timezone.utc),
                reason="Reproduce the exact historical question",
                outdated_reasons=("question_revision_changed",),
            )
            replay = execution.start(
                context["investigation_id"],
                context["plan"].plan_id,
                mode="historical_replay",
                historical_replay=confirmation,
            )
            self.assertEqual(replay.lifecycle, "succeeded")
            self.assertEqual(replay.mode, "historical_replay")

    def test_result_cleanup_preserves_referenced_entries(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            context = _attached_context(Path(directory))
            execution = context["service"].execution()
            run = execution.start(context["investigation_id"], context["plan"].plan_id)
            preview = execution.cleanup_preview()
            self.assertNotIn(run.tasks[0].reuse_key, preview.unreferenced_reuse_keys)
            self.assertEqual(preview.total_unreferenced, 0)
            invalid = preview.model_dump(mode="json")
            invalid["preview_fingerprint"] = "0" * 64
            with self.assertRaises(ValueError):
                CleanupPreview.model_validate(invalid)

            with self.assertRaises(ValueError):
                HistoricalReplayConfirmation(
                    confirmed_by="nelson",
                    confirmed_at=datetime(2026, 9, 7),
                    reason="Naive timestamps are not durable UTC evidence",
                    outdated_reasons=("question_revision_changed",),
                )

    def test_independent_branch_continues_and_limited_result_is_operational_success(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            descriptors = (
                _descriptor("builtin.alpha", "alpha_result"),
                _descriptor("builtin.beta", "beta_result"),
            )
            calls: list[str] = []

            def alpha(invocation, _dataset, _dependencies):
                calls.append(invocation.task_id)
                return _result(invocation, analytical_status="unavailable")

            def beta(invocation, _dataset, _dependencies):
                calls.append(invocation.task_id)
                raise RuntimeError("simulated provider failure")

            context = _custom_context(
                Path(directory),
                descriptors,
                {
                    "alpha_result": alpha,
                    "beta_result": beta,
                },
            )
            run = context["execution"].start(
                context["investigation_id"], context["plan"].plan_id
            )
            states = {item.task_id: item for item in run.tasks}
            alpha_node = next(
                item for item in context["plan"].nodes if item.result_type == "alpha_result"
            )
            beta_node = next(
                item for item in context["plan"].nodes if item.result_type == "beta_result"
            )
            self.assertEqual(run.lifecycle, "partially_succeeded")
            self.assertEqual(states[alpha_node.task_id].state, "succeeded")
            self.assertEqual(states[alpha_node.task_id].analytical_status, "unavailable")
            self.assertEqual(states[beta_node.task_id].state, "failed")
            self.assertEqual(calls, [item.task_id for item in context["plan"].nodes])

    def test_force_recompute_detects_determinism_violation(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            descriptor = _descriptor("builtin.changing", "changing_result")
            counter = {"value": 0}

            def changing(invocation, _dataset, _dependencies):
                counter["value"] += 1
                return _result(invocation, payload={"value": counter["value"]})

            context = _custom_context(
                Path(directory), (descriptor,), {"changing_result": changing}
            )
            first = context["execution"].start(
                context["investigation_id"], context["plan"].plan_id
            )
            second = context["execution"].start(
                context["investigation_id"],
                context["plan"].plan_id,
                force_recompute=True,
            )
            self.assertEqual(first.lifecycle, "succeeded")
            self.assertEqual(second.lifecycle, "failed")
            self.assertEqual(second.tasks[0].failure_code, "determinism_violation")
            persisted = context["execution"].store.load_result(first.tasks[0].reuse_key)
            self.assertEqual(persisted.result.payload, {"value": 1})

    def test_corrupt_exact_cache_entry_is_never_reused(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            context = _attached_context(Path(directory))
            execution = context["service"].execution()
            first = execution.start(context["investigation_id"], context["plan"].plan_id)
            cache_path = execution.store.result_path(first.tasks[0].reuse_key)
            raw = json.loads(cache_path.read_text(encoding="utf-8"))
            raw["result_fingerprint"] = "0" * 64
            cache_path.write_text(json.dumps(raw), encoding="utf-8")
            self.assertEqual(
                execution.result_currency_for_key(
                    context["plan"].nodes[0], first.tasks[0].reuse_key
                ).status,
                "invalid",
            )
            second = execution.start(context["investigation_id"], context["plan"].plan_id)
            self.assertEqual(second.lifecycle, "failed")
            self.assertEqual(second.tasks[0].failure_code, "invalid_cache_entry")
            self.assertTrue(cache_path.exists())
            self.assertEqual(execution.cleanup_preview().total_unreferenced, 0)

    def test_reuse_key_includes_semantics_and_excludes_run_context(self) -> None:
        invocation = _invocation()
        baseline = result_reuse_key(invocation)
        changed_parameter = invocation.model_copy(
            update={
                "parameters": (
                    invocation.parameters[0].model_copy(update={"value": "PER"}),
                )
            }
        )
        changed_snapshot = invocation.model_copy(update={"dataset_hash": "9" * 64})
        changed_plan = invocation.model_copy(
            update={
                "plan_id": "plan-" + "8" * 64,
                "plan_fingerprint": "8" * 64,
                "application_build_id": "different-build",
            }
        )
        self.assertNotEqual(result_reuse_key(changed_parameter), baseline)
        self.assertNotEqual(result_reuse_key(changed_snapshot), baseline)
        self.assertEqual(result_reuse_key(changed_plan), baseline)

    def test_result_currency_distinguishes_current_outdated_and_missing(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            context = _attached_context(Path(directory))
            execution = context["service"].execution()
            run = execution.start(context["investigation_id"], context["plan"].plan_id)
            node = context["plan"].nodes[0]
            key = run.tasks[0].reuse_key
            envelope = execution.store.load_result(key)
            self.assertEqual(execution.result_currency_for_key(node, key).status, "current")
            changed = node.model_copy(update={"task_fingerprint": "9" * 64})
            self.assertEqual(execution.result_currency(changed, envelope).status, "outdated")
            self.assertEqual(
                execution.result_currency_for_key(node, "8" * 64).status, "missing"
            )

    def test_failed_dependency_blocks_only_descendants(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            alpha = _descriptor("builtin.alpha", "alpha_result")
            beta = _descriptor(
                "builtin.beta",
                "beta_result",
                dependencies=(
                    DependencyGoalContract(
                        result_type="alpha_result", result_schema_version=1
                    ),
                ),
            )
            gamma = _descriptor("builtin.gamma", "gamma_result")
            calls: list[str] = []

            def fail(invocation, _dataset, _dependencies):
                calls.append(invocation.result_type)
                raise RuntimeError("alpha failed")

            def succeed(invocation, _dataset, _dependencies):
                calls.append(invocation.result_type)
                return _result(invocation)

            context = _custom_context(
                Path(directory),
                (alpha, beta, gamma),
                {
                    "alpha_result": fail,
                    "beta_result": succeed,
                    "gamma_result": succeed,
                },
            )
            run = context["execution"].start(
                context["investigation_id"], context["plan"].plan_id
            )
            states = {
                node.result_type: next(
                    item for item in run.tasks if item.task_id == node.task_id
                )
                for node in context["plan"].nodes
            }
            self.assertEqual(states["alpha_result"].state, "failed")
            self.assertEqual(states["beta_result"].state, "blocked")
            self.assertEqual(
                states["beta_result"].blocked_by_task_ids,
                (states["alpha_result"].task_id,),
            )
            self.assertEqual(states["gamma_result"].state, "succeeded")
            self.assertNotIn("beta_result", calls)

    def test_concurrent_identical_runs_use_one_provider_attempt(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            descriptor = _descriptor("builtin.slow", "slow_result")
            entered = threading.Event()
            release = threading.Event()
            calls = {"count": 0}

            def slow(invocation, _dataset, _dependencies):
                calls["count"] += 1
                entered.set()
                self.assertTrue(release.wait(5))
                return _result(invocation)

            context = _custom_context(
                Path(directory), (descriptor,), {"slow_result": slow}
            )
            with ThreadPoolExecutor(max_workers=2) as executor:
                owner_future = executor.submit(
                    context["execution"].start,
                    context["investigation_id"],
                    context["plan"].plan_id,
                )
                self.assertTrue(entered.wait(5))
                waiter = context["execution"].start(
                    context["investigation_id"], context["plan"].plan_id
                )
                self.assertEqual(waiter.lifecycle, "running")
                self.assertEqual(waiter.tasks[0].state, "waiting_for_result")
                release.set()
                owner = owner_future.result(timeout=5)
            completed = context["execution"].continue_run(
                context["investigation_id"], waiter.run_id
            )
            self.assertEqual(owner.lifecycle, "succeeded")
            self.assertEqual(completed.lifecycle, "succeeded")
            self.assertEqual(completed.tasks[0].state, "reused")
            self.assertEqual(calls["count"], 1)

    def test_waiting_run_can_be_cancelled_without_discarding_owner_result(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            descriptor = _descriptor("builtin.cancel", "cancel_result")
            entered = threading.Event()
            release = threading.Event()

            def slow(invocation, _dataset, _dependencies):
                entered.set()
                self.assertTrue(release.wait(5))
                return _result(invocation)

            context = _custom_context(
                Path(directory), (descriptor,), {"cancel_result": slow}
            )
            with ThreadPoolExecutor(max_workers=2) as executor:
                owner_future = executor.submit(
                    context["execution"].start,
                    context["investigation_id"],
                    context["plan"].plan_id,
                )
                self.assertTrue(entered.wait(5))
                waiter = context["execution"].start(
                    context["investigation_id"], context["plan"].plan_id
                )
                cancelling = context["execution"].cancel(
                    context["investigation_id"],
                    waiter.run_id,
                    requested_by="nelson",
                    reason="Stop duplicate work",
                )
                self.assertEqual(cancelling.lifecycle, "cancelling")
                cancelled = context["execution"].continue_run(
                    context["investigation_id"], waiter.run_id
                )
                self.assertEqual(cancelled.lifecycle, "cancelled")
                self.assertEqual(cancelled.tasks[0].state, "cancelled")
                active_owner = next(
                    item
                    for item in context["execution"].list(context["investigation_id"]).items
                    if item.run_id != waiter.run_id
                )
                with self.assertRaises(InvestigationConflictError):
                    context["execution"].recover(
                        context["investigation_id"], active_owner.run_id
                    )
                release.set()
                owner = owner_future.result(timeout=5)
            self.assertEqual(owner.lifecycle, "succeeded")

    def test_local_api_starts_lists_reads_and_attaches_terminal_run(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            context = _attached_context(Path(directory))
            client = TestClient(create_app())
            self.assertEqual(
                client.post(
                    "/api/analysis/open", json={"path": str(context["root"])}
                ).status_code,
                200,
            )
            started = client.post(
                f"/api/analysis/investigations/{context['investigation_id']}/plans/{context['plan'].plan_id}/runs",
                json={
                    "mode": "normal",
                    "force_recompute": False,
                    "request_token": "request-017-api",
                },
            )
            self.assertEqual(started.status_code, 200, started.text)
            run = started.json()
            self.assertEqual(run["lifecycle"], "succeeded")
            repeated = client.post(
                f"/api/analysis/investigations/{context['investigation_id']}/plans/{context['plan'].plan_id}/runs",
                json={
                    "mode": "normal",
                    "force_recompute": False,
                    "request_token": "request-017-api",
                },
            )
            self.assertEqual(repeated.status_code, 200, repeated.text)
            self.assertEqual(repeated.json()["run_id"], run["run_id"])
            listed = client.get(
                f"/api/analysis/investigations/{context['investigation_id']}/runs"
            )
            self.assertEqual(listed.status_code, 200, listed.text)
            self.assertEqual(len(listed.json()["items"]), 1)
            inspected = client.get(
                f"/api/analysis/investigations/{context['investigation_id']}/runs/{run['run_id']}"
            )
            self.assertEqual(inspected.json(), run)
            attached = client.post(
                f"/api/analysis/investigations/{context['investigation_id']}/runs/{run['run_id']}/attach",
                json={
                    "actor_id": "nelson",
                    "reason": "Attach terminal Run",
                    "token": context["attached_token"].model_dump(mode="json"),
                },
            )
            self.assertEqual(attached.status_code, 200, attached.text)
            cleanup = client.get("/api/analysis/investigation-results/cleanup")
            self.assertEqual(cleanup.status_code, 200, cleanup.text)
            self.assertEqual(cleanup.json()["total_unreferenced"], 0)
            task = run["tasks"][0]
            currency = client.get(
                f"/api/analysis/investigations/{context['investigation_id']}/plans/{context['plan'].plan_id}/tasks/{task['task_id']}/results/{task['reuse_key']}/currency"
            )
            self.assertEqual(currency.status_code, 200, currency.text)
            self.assertEqual(currency.json()["status"], "current")


def _attached_context(root: Path) -> dict:
    context = _context(root)
    result = context["service"].planning().attach(
        context["investigation_id"],
        context["plan"].plan_id,
        actor=_actor(),
        token=context["token"],
        reason="Attach executable Plan",
    )
    context["attached_token"] = MutationToken(
        expected_record_revision=result.record_revision,
        expected_record_fingerprint=result.record_fingerprint,
        expected_index_revision=result.index_revision,
        expected_index_fingerprint=result.index_fingerprint,
    )
    return context


def _context(root: Path) -> dict:
    service = AnalysisService(root)
    analysis = service.create("Execution")
    analysis = service.add_session(
        analysis,
        session=SessionConfig(
            season=2023, event="Bahrain Grand Prix", session="Race"
        ),
        drivers=["VER", "PER"],
        data_cache=DataCacheConfig(
            fixture_path=Path("tests/fixtures/2023_bahrain_race_dataset.json")
        ),
    )
    session = analysis.sessions[0]
    investigation_service = service.investigations()
    empty = investigation_service.list()
    created = investigation_service.create(
        title="Race classification",
        actor=_actor(),
        expected_index_revision=empty.index_revision,
        expected_index_fingerprint=empty.index_fingerprint,
        question=_question(session.session_id),
    )
    record = investigation_service.inspect(created.investigation_id)
    question = record.question_revisions[0]
    snapshot = session.snapshot
    assert snapshot is not None
    request = PlanningRequest(
        analysis_id=analysis.analysis_id,
        investigation_id=record.investigation_id,
        question_revision_id=question.question_revision_id,
        question_fingerprint=question.question_fingerprint,
        goals=(
            PlanningGoal(
                goal_id="classification",
                result_type="race_classification",
                result_schema_version=1,
                session_id=session.session_id,
                origin="analyst_selection",
            ),
        ),
        snapshots=(
            SnapshotMetadata(
                session_id=session.session_id,
                competitive_session_type="race",
                snapshot_id=snapshot.snapshot_id,
                dataset_hash=snapshot.dataset_hash,
                dataset_fields=tuple(sorted(SessionDataset.model_fields)),
                metadata={"session": session.session.session},
                coverage=snapshot.coverage,
                quality={},
            ),
        ),
    )
    plan = service.planning().create_or_retrieve(request)
    return {
        "root": root,
        "service": service,
        "analysis": analysis,
        "session_id": session.session_id,
        "investigation_id": record.investigation_id,
        "plan": plan,
        "token": MutationToken(
            expected_record_revision=created.record_revision,
            expected_record_fingerprint=created.record_fingerprint,
            expected_index_revision=created.index_revision,
            expected_index_fingerprint=created.index_fingerprint,
        ),
    }


def _custom_context(
    root: Path,
    descriptors: tuple[CapabilityDescriptor, ...],
    callables: dict[str, object],
) -> dict:
    base = _context(root)
    registry = AnalyticalCapabilityRegistry(descriptors)
    question = base["service"].investigations().inspect(base["investigation_id"]).question_revisions[0]
    snapshot = base["analysis"].sessions[0].snapshot
    assert snapshot is not None
    request = PlanningRequest(
        analysis_id=base["analysis"].analysis_id,
        investigation_id=base["investigation_id"],
        question_revision_id=question.question_revision_id,
        question_fingerprint=question.question_fingerprint,
        goals=tuple(
            PlanningGoal(
                goal_id=f"goal-{index}",
                result_type=descriptor.result_type,
                result_schema_version=descriptor.result_schema_version,
                session_id=base["session_id"],
                origin="analyst_selection",
            )
            for index, descriptor in enumerate(descriptors)
        ),
        snapshots=(
            SnapshotMetadata(
                session_id=base["session_id"],
                competitive_session_type="race",
                snapshot_id=snapshot.snapshot_id,
                dataset_hash=snapshot.dataset_hash,
                dataset_fields=tuple(sorted(SessionDataset.model_fields)),
                metadata={"session": "Race"},
                coverage=snapshot.coverage,
                quality={},
            ),
        ),
    )
    from f1_telemetry_charts.analysis.investigations.plan_persistence import PlanningService

    planning = PlanningService(root, registry=registry)
    plan = planning.create_or_retrieve(request)
    planning.attach(
        base["investigation_id"],
        plan.plan_id,
        actor=_actor(),
        token=base["token"],
        reason="Attach custom executable Plan",
    )
    providers = ExecutionProviderRegistry(
        RegisteredExecutionProvider(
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
            invoke=callables[descriptor.result_type],
        )
        for descriptor in descriptors
    )
    base.update(
        {
            "plan": plan,
            "request": request,
            "execution": ExecutionService(
                root,
                capability_registry=registry,
                provider_registry=providers,
            ),
        }
    )
    return base


def _descriptor(
    capability_id: str,
    result_type: str,
    *,
    dependencies: tuple[DependencyGoalContract, ...] = (),
) -> CapabilityDescriptor:
    return CapabilityDescriptor(
        capability_id=capability_id,
        capability_version=1,
        source="built_in",
        analysis_provider_id=f"provider.{result_type}",
        analysis_provider_version=1,
        method_id=f"method.{result_type}",
        method_version=1,
        policy_id="test-policy",
        policy_version=1,
        result_type=result_type,
        result_schema_version=1,
        measurement_category="derived",
        supported_session_types=("race",),
        subject_contract=("driver",),
        comparator_contract=(),
        scope_contract=("session",),
        parameters=(),
        snapshot_requirement=SnapshotRequirement(
            dataset_fields=("laps",), metadata_fields=("session",)
        ),
        dependencies=dependencies,
        output_contract={"result_type": result_type, "result_schema_version": 1},
        degraded_modes=(),
        limitations=(),
        non_identifiable_claim_classes=(),
        resource_expectation="small",
        built_in_default=True,
    )


def _result(
    invocation,
    *,
    analytical_status: str = "available",
    payload: dict | None = None,
) -> AnalyticalResultRecord:
    value = payload or {"value": invocation.result_type}
    fingerprint = canonical_fingerprint(
        {
            "result_type": invocation.result_type,
            "session_id": invocation.session_id,
            "payload": value,
        }
    )
    return AnalyticalResultRecord(
        result_id=f"result-{fingerprint[:20]}",
        result_type=invocation.result_type,
        result_schema_version=invocation.result_schema_version,
        target_session_id=invocation.session_id,
        result_fingerprint=fingerprint,
        analytical_status=analytical_status,
        measurement_category=invocation.measurement_category,
        payload=value,
        limitations=["Recorded limitation"] if analytical_status != "available" else [],
    )


def _invocation() -> ProviderInvocation:
    return ProviderInvocation(
        application_build_id="test-build",
        analysis_id="analysis",
        plan_id="plan-" + "1" * 64,
        plan_fingerprint="1" * 64,
        task_id="task-" + "2" * 64,
        task_fingerprint="2" * 64,
        capability_id="builtin.test",
        capability_version=1,
        analysis_provider_id="test-provider",
        analysis_provider_version=1,
        method_id="test-method",
        method_version=1,
        policy_id="test-policy",
        policy_version=1,
        result_type="test-result",
        result_schema_version=1,
        measurement_category="derived",
        session_id="session",
        snapshot_id="snapshot",
        dataset_hash="3" * 64,
        parameters=(
            CanonicalParameterBinding(
                name="driver",
                value="VER",
                origin="analyst_selection",
                confirmation_id="confirmation",
                canonicalization_id="trim-uppercase",
                canonicalization_version=1,
            ),
        ),
    )


def _actor() -> Actor:
    return Actor(kind="human", actor_id="nelson")


def _question(session_id: str, *, text: str = "What was the recorded Race classification?") -> QuestionContent:
    provenance = SelectionProvenance(
        origin="analyst",
        confirmed_by="nelson",
        confirmed_at=datetime(2026, 9, 7, tzinfo=timezone.utc),
    )
    return QuestionContent(
        question_text=text,
        requested_answer_mode="factual",
        sessions=(
            SessionSelection(
                session_id=session_id,
                event_year=2023,
                event_name="Bahrain Grand Prix",
                session_name="Race",
                competitive_session_type="race",
                provenance=provenance,
            ),
        ),
        focal_subjects=(
            SubjectSelection(
                subject_id="VER", subject_kind="driver", provenance=provenance
            ),
        ),
        intended_use="Recorded classification",
    )


def _token_from_record(service: AnalysisService, record) -> MutationToken:
    index = service.investigations().list()
    return MutationToken(
        expected_record_revision=record.record_revision,
        expected_record_fingerprint=record.record_fingerprint,
        expected_index_revision=index.index_revision,
        expected_index_fingerprint=index.index_fingerprint,
    )


if __name__ == "__main__":
    unittest.main()
