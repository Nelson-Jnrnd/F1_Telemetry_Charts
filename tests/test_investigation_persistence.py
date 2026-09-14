from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from f1_telemetry_charts.analysis.investigations import (
    Actor,
    AuthorityReference,
    InvestigationConflictError,
    InvestigationService,
    InvestigationStore,
    MutationToken,
    QuestionContent,
    SelectionProvenance,
    SessionSelection,
    SubjectSelection,
)
from f1_telemetry_charts.analysis.investigations.serialization import (
    atomic_write_json,
    opaque_id,
)
from f1_telemetry_charts.analysis.workspace import AnalysisService
from f1_telemetry_charts.config.models import SessionConfig


class InvestigationPersistenceTests(unittest.TestCase):
    def test_race_qualifying_and_practice_question_contracts_resolve_sessions(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            analysis_service = AnalysisService(root)
            analysis = analysis_service.create("Session coverage")
            session_definitions = (
                ("R", "race", "Race question"),
                ("Q", "qualifying", "Qualifying question"),
                ("FP2", "practice", "Practice question"),
            )
            session_ids: list[str] = []
            for session_name, _, _ in session_definitions:
                analysis = analysis_service.add_session(
                    analysis,
                    session=SessionConfig(
                        season=2023,
                        event="Bahrain",
                        session=session_name,
                    ),
                    drivers=["HAM", "VER"],
                    load=False,
                )
                session_ids.append(analysis.sessions[-1].session_id)
            service = analysis_service.investigations()
            current = service.list()
            for session_id, (session_name, session_type, title) in zip(
                session_ids, session_definitions, strict=True
            ):
                current = service.create(
                    title=title,
                    actor=_actor(),
                    expected_index_revision=current.index_revision,
                    expected_index_fingerprint=current.index_fingerprint,
                    question=_question(
                        session_id,
                        session_name=session_name,
                        session_type=session_type,
                    ),
                )
            self.assertEqual(len(service.list().items), 3)

    def test_concurrent_creates_with_one_index_token_do_not_last_write_win(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            _, session_id = _analysis(root)
            empty = InvestigationService(root).list()

            def create(title: str):
                try:
                    return InvestigationService(root).create(
                        title=title,
                        actor=_actor(),
                        expected_index_revision=empty.index_revision,
                        expected_index_fingerprint=empty.index_fingerprint,
                        question=_question(session_id),
                    )
                except InvestigationConflictError as exc:
                    return exc

            with ThreadPoolExecutor(max_workers=2) as executor:
                results = list(executor.map(create, ("Concurrent A", "Concurrent B")))
            self.assertEqual(sum(not isinstance(item, Exception) for item in results), 1)
            self.assertEqual(sum(isinstance(item, InvestigationConflictError) for item in results), 1)
            service = InvestigationService(root)
            self.assertEqual(len(service.store.load_index().entries), 1)
            self.assertEqual(service.inspect_integrity().status, "valid")

    def test_multiple_investigations_focus_and_archive_are_independent(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            analysis_service, session_id = _analysis(Path(directory))
            service = analysis_service.investigations()
            empty = service.list()
            first = service.create(
                title="First",
                actor=_actor(),
                expected_index_revision=empty.index_revision,
                expected_index_fingerprint=empty.index_fingerprint,
                question=_question(session_id),
            )
            second = service.create(
                title="Second",
                actor=_actor(),
                expected_index_revision=first.index_revision,
                expected_index_fingerprint=first.index_fingerprint,
                question=_question(session_id, text="What changed during the pit cycle?"),
            )
            focused_first = service.focus(
                first.investigation_id,
                actor=_actor(),
                token=MutationToken(
                    expected_record_revision=first.record_revision,
                    expected_record_fingerprint=first.record_fingerprint,
                    expected_index_revision=second.index_revision,
                    expected_index_fingerprint=second.index_fingerprint,
                ),
            )
            focused_second = service.focus(
                second.investigation_id,
                actor=_actor(),
                token=MutationToken(
                    expected_record_revision=second.record_revision,
                    expected_record_fingerprint=second.record_fingerprint,
                    expected_index_revision=focused_first.index_revision,
                    expected_index_fingerprint=focused_first.index_fingerprint,
                ),
            )
            self.assertEqual(
                service.store.load_index().focused_investigation_id,
                second.investigation_id,
            )
            archived = service.archive(
                second.investigation_id,
                actor=_actor(),
                token=_token(focused_second),
            )
            self.assertIsNone(service.store.load_index().focused_investigation_id)
            self.assertEqual(len(service.list().items), 1)
            self.assertEqual(len(service.list(include_archived=True).items), 2)
            self.assertEqual(archived.next_safe_action, "restore")
            first_page = service.list(include_archived=True, limit=1)
            second_page = service.list(
                include_archived=True,
                cursor=first_page.next_cursor,
                limit=1,
            )
            self.assertEqual(len(first_page.items), 1)
            self.assertEqual(len(second_page.items), 1)
            self.assertNotEqual(
                first_page.items[0].investigation_id,
                second_page.items[0].investigation_id,
            )
            with self.assertRaises(ValueError):
                service.list(limit=201)

    def test_legacy_inspection_does_not_write_and_explicit_create_is_additive(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            analysis_service, session_id = _analysis(Path(directory))
            before = (Path(directory) / "analysis.json").read_bytes()
            service = analysis_service.investigations()

            empty = service.list()

            self.assertEqual(empty.items, ())
            self.assertFalse((Path(directory) / "investigations").exists())
            self.assertEqual(before, (Path(directory) / "analysis.json").read_bytes())

            created = service.create(
                title="Direct gap",
                actor=_actor(),
                expected_index_revision=empty.index_revision,
                expected_index_fingerprint=empty.index_fingerprint,
                question=_question(session_id),
            )

            self.assertTrue(
                (
                    Path(directory)
                    / "investigations"
                    / created.investigation_id
                    / "investigation.json"
                ).is_file()
            )
            self.assertEqual(before, (Path(directory) / "analysis.json").read_bytes())
            self.assertEqual(service.inspect(created.investigation_id).record_revision, 1)

    def test_branching_lifecycle_audit_and_stale_rejection(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            analysis_service, session_id = _analysis(Path(directory))
            service = analysis_service.investigations()
            empty = service.list()
            created = service.create(
                title="Race investigation",
                actor=_actor(),
                expected_index_revision=empty.index_revision,
                expected_index_fingerprint=empty.index_fingerprint,
                question=_question(session_id),
            )
            token = _token(created)
            activated = service.activate(created.investigation_id, actor=_actor(), token=token)
            with self.assertRaises(InvestigationConflictError):
                service.complete(created.investigation_id, actor=_actor(), token=token)

            record = service.inspect(created.investigation_id)
            parent_id = record.current_question_revision_id
            branched = service.add_question_revision(
                created.investigation_id,
                content=_question(session_id, text="How did the gap change after lap 12?"),
                actor=_actor(),
                token=_token(activated),
                revision_reason="Tighten interval",
                parent_question_revision_id=parent_id,
            )
            record = service.inspect(created.investigation_id)
            self.assertEqual(len(record.question_revisions), 2)
            self.assertEqual(record.question_revisions[-1].parent_question_revision_id, parent_id)
            self.assertEqual(len(record.audit_entries), record.record_revision)
            reverted = service.select_current_question_revision(
                created.investigation_id,
                source_question_revision_id=parent_id,
                actor=_actor(),
                token=_token(branched),
                revision_reason="Revert by creating a new branch head",
            )
            record = service.inspect(created.investigation_id)
            self.assertEqual(len(record.question_revisions), 3)
            self.assertEqual(record.question_revisions[-1].parent_question_revision_id, parent_id)
            self.assertNotEqual(record.current_question_revision_id, parent_id)

            completed = service.complete(
                created.investigation_id, actor=_actor(), token=_token(reverted)
            )
            reopened = service.reopen(
                created.investigation_id, actor=_actor(), token=_token(completed)
            )

            archived = service.archive(
                created.investigation_id, actor=_actor(), token=_token(reopened)
            )
            self.assertEqual(service.inspect(created.investigation_id).lifecycle, "archived")
            with self.assertRaises(InvestigationConflictError):
                service.create_hypothesis(
                    created.investigation_id,
                    text="Traffic affected the gap.",
                    linked_question_revision_ids=(record.current_question_revision_id,),
                    actor=_actor(),
                    token=_token(archived),
                    revision_reason="Candidate explanation",
                )
            restored = service.restore(
                created.investigation_id, actor=_actor(), token=_token(archived)
            )
            self.assertEqual(service.inspect(created.investigation_id).lifecycle, "active")
            self.assertEqual(restored.record_revision, archived.record_revision + 1)

    def test_hypothesis_annotation_and_broken_session_reference_are_preserved(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            analysis_service, session_id = _analysis(root)
            service = analysis_service.investigations()
            empty = service.list()
            created = service.create(
                title="Evidence notes",
                actor=_actor(),
                expected_index_revision=empty.index_revision,
                expected_index_fingerprint=empty.index_fingerprint,
                question=_question(session_id),
            )
            question_id = service.inspect(created.investigation_id).current_question_revision_id
            hypothesis = service.create_hypothesis(
                created.investigation_id,
                text="Traffic may explain the observed change.",
                linked_question_revision_ids=(question_id,),
                actor=_actor(),
                token=_token(created),
                revision_reason="Add alternative",
            )
            record = service.inspect(created.investigation_id)
            annotated = service.create_annotation(
                created.investigation_id,
                target_kind="hypothesis",
                target_id=record.hypotheses[0].hypothesis_id,
                text="Do not treat this as causal evidence.",
                actor=_actor(),
                token=_token(hypothesis),
                revision_reason="Analyst caveat",
            )
            self.assertEqual(len(service.inspect(created.investigation_id).annotations), 1)

            analysis = analysis_service.open()
            with self.assertRaises(ValueError):
                analysis_service.remove_session(
                    analysis,
                    session_id,
                    confirm_delete_dependents=True,
                )
            analysis_service.remove_session(
                analysis,
                session_id,
                confirm_delete_dependents=True,
                confirm_break_investigation_references=True,
            )
            reopened = service.inspect(created.investigation_id)
            self.assertEqual(reopened.record_revision, annotated.record_revision)
            self.assertIn(
                "broken_reference",
                {issue.code for issue in service.inspect_integrity().issues},
            )

    def test_chart_removal_uses_injected_authority_dependency_boundary(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            analysis_service, _ = _analysis(root)
            resolver = _AcceptingResolver(dependent_ids=("inv_external_reference",))
            guarded = AnalysisService(root, investigation_authority_resolver=resolver)
            with self.assertRaises(ValueError):
                guarded.remove_chart(guarded.open(), "chart-referenced")
            guarded.remove_chart(
                guarded.open(),
                "chart-referenced",
                confirm_break_investigation_references=True,
            )

    def test_revisioned_hypothesis_annotation_and_typed_reference_are_retained(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            analysis_service, session_id = _analysis(root)
            resolver = _AcceptingResolver()
            service = InvestigationService(root, authority_resolver=resolver)
            empty = service.list()
            created = service.create(
                title="Retained reasoning",
                actor=_actor(),
                expected_index_revision=empty.index_revision,
                expected_index_fingerprint=empty.index_fingerprint,
                question=_question(session_id),
            )
            question_id = service.inspect(created.investigation_id).current_question_revision_id
            hypothesis = service.create_hypothesis(
                created.investigation_id,
                text="The stop changed the direct gap.",
                linked_question_revision_ids=(question_id,),
                actor=_actor(),
                token=_token(created),
                revision_reason="Initial hypothesis",
            )
            hypothesis_id = service.inspect(created.investigation_id).hypotheses[0].hypothesis_id
            revised = service.revise_hypothesis(
                created.investigation_id,
                hypothesis_id,
                text="The observed stop coincided with a direct-gap change.",
                linked_question_revision_ids=(question_id,),
                actor=_actor(),
                token=_token(hypothesis),
                revision_reason="Remove causal wording",
            )
            retired = service.set_hypothesis_lifecycle(
                created.investigation_id,
                hypothesis_id,
                lifecycle="retired",
                actor=_actor(),
                token=_token(revised),
                reason="Retire candidate",
            )
            restored = service.set_hypothesis_lifecycle(
                created.investigation_id,
                hypothesis_id,
                lifecycle="active",
                actor=_actor(),
                token=_token(retired),
                reason="Restore candidate",
            )
            annotation = service.create_annotation(
                created.investigation_id,
                target_kind="hypothesis",
                target_id=hypothesis_id,
                text="Correlation only.",
                actor=_actor(),
                token=_token(restored),
                revision_reason="Add caveat",
            )
            annotation_id = service.inspect(created.investigation_id).annotations[0].annotation_id
            annotation = service.revise_annotation(
                created.investigation_id,
                annotation_id,
                text="Observed association only; no causal claim.",
                actor=_actor(),
                token=_token(annotation),
                revision_reason="Clarify caveat",
            )
            reference = AuthorityReference(
                authority_reference_id=opaque_id("aref"),
                authority_kind="plan",
                record_id="plan_fixture",
                governing_version="SPEC-016-v1",
                semantic_fingerprint="b" * 64,
                question_revision_id=question_id,
                relative_path=(
                    f"investigations/{created.investigation_id}/plans/plan_fixture.json"
                ),
                attached_at=datetime(2026, 9, 4, tzinfo=timezone.utc),
                attached_by=_actor(),
            )
            attached = service.attach_reference(
                created.investigation_id,
                reference=reference,
                actor=_actor(),
                token=_token(annotation),
                reason="Attach exact plan",
            )
            detached = service.detach_reference(
                created.investigation_id,
                reference.authority_reference_id,
                actor=_actor(),
                token=_token(attached),
                reason="Detach superseded navigation link",
            )
            record = service.inspect(created.investigation_id)
            self.assertEqual(len(record.hypotheses[0].revisions), 2)
            self.assertEqual(record.hypotheses[0].lifecycle, "active")
            self.assertEqual(len(record.annotations[0].revisions), 2)
            self.assertEqual(record.authority_references[0].attachment_state, "detached")
            self.assertEqual(len(record.audit_entries), detached.record_revision)

    def test_failed_index_write_leaves_confirmable_orphan_repair(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            _, session_id = _analysis(root)
            calls = 0

            def fail_second(path, value):
                nonlocal calls
                calls += 1
                if calls == 2:
                    raise OSError("injected index failure")
                atomic_write_json(path, value)

            failing = InvestigationService(
                root, store=InvestigationStore(root, writer=fail_second)
            )
            empty = failing.list()
            with self.assertRaises(OSError):
                failing.create(
                    title="Interrupted create",
                    actor=_actor(),
                    expected_index_revision=empty.index_revision,
                    expected_index_fingerprint=empty.index_fingerprint,
                    question=_question(session_id),
                )

            service = InvestigationService(root)
            report = service.inspect_integrity()
            self.assertEqual(report.status, "conflict")
            self.assertIn("orphan_record", {issue.code for issue in report.issues})
            preview = service.repair_previews()[0]
            repaired = service.apply_repair(preview, confirmed=True)
            self.assertEqual(len(repaired.entries), 1)
            self.assertEqual(service.inspect_integrity().status, "valid")

    def test_failed_index_refresh_preserves_new_record_and_requires_repair(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            _, session_id = _analysis(root)
            service = InvestigationService(root)
            empty = service.list()
            created = service.create(
                title="Interrupted update",
                actor=_actor(),
                expected_index_revision=empty.index_revision,
                expected_index_fingerprint=empty.index_fingerprint,
                question=_question(session_id),
            )
            calls = 0

            def fail_second(path, value):
                nonlocal calls
                calls += 1
                if calls == 2:
                    raise OSError("injected index refresh failure")
                atomic_write_json(path, value)

            failing = InvestigationService(
                root, store=InvestigationStore(root, writer=fail_second)
            )
            with self.assertRaises(OSError):
                failing.activate(
                    created.investigation_id,
                    actor=_actor(),
                    token=_token(created),
                )
            repaired_service = InvestigationService(root)
            self.assertEqual(repaired_service.inspect_integrity().status, "conflict")
            preview = next(
                item
                for item in repaired_service.repair_previews()
                if item.action == "refresh_index_entry"
            )
            repaired_service.apply_repair(preview, confirmed=True)
            self.assertEqual(repaired_service.inspect_integrity().status, "valid")
            self.assertEqual(
                repaired_service.inspect(created.investigation_id).lifecycle,
                "active",
            )

    def test_audit_tamper_invalidates_record_fingerprint(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            analysis_service, session_id = _analysis(root)
            service = analysis_service.investigations()
            empty = service.list()
            created = service.create(
                title="Tamper check",
                actor=_actor(),
                expected_index_revision=empty.index_revision,
                expected_index_fingerprint=empty.index_fingerprint,
                question=_question(session_id),
            )
            path = (
                root
                / "investigations"
                / created.investigation_id
                / "investigation.json"
            )
            raw = json.loads(path.read_text(encoding="utf-8"))
            raw["audit_entries"][0]["event_kind"] = "tampered"
            path.write_text(json.dumps(raw), encoding="utf-8")
            self.assertEqual(service.inspect_integrity().status, "conflict")

    def test_newer_sidecar_version_does_not_block_legacy_analysis_open(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            analysis_service, _ = _analysis(root)
            sidecar = root / "investigations"
            sidecar.mkdir()
            (sidecar / "index.json").write_text(
                json.dumps({"schema_version": 99}), encoding="utf-8"
            )

            self.assertEqual(analysis_service.open().name, "Test Analysis")
            self.assertEqual(
                analysis_service.investigations().inspect_integrity().status,
                "unsupported",
            )

    def test_sidecar_relocates_with_analysis_and_rejects_path_traversal(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source"
            destination = root / "destination"
            analysis_service, session_id = _analysis(source)
            service = analysis_service.investigations()
            empty = service.list()
            created = service.create(
                title="Portable investigation",
                actor=_actor(),
                expected_index_revision=empty.index_revision,
                expected_index_fingerprint=empty.index_fingerprint,
                question=_question(session_id),
            )
            shutil.copytree(source, destination)
            relocated = AnalysisService(destination).investigations()
            self.assertEqual(
                relocated.inspect(created.investigation_id).record_fingerprint,
                created.record_fingerprint,
            )
            with self.assertRaises(ValueError):
                relocated.store.load_orphan("../analysis.json")

    def test_sidecar_symlink_cannot_escape_analysis_root(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "analysis"
            outside = Path(directory) / "outside"
            _analysis(root)
            outside.mkdir()
            try:
                (root / "investigations").symlink_to(outside, target_is_directory=True)
            except OSError as exc:
                self.skipTest(f"Directory symlinks unavailable: {exc}")
            with self.assertRaises(ValueError):
                InvestigationService(root).list()


def _analysis(root: Path) -> tuple[AnalysisService, str]:
    service = AnalysisService(root)
    analysis = service.create("Test Analysis")
    analysis = service.add_session(
        analysis,
        session=SessionConfig(season=2023, event="Bahrain", session="R"),
        drivers=["HAM", "VER"],
        name="Bahrain Race",
        load=False,
    )
    return service, analysis.sessions[0].session_id


def _actor() -> Actor:
    return Actor(kind="human", actor_id="nelson")


def _question(
    session_id: str,
    *,
    text: str = "How did the direct gap change?",
    session_name: str = "R",
    session_type: str = "race",
) -> QuestionContent:
    provenance = SelectionProvenance(
        origin="analyst",
        confirmed_by="nelson",
        confirmed_at=datetime(2026, 9, 4, tzinfo=timezone.utc),
    )
    return QuestionContent(
        question_text=text,
        requested_answer_mode="descriptive",
        sessions=(
            SessionSelection(
                session_id=session_id,
                event_year=2023,
                event_name="Bahrain",
                session_name=session_name,
                competitive_session_type=session_type,
                provenance=provenance,
            ),
        ),
        focal_subjects=(
            SubjectSelection(
                subject_id="HAM", subject_kind="driver", provenance=provenance
            ),
        ),
        comparison_subjects=(
            SubjectSelection(
                subject_id="VER", subject_kind="driver", provenance=provenance
            ),
        ),
        intended_use="Analyst comparison",
    )


def _token(result) -> MutationToken:
    return MutationToken(
        expected_record_revision=result.record_revision,
        expected_record_fingerprint=result.record_fingerprint,
        expected_index_revision=result.index_revision,
        expected_index_fingerprint=result.index_fingerprint,
    )


class _AcceptingResolver:
    def __init__(self, dependent_ids=()):
        self.dependent_ids = dependent_ids

    def validate_reference(self, reference, analysis_id: str) -> bool:
        return reference.record_id == "plan_fixture"

    def dependent_investigations(self, object_kind, object_id, analysis_id):
        return self.dependent_ids


if __name__ == "__main__":
    unittest.main()
