from __future__ import annotations

import json
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from datetime import datetime, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from f1_telemetry_charts.analysis.investigations import (
    Actor,
    InvestigationConflictError,
    InvestigationIntegrityError,
    MutationToken,
    PlanStore,
    PlanningGoal,
    PlanningRequest,
    QuestionContent,
    SelectionProvenance,
    SessionSelection,
    SnapshotMetadata,
    SubjectSelection,
)
from f1_telemetry_charts.analysis.workspace import AnalysisService
from f1_telemetry_charts.config.models import DataCacheConfig, SessionConfig
from f1_telemetry_charts.data import SessionDataset
from f1_telemetry_charts.ui.server import create_app


class PlanPersistenceTests(unittest.TestCase):
    def test_preflight_is_no_write_and_create_is_content_addressed_idempotent(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            context = _context(Path(directory))
            analysis_before = context["analysis_path"].read_bytes()
            planning = context["analysis_service"].planning()
            preflight = planning.preflight(context["request"])
            self.assertFalse((context["root"] / "investigations" / context["investigation_id"] / "plans").exists())
            self.assertEqual(analysis_before, context["analysis_path"].read_bytes())
            first = planning.create_or_retrieve(context["request"])
            second = planning.create_or_retrieve(context["request"])
            self.assertEqual(preflight, first)
            self.assertEqual(first, second)
            path = planning.store.path(context["investigation_id"], first.plan_id)
            self.assertTrue(path.is_file())
            self.assertEqual(
                path.relative_to(context["root"].resolve()).as_posix(),
                f"investigations/{context['investigation_id']}/plans/{first.plan_id}/plan.json",
            )
            self.assertEqual(analysis_before, context["analysis_path"].read_bytes())

    def test_ownership_traversal_collision_atomic_failure_and_unsupported_version(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            context = _context(Path(directory))
            planning = context["analysis_service"].planning()
            plan = planning.create_or_retrieve(context["request"])
            with self.assertRaises(ValueError):
                planning.store.path("../foreign", plan.plan_id)
            with self.assertRaises(ValueError):
                planning.store.path(context["investigation_id"], "plan-../escape")
            path = planning.store.path(context["investigation_id"], plan.plan_id)
            raw = json.loads(path.read_text(encoding="utf-8"))
            raw["outcome"] = "unavailable"
            path.write_text(json.dumps(raw), encoding="utf-8")
            with self.assertRaises(InvestigationIntegrityError):
                planning.store.load(context["investigation_id"], plan.plan_id)

            raw["schema_version"] = 99
            path.write_text(json.dumps(raw), encoding="utf-8")
            with self.assertRaises(InvestigationConflictError):
                planning.store.load(context["investigation_id"], plan.plan_id)

        with tempfile.TemporaryDirectory() as directory:
            context = _context(Path(directory))
            def fail(_path, _value):
                raise OSError("simulated write failure")
            store = PlanStore(context["root"], writer=fail)
            plan = context["analysis_service"].planning().preflight(context["request"])
            with self.assertRaises(OSError):
                store.save(plan)
            self.assertFalse(store.path(context["investigation_id"], plan.plan_id).exists())

    def test_stale_safe_attachment_leaves_recoverable_orphan(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            context = _context(Path(directory))
            planning = context["analysis_service"].planning()
            plan = planning.create_or_retrieve(context["request"])
            stale = MutationToken(
                expected_record_revision=1,
                expected_record_fingerprint="0" * 64,
                expected_index_revision=0,
                expected_index_fingerprint="0" * 64,
            )
            with self.assertRaises(InvestigationConflictError) as raised:
                planning.attach(
                    context["investigation_id"],
                    plan.plan_id,
                    actor=_actor(),
                    token=stale,
                    reason="Attach exact plan",
                )
            self.assertEqual(raised.exception.next_safe_action, "refresh")
            self.assertTrue(planning.store.path(context["investigation_id"], plan.plan_id).is_file())

            result = planning.attach(
                context["investigation_id"],
                plan.plan_id,
                actor=_actor(),
                token=context["token"],
                reason="Attach exact plan",
            )
            record = context["analysis_service"].investigations().inspect(context["investigation_id"])
            reference = record.authority_references[-1]
            self.assertEqual(reference.record_id, plan.plan_id)
            self.assertEqual(reference.semantic_fingerprint, plan.plan_fingerprint)
            self.assertEqual(result.record_revision, context["token"].expected_record_revision + 1)

    def test_concurrent_identical_creates_converge_on_one_plan(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            context = _context(Path(directory))

            def create(_index: int):
                return AnalysisService(context["root"]).planning().create_or_retrieve(
                    context["request"]
                )

            with ThreadPoolExecutor(max_workers=4) as executor:
                plans = list(executor.map(create, range(4)))
            self.assertEqual(len({item.plan_id for item in plans}), 1)
            plan_root = (
                context["root"].resolve()
                / "investigations"
                / context["investigation_id"]
                / "plans"
            )
            self.assertEqual(len(list(plan_root.glob("*/plan.json"))), 1)

    def test_currency_comparison_is_read_only(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            context = _context(Path(directory))
            planning = context["analysis_service"].planning()
            plan = planning.create_or_retrieve(context["request"])
            path = planning.store.path(context["investigation_id"], plan.plan_id)
            before = path.read_bytes()
            self.assertEqual(planning.currency(plan, context["request"]).status, "current")
            self.assertEqual(before, path.read_bytes())

    def test_preflight_never_loads_dataset_or_executes_any_provider(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            context = _context(Path(directory))
            with (
                patch(
                    "f1_telemetry_charts.analysis.workspace._read_snapshot_dataset",
                    side_effect=AssertionError("full dataset loaded"),
                ),
                patch(
                    "f1_telemetry_charts.analysis.publication.materialize_session_spine",
                    side_effect=AssertionError("race provider executed"),
                ),
                patch(
                    "f1_telemetry_charts.analysis.qualifying.materialize_qualifying_results",
                    side_effect=AssertionError("qualifying provider executed"),
                ),
                patch(
                    "f1_telemetry_charts.analysis.practice.materialize_practice_results",
                    side_effect=AssertionError("practice provider executed"),
                ),
            ):
                plan = context["analysis_service"].planning().preflight(context["request"])
            self.assertEqual(plan.outcome, "ready")


class PlanningApiTests(unittest.TestCase):
    def test_bounded_inspection_preflight_create_retrieve_currency_and_attach(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            context = _context(Path(directory))
            client = TestClient(create_app())
            self.assertEqual(
                client.post("/api/analysis/open", json={"path": str(context["root"])}).status_code,
                200,
            )
            capabilities = client.get("/api/analysis/capabilities", params={"limit": 1})
            self.assertEqual(capabilities.status_code, 200, capabilities.text)
            self.assertEqual(len(capabilities.json()["items"]), 1)
            self.assertIsNotNone(capabilities.json()["next_cursor"])

            payload = context["request"].model_dump(mode="json")
            preflight = client.post("/api/analysis/planning/preflight", json=payload)
            self.assertEqual(preflight.status_code, 200, preflight.text)
            self.assertEqual(preflight.json()["outcome"], "ready")
            plan = client.post("/api/analysis/plans", json=payload)
            self.assertEqual(plan.status_code, 200, plan.text)
            plan_id = plan.json()["plan_id"]
            retrieved = client.get(
                f"/api/analysis/investigations/{context['investigation_id']}/plans/{plan_id}"
            )
            self.assertEqual(retrieved.status_code, 200, retrieved.text)
            self.assertEqual(retrieved.json(), plan.json())
            currency = client.post(
                f"/api/analysis/investigations/{context['investigation_id']}/plans/{plan_id}/currency",
                json=payload,
            )
            self.assertEqual(currency.status_code, 200, currency.text)
            self.assertEqual(currency.json()["status"], "current")
            attach = client.post(
                f"/api/analysis/investigations/{context['investigation_id']}/plans/{plan_id}/attach",
                json={
                    "actor_id": "nelson",
                    "reason": "Attach exact plan",
                    "token": context["token"].model_dump(mode="json"),
                },
            )
            self.assertEqual(attach.status_code, 200, attach.text)


def _context(root: Path) -> dict:
    analysis_service = AnalysisService(root)
    analysis = analysis_service.create("Planning")
    analysis = analysis_service.add_session(
        analysis,
        session=SessionConfig(season=2023, event="Bahrain Grand Prix", session="Race"),
        drivers=["VER", "PER"],
        data_cache=DataCacheConfig(
            fixture_path=Path("tests/fixtures/2023_bahrain_race_dataset.json")
        ),
    )
    session = analysis.sessions[0]
    investigation_service = analysis_service.investigations()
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
    return {
        "root": root,
        "analysis_path": root / "analysis.json",
        "analysis_service": analysis_service,
        "investigation_id": record.investigation_id,
        "request": request,
        "token": MutationToken(
            expected_record_revision=created.record_revision,
            expected_record_fingerprint=created.record_fingerprint,
            expected_index_revision=created.index_revision,
            expected_index_fingerprint=created.index_fingerprint,
        ),
    }


def _actor() -> Actor:
    return Actor(kind="human", actor_id="nelson")


def _question(session_id: str) -> QuestionContent:
    provenance = SelectionProvenance(
        origin="analyst",
        confirmed_by="nelson",
        confirmed_at=datetime(2026, 9, 4, tzinfo=timezone.utc),
    )
    return QuestionContent(
        question_text="What was the recorded Race classification?",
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
            SubjectSelection(subject_id="VER", subject_kind="driver", provenance=provenance),
        ),
        intended_use="Recorded classification",
    )


if __name__ == "__main__":
    unittest.main()
