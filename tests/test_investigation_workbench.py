from __future__ import annotations

import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from f1_telemetry_charts.analysis.investigations import (
    Actor,
    CompatibilityOutcome,
    EvidenceComparisonBasis,
    EvidenceItem,
    EvidenceScopeRevision,
    EvidenceScopeSelection,
    EvidenceService,
    GapProposalRule,
    GapProposalRuleRegistry,
    MutationToken,
    PlanningGoal,
    PlanningRequest,
    QuestionContent,
    SelectionProvenance,
    SessionSelection,
    SnapshotMetadata,
    SubjectSelection,
    bounded_review_allows,
    workbench_mutation_action,
    workbench_permissions,
)
from f1_telemetry_charts.analysis.investigations.evidence_models import (
    EvidenceSourceReference,
    evidence_item_payload,
)
from f1_telemetry_charts.analysis.investigations.serialization import semantic_fingerprint
from f1_telemetry_charts.analysis.workspace import AnalysisService
from f1_telemetry_charts.config.models import DataCacheConfig, SessionConfig
from f1_telemetry_charts.data import SessionDataset
from f1_telemetry_charts.ui.server import create_app


class WorkbenchPolicyTests(unittest.TestCase):
    def test_bounded_review_allows_only_relationship_review_and_run_cancel(self) -> None:
        permissions = workbench_permissions("bounded_review")
        allowed = {item.action for item in permissions if item.allowed}
        self.assertEqual(allowed, {"review_relationship", "cancel_run"})
        self.assertTrue(bounded_review_allows("review_relationship"))
        self.assertTrue(bounded_review_allows("cancel_run"))
        self.assertFalse(bounded_review_allows("save_question_revision"))
        self.assertTrue(
            all(item.reason == "Desktop action" for item in permissions if not item.allowed)
        )

    def test_current_mutation_routes_map_to_the_permission_boundary(self) -> None:
        self.assertEqual(
            workbench_mutation_action(
                "POST", "/api/analysis/investigations/inv_123/runs/run_123/cancel"
            ),
            "cancel_run",
        )
        self.assertEqual(
            workbench_mutation_action(
                "POST",
                "/api/analysis/investigations/inv_123/evidence/relationships/rel_123/review",
            ),
            "review_relationship",
        )
        self.assertEqual(
            workbench_mutation_action(
                "POST", "/api/analysis/investigations/inv_123/focus"
            ),
            "focus_investigation",
        )
        self.assertEqual(
            workbench_mutation_action(
                "POST", "/api/analysis/investigations/inv_123/questions"
            ),
            "save_question_revision",
        )
        self.assertEqual(
            workbench_mutation_action(
                "POST",
                "/api/analysis/investigations/inv_123/questions/select-current",
            ),
            "select_question_revision",
        )
        self.assertEqual(
            workbench_mutation_action(
                "POST", "/api/analysis/investigations/repairs/apply"
            ),
            "repair_investigation",
        )
        self.assertEqual(
            workbench_mutation_action(
                "POST",
                "/api/analysis/investigations/inv_123/evidence/evaluations/eval-123/gap-proposals",
            ),
            "generate_gap_proposals",
        )
        self.assertEqual(
            workbench_mutation_action(
                "POST",
                "/api/analysis/investigations/inv_123/evidence/proposal-sets/set/proposals/proposal/accept",
            ),
            "use_gap_proposal",
        )
        self.assertEqual(
            workbench_mutation_action(
                "POST", "/api/analysis/investigations/inv_123/hypotheses"
            ),
            "create_hypothesis",
        )
        self.assertEqual(
            workbench_mutation_action(
                "POST", "/api/analysis/investigations/inv_123/hypotheses/hyp_123"
            ),
            "revise_hypothesis",
        )
        self.assertEqual(
            workbench_mutation_action(
                "POST",
                "/api/analysis/investigations/inv_123/hypotheses/hyp_123/retire",
            ),
            "change_hypothesis_lifecycle",
        )
        self.assertEqual(
            workbench_mutation_action(
                "POST", "/api/analysis/investigations/inv_123/annotations"
            ),
            "create_annotation",
        )
        self.assertEqual(
            workbench_mutation_action(
                "POST", "/api/analysis/investigations/inv_123/annotations/ann_123"
            ),
            "revise_annotation",
        )
        self.assertEqual(
            workbench_mutation_action(
                "POST",
                "/api/analysis/investigations/inv_123/annotations/ann_123/archive",
            ),
            "change_annotation_lifecycle",
        )
        self.assertEqual(
            workbench_mutation_action(
                "POST",
                "/api/analysis/investigations/inv_123/planning/preflight",
            ),
            "preflight_plan",
        )
        self.assertEqual(
            workbench_mutation_action("POST", "/api/analysis/plans"),
            "create_plan",
        )
        self.assertEqual(
            workbench_mutation_action(
                "POST", "/api/analysis/investigations/inv_123/plans/plan_123/attach"
            ),
            "attach_authority",
        )
        self.assertEqual(
            workbench_mutation_action(
                "POST", "/api/analysis/investigations/inv_123/plans/plan_123/runs"
            ),
            "start_run",
        )
        self.assertEqual(
            workbench_mutation_action(
                "POST",
                "/api/analysis/investigations/inv_123/stages/scope/confirmation",
            ),
            "preview_scope",
        )
        self.assertEqual(
            workbench_mutation_action(
                "POST", "/api/analysis/investigations/inv_123/evidence/scopes"
            ),
            "create_scope_revision",
        )
        self.assertIsNone(
            workbench_mutation_action(
                "POST",
                "/api/analysis/investigations/inv_123/plans/plan_123/currency",
            )
        )
        self.assertIsNone(
            workbench_mutation_action(
                "GET", "/api/analysis/investigations/inv_123/stages/question"
            )
        )
        self.assertEqual(
            workbench_mutation_action(
                "POST", "/api/analysis/investigation-results/cleanup"
            ),
            "cleanup_results",
        )
        self.assertEqual(
            workbench_mutation_action(
                "POST", "/api/analysis/investigations/inv_123/runs/run_123/retry"
            ),
            "retry_run",
        )
        self.assertEqual(
            workbench_mutation_action(
                "POST", "/api/analysis/investigations/inv_123/runs/run_123/recover"
            ),
            "recover_run",
        )
        self.assertEqual(
            workbench_mutation_action(
                "POST", "/api/analysis/investigations/inv_123/runs/run_123/attach"
            ),
            "attach_run",
        )

    def test_every_mutation_action_obeys_the_bounded_review_boundary_without_writing(self) -> None:
        routes = {
            "create_investigation": "/api/analysis/investigations",
            "focus_investigation": "/api/analysis/investigations/inv/focus",
            "change_lifecycle": "/api/analysis/investigations/inv/lifecycle/activate",
            "repair_investigation": "/api/analysis/investigations/repairs/apply",
            "save_question_revision": "/api/analysis/investigations/inv/questions",
            "select_question_revision": "/api/analysis/investigations/inv/questions/select-current",
            "create_hypothesis": "/api/analysis/investigations/inv/hypotheses",
            "revise_hypothesis": "/api/analysis/investigations/inv/hypotheses/hyp",
            "change_hypothesis_lifecycle": "/api/analysis/investigations/inv/hypotheses/hyp/retire",
            "create_annotation": "/api/analysis/investigations/inv/annotations",
            "revise_annotation": "/api/analysis/investigations/inv/annotations/ann",
            "change_annotation_lifecycle": "/api/analysis/investigations/inv/annotations/ann/archive",
            "attach_authority": "/api/analysis/investigations/inv/plans/plan/attach",
            "detach_authority": "/api/analysis/investigations/inv/references/ref/detach",
            "preflight_plan": "/api/analysis/investigations/inv/planning/preflight",
            "create_plan": "/api/analysis/plans",
            "start_run": "/api/analysis/investigations/inv/plans/plan/runs",
            "cancel_run": "/api/analysis/investigations/inv/runs/run/cancel",
            "retry_run": "/api/analysis/investigations/inv/runs/run/retry",
            "recover_run": "/api/analysis/investigations/inv/runs/run/recover",
            "attach_run": "/api/analysis/investigations/inv/runs/run/attach",
            "cleanup_results": "/api/analysis/investigation-results/cleanup",
            "refresh_evidence": "/api/analysis/investigations/inv/evidence/refresh",
            "create_evaluation_target": "/api/analysis/investigations/inv/evidence/targets",
            "create_relationship": "/api/analysis/investigations/inv/evidence/relationships/manual",
            "review_relationship": "/api/analysis/investigations/inv/evidence/relationships/rel/review",
            "record_evaluation": "/api/analysis/investigations/inv/evidence/evaluations",
            "create_gap": "/api/analysis/investigations/inv/evidence/gaps",
            "generate_gap_proposals": "/api/analysis/investigations/inv/evidence/evaluations/eval/gap-proposals",
            "stop_gap": "/api/analysis/investigations/inv/evidence/gaps/gap/stop",
            "use_gap_proposal": "/api/analysis/investigations/inv/evidence/proposal-sets/set/proposals/proposal/accept",
            "preview_scope": "/api/analysis/investigations/inv/stages/scope/confirmation",
            "create_scope_revision": "/api/analysis/investigations/inv/evidence/scopes",
            "desktop_only_mutation": "/api/analysis/investigations/inv/unknown-future-mutation",
        }
        permissions = workbench_permissions("bounded_review")
        self.assertEqual(set(routes), {item.action for item in permissions})
        client = TestClient(create_app())
        for action, route in routes.items():
            with self.subTest(action=action):
                self.assertEqual(workbench_mutation_action("POST", route), action)
                response = client.post(
                    route,
                    headers={"X-Workbench-Mode": "bounded_review"},
                    json={},
                )
                if action in {"cancel_run", "review_relationship"}:
                    self.assertNotEqual(response.json().get("code"), "unsupported_mode")
                else:
                    self.assertEqual(response.status_code, 403, response.text)
                    self.assertEqual(response.json()["code"], "unsupported_mode")
                    self.assertEqual(response.json()["action"], action)


class QuestionStageApiTests(unittest.TestCase):
    def test_question_stage_is_bounded_ordered_and_side_effect_free(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            context = _context(Path(directory))
            client = TestClient(create_app())
            self.assertEqual(
                client.post(
                    "/api/analysis/open", json={"path": str(context["root"])}
                ).status_code,
                200,
            )
            before_record = context["record_path"].read_bytes()
            before_index = context["index_path"].read_bytes()

            response = client.get(
                f"/api/analysis/investigations/{context['investigation_id']}/stages/question",
                params={"mode": "bounded_review", "limit": 1},
            )
            self.assertEqual(response.status_code, 200, response.text)
            payload = response.json()
            self.assertFalse(payload["focused"])
            self.assertEqual(payload["mode"], "bounded_review")
            self.assertEqual(payload["current_question"]["revision_number"], 1)
            self.assertEqual(payload["question_history_total"], 1)
            self.assertIsNone(payload["next_cursor"])
            self.assertEqual(
                [item["order"] for item in payload["templates"]],
                [1, 2, 3, 4, 5, 6],
            )
            self.assertEqual(before_record, context["record_path"].read_bytes())
            self.assertEqual(before_index, context["index_path"].read_bytes())

    def test_bounded_review_rejects_desktop_mutation_without_writing(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            context = _context(Path(directory))
            client = TestClient(create_app())
            self.assertEqual(
                client.post(
                    "/api/analysis/open", json={"path": str(context["root"])}
                ).status_code,
                200,
            )
            before = context["index_path"].read_bytes()
            response = client.post(
                f"/api/analysis/investigations/{context['investigation_id']}/focus",
                headers={"X-Workbench-Mode": "bounded_review"},
                json={},
            )
            self.assertEqual(response.status_code, 403, response.text)
            self.assertEqual(response.json()["code"], "unsupported_mode")
            self.assertEqual(response.json()["action"], "focus_investigation")
            self.assertEqual(before, context["index_path"].read_bytes())

    def test_bounded_review_rejects_create_and_lifecycle_without_writing(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            context = _context(Path(directory))
            client = TestClient(create_app())
            self.assertEqual(
                client.post(
                    "/api/analysis/open", json={"path": str(context["root"])}
                ).status_code,
                200,
            )
            before = {
                path.relative_to(context["root"]): path.read_bytes()
                for path in context["root"].rglob("*")
                if path.is_file()
            }

            create_response = client.post(
                "/api/analysis/investigations",
                headers={"X-Workbench-Mode": "bounded_review"},
                json={
                    "title": "Denied narrow draft",
                    "actor_id": "nelson",
                    "expected_index_revision": context["token"].expected_index_revision,
                    "expected_index_fingerprint": context["token"].expected_index_fingerprint,
                },
            )
            self.assertEqual(create_response.status_code, 403)
            self.assertEqual(
                create_response.json()["action"], "create_investigation"
            )

            lifecycle_response = client.post(
                f"/api/analysis/investigations/{context['investigation_id']}/lifecycle/activate",
                headers={"X-Workbench-Mode": "bounded_review"},
                json={
                    "actor_id": "nelson",
                    "reason": "Denied narrow activation",
                    "token": context["token"].model_dump(mode="json"),
                },
            )
            self.assertEqual(lifecycle_response.status_code, 403)
            self.assertEqual(
                lifecycle_response.json()["action"], "change_lifecycle"
            )
            question_select_response = client.post(
                f"/api/analysis/investigations/{context['investigation_id']}/questions/select-current",
                headers={"X-Workbench-Mode": "bounded_review"},
                json={},
            )
            self.assertEqual(question_select_response.status_code, 403)
            self.assertEqual(
                question_select_response.json()["action"], "select_question_revision"
            )
            repair_response = client.post(
                "/api/analysis/investigations/repairs/apply",
                headers={"X-Workbench-Mode": "bounded_review"},
                json={},
            )
            self.assertEqual(repair_response.status_code, 403)
            self.assertEqual(repair_response.json()["action"], "repair_investigation")
            after = {
                path.relative_to(context["root"]): path.read_bytes()
                for path in context["root"].rglob("*")
                if path.is_file()
            }
            self.assertEqual(after, before)

    def test_question_revision_requires_exact_confirmation_and_preserves_history(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            context = _context(Path(directory))
            client = TestClient(create_app())
            self.assertEqual(
                client.post(
                    "/api/analysis/open", json={"path": str(context["root"])}
                ).status_code,
                200,
            )
            stage_url = (
                f"/api/analysis/investigations/{context['investigation_id']}"
                "/stages/question"
            )
            stage = client.get(stage_url).json()
            listed = client.get(
                "/api/analysis/investigations", params={"include_archived": True}
            ).json()
            original = stage["current_question"]
            revised_content = {
                **original["content"],
                "question_text": "What recorded events accompanied VER's revised race?",
            }
            request = {
                "actor_id": "workbench-user",
                "reason": "Clarify the investigated chronology",
                "content": revised_content,
                "parent_question_revision_id": original["question_revision_id"],
                "token": {
                    "expected_record_revision": stage["investigation"]["record_revision"],
                    "expected_record_fingerprint": stage["investigation"][
                        "record_fingerprint"
                    ],
                    "expected_index_revision": listed["index_revision"],
                    "expected_index_fingerprint": listed["index_fingerprint"],
                },
            }
            mutation_url = (
                f"/api/analysis/investigations/{context['investigation_id']}/questions"
            )
            revised = client.post(
                mutation_url,
                headers={"X-Workbench-Mode": "desktop_authoring"},
                json=request,
            )
            self.assertEqual(revised.status_code, 200, revised.text)
            after = client.get(stage_url).json()
            self.assertEqual(after["question_history_total"], 2)
            self.assertEqual(after["current_question"]["revision_number"], 2)
            self.assertEqual(
                after["current_question"]["parent_question_revision_id"],
                original["question_revision_id"],
            )
            self.assertEqual(
                after["current_question"]["content"]["question_text"],
                revised_content["question_text"],
            )
            self.assertEqual(
                {item["question_revision_id"] for item in after["question_history"]},
                {
                    original["question_revision_id"],
                    after["current_question"]["question_revision_id"],
                },
            )

            before_stale = context["record_path"].read_bytes()
            stale = client.post(
                mutation_url,
                headers={"X-Workbench-Mode": "desktop_authoring"},
                json=request,
            )
            self.assertEqual(stale.status_code, 409, stale.text)
            self.assertEqual(stale.json()["next_safe_action"], "refresh")
            self.assertEqual(before_stale, context["record_path"].read_bytes())

            current_stage = client.get(stage_url).json()
            current_index = client.get(
                "/api/analysis/investigations", params={"include_archived": True}
            ).json()
            reframed = client.post(
                mutation_url,
                headers={"X-Workbench-Mode": "desktop_authoring"},
                json={
                    "actor_id": "workbench-user",
                    "reason": "Reframe from the initial revision",
                    "content": original["content"],
                    "parent_question_revision_id": original[
                        "question_revision_id"
                    ],
                    "token": {
                        "expected_record_revision": current_stage["investigation"][
                            "record_revision"
                        ],
                        "expected_record_fingerprint": current_stage[
                            "investigation"
                        ]["record_fingerprint"],
                        "expected_index_revision": current_index["index_revision"],
                        "expected_index_fingerprint": current_index[
                            "index_fingerprint"
                        ],
                    },
                },
            )
            self.assertEqual(reframed.status_code, 200, reframed.text)
            reframe_stage = client.get(stage_url).json()
            self.assertEqual(reframe_stage["question_history_total"], 3)
            self.assertEqual(
                reframe_stage["current_question"]["parent_question_revision_id"],
                original["question_revision_id"],
            )

            current_index = client.get(
                "/api/analysis/investigations", params={"include_archived": True}
            ).json()
            restored = client.post(
                f"/api/analysis/investigations/{context['investigation_id']}/questions/select-current",
                headers={"X-Workbench-Mode": "desktop_authoring"},
                json={
                    "actor_id": "workbench-user",
                    "reason": "Restore the original Question unchanged",
                    "source_question_revision_id": original["question_revision_id"],
                    "token": {
                        "expected_record_revision": reframe_stage["investigation"][
                            "record_revision"
                        ],
                        "expected_record_fingerprint": reframe_stage[
                            "investigation"
                        ]["record_fingerprint"],
                        "expected_index_revision": current_index["index_revision"],
                        "expected_index_fingerprint": current_index[
                            "index_fingerprint"
                        ],
                    },
                },
            )
            self.assertEqual(restored.status_code, 200, restored.text)
            restored_stage = client.get(stage_url).json()
            self.assertEqual(restored_stage["question_history_total"], 4)
            self.assertEqual(
                restored_stage["current_question"]["parent_question_revision_id"],
                original["question_revision_id"],
            )
            self.assertEqual(
                restored_stage["current_question"]["content"], original["content"]
            )

    def test_catalogue_proposal_is_confirmed_before_separate_question_save(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            context = _context(Path(directory))
            client = TestClient(create_app())
            self.assertEqual(
                client.post(
                    "/api/analysis/open", json={"path": str(context["root"])}
                ).status_code,
                200,
            )
            before_record = context["record_path"].read_bytes()
            before_index = context["index_path"].read_bytes()
            proposal = client.post(
                "/api/analysis/question-catalogue/proposals",
                json={
                    "template_id": "f1.race.direct-gap-interval",
                    "template_version": 1,
                    "competitive_session_type": "race",
                    "claim_kind": "comparative",
                    "parameter_values": [
                        {
                            "name": name,
                            "value": value,
                            "confirmed": True,
                            "confirmation_id": f"confirm-{name}",
                        }
                        for name, value in (
                            ("focal_driver", "VER"),
                            ("reference_driver", "PER"),
                            ("start_lap", 10),
                            ("end_lap", 20),
                        )
                    ],
                },
            )
            self.assertEqual(proposal.status_code, 200, proposal.text)
            self.assertEqual(proposal.json()["state"], "ready")
            self.assertEqual(before_record, context["record_path"].read_bytes())
            self.assertEqual(before_index, context["index_path"].read_bytes())

            stage = client.get(
                f"/api/analysis/investigations/{context['investigation_id']}/stages/question"
            ).json()
            listed = client.get(
                "/api/analysis/investigations", params={"include_archived": True}
            ).json()
            content = {
                **stage["current_question"]["content"],
                "catalogue_template_id": "f1.race.direct-gap-interval",
                "catalogue_template_version": "1",
            }
            saved = client.post(
                f"/api/analysis/investigations/{context['investigation_id']}/questions",
                headers={"X-Workbench-Mode": "desktop_authoring"},
                json={
                    "actor_id": "workbench-user",
                    "reason": "Use Direct gap over an interval",
                    "content": content,
                    "parent_question_revision_id": stage["current_question"][
                        "question_revision_id"
                    ],
                    "token": {
                        "expected_record_revision": stage["investigation"][
                            "record_revision"
                        ],
                        "expected_record_fingerprint": stage["investigation"][
                            "record_fingerprint"
                        ],
                        "expected_index_revision": listed["index_revision"],
                        "expected_index_fingerprint": listed["index_fingerprint"],
                    },
                },
            )
            self.assertEqual(saved.status_code, 200, saved.text)
            after = client.get(
                f"/api/analysis/investigations/{context['investigation_id']}/stages/question"
            ).json()
            self.assertEqual(after["question_history_total"], 2)
            self.assertEqual(
                after["current_question"]["content"]["catalogue_template_id"],
                "f1.race.direct-gap-interval",
            )
            explore = context["service"].workbench().explore_stage(
                context["investigation_id"]
            )
            self.assertEqual(explore.plan_total, 0)
            self.assertEqual(explore.run_total, 0)

    def test_first_custom_question_has_no_inferred_catalogue_mapping(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            context = _context(Path(directory))
            investigations = context["service"].investigations()
            index = investigations.list(include_archived=True)
            created = investigations.create(
                title="Unframed investigation",
                actor=Actor(kind="human", actor_id="nelson"),
                expected_index_revision=index.index_revision,
                expected_index_fingerprint=index.index_fingerprint,
            )
            client = TestClient(create_app())
            self.assertEqual(
                client.post(
                    "/api/analysis/open", json={"path": str(context["root"])}
                ).status_code,
                200,
            )
            stage_url = (
                f"/api/analysis/investigations/{created.investigation_id}/stages/question"
            )
            stage = client.get(stage_url).json()
            listed = client.get(
                "/api/analysis/investigations", params={"include_archived": True}
            ).json()
            self.assertIsNone(stage["current_question"])
            content = context["question"].content.model_copy(
                update={
                    "question_text": "Compare the direct gap over laps 10 to 20",
                    "catalogue_template_id": None,
                    "catalogue_template_version": None,
                }
            ).model_dump(mode="json")
            response = client.post(
                f"/api/analysis/investigations/{created.investigation_id}/questions",
                headers={"X-Workbench-Mode": "desktop_authoring"},
                json={
                    "actor_id": "workbench-user",
                    "reason": "Create custom Question",
                    "content": content,
                    "parent_question_revision_id": None,
                    "token": {
                        "expected_record_revision": stage["investigation"][
                            "record_revision"
                        ],
                        "expected_record_fingerprint": stage["investigation"][
                            "record_fingerprint"
                        ],
                        "expected_index_revision": listed["index_revision"],
                        "expected_index_fingerprint": listed["index_fingerprint"],
                    },
                },
            )
            self.assertEqual(response.status_code, 200, response.text)
            after = client.get(stage_url).json()
            self.assertEqual(after["current_question"]["revision_number"], 1)
            self.assertIsNone(after["current_question"]["parent_question_revision_id"])
            self.assertIsNone(
                after["current_question"]["content"]["catalogue_template_id"]
            )

    def test_bounded_review_rejects_question_revision_before_validation(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            context = _context(Path(directory))
            client = TestClient(create_app())
            self.assertEqual(
                client.post(
                    "/api/analysis/open", json={"path": str(context["root"])}
                ).status_code,
                200,
            )
            before = context["record_path"].read_bytes()
            response = client.post(
                f"/api/analysis/investigations/{context['investigation_id']}/questions",
                headers={"X-Workbench-Mode": "bounded_review"},
                json={},
            )
            self.assertEqual(response.status_code, 403, response.text)
            self.assertEqual(response.json()["action"], "save_question_revision")
            self.assertEqual(before, context["record_path"].read_bytes())


class AnalystNotePanelApiTests(unittest.TestCase):
    def test_notes_are_bounded_revisioned_exact_and_read_only(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            context = _context(Path(directory))
            investigations = context["service"].investigations()
            investigations.create_annotation(
                context["investigation_id"],
                target_kind="investigation",
                target_id=context["investigation_id"],
                text="Check the safety-car timing.",
                actor=Actor(kind="human", actor_id="nelson"),
                token=_current_token(context),
                revision_reason="Record analyst context",
            )
            annotation_id = investigations.inspect(
                context["investigation_id"]
            ).annotations[0].annotation_id
            investigations.revise_annotation(
                context["investigation_id"],
                annotation_id,
                text="Check the safety-car timing against the pit window.",
                actor=Actor(kind="human", actor_id="nelson"),
                token=_current_token(context),
                revision_reason="Clarify the comparison",
            )
            investigations.set_annotation_lifecycle(
                context["investigation_id"],
                annotation_id,
                lifecycle="archived",
                actor=Actor(kind="human", actor_id="nelson"),
                token=_current_token(context),
                reason="Retain as completed context",
            )
            investigations.create_annotation(
                context["investigation_id"],
                target_kind="question_revision",
                target_id=context["question"].question_revision_id,
                text="Keep the answer factual.",
                actor=Actor(kind="human", actor_id="nelson"),
                token=_current_token(context),
                revision_reason="Record answer constraint",
            )

            client = TestClient(create_app())
            self.assertEqual(
                client.post(
                    "/api/analysis/open", json={"path": str(context["root"])}
                ).status_code,
                200,
            )
            before = {
                path.relative_to(context["root"]): path.read_bytes()
                for path in context["root"].rglob("*")
                if path.is_file()
            }
            url = (
                f"/api/analysis/investigations/{context['investigation_id']}"
                "/stages/analyst-notes"
            )
            response = client.get(
                url,
                params={"mode": "bounded_review", "note_limit": 1, "target_limit": 1},
            )
            self.assertEqual(response.status_code, 200, response.text)
            payload = response.json()
            self.assertEqual(payload["mode"], "bounded_review")
            self.assertEqual(payload["note_total"], 2)
            self.assertEqual(len(payload["notes"]), 1)
            self.assertIsNotNone(payload["next_note_cursor"])
            self.assertGreaterEqual(payload["target_total"], 2)
            self.assertEqual(len(payload["targets"]), 1)
            self.assertIsNotNone(payload["next_target_cursor"])
            create_permission = next(
                item for item in payload["permissions"]
                if item["action"] == "create_annotation"
            )
            self.assertFalse(create_permission["allowed"])
            self.assertEqual(create_permission["reason"], "Desktop action")

            full = client.get(url, params={"note_limit": 50, "target_limit": 50})
            self.assertEqual(full.status_code, 200, full.text)
            note = next(
                item for item in full.json()["notes"]
                if item["annotation"]["annotation_id"] == annotation_id
            )
            self.assertEqual(note["annotation"]["lifecycle"], "archived")
            self.assertEqual(len(note["annotation"]["revisions"]), 2)
            self.assertEqual(note["current_revision"]["revision_number"], 2)
            self.assertEqual(note["target"]["target_kind"], "investigation")
            self.assertEqual(note["target"]["target_id"], context["investigation_id"])
            self.assertEqual(
                before,
                {
                    path.relative_to(context["root"]): path.read_bytes()
                    for path in context["root"].rglob("*")
                    if path.is_file()
                },
            )

    def test_bounded_review_rejects_note_mutation_without_writing(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            context = _context(Path(directory))
            client = TestClient(create_app())
            self.assertEqual(
                client.post(
                    "/api/analysis/open", json={"path": str(context["root"])}
                ).status_code,
                200,
            )
            before = {
                path.relative_to(context["root"]): path.read_bytes()
                for path in context["root"].rglob("*")
                if path.is_file()
            }
            response = client.post(
                f"/api/analysis/investigations/{context['investigation_id']}/annotations",
                headers={"X-Workbench-Mode": "bounded_review"},
                json={
                    "actor_id": "nelson",
                    "reason": "Should be rejected",
                    "target_kind": "investigation",
                    "target_id": context["investigation_id"],
                    "text": "Do not persist this note.",
                    "token": _current_token(context).model_dump(mode="json"),
                },
            )
            self.assertEqual(response.status_code, 403, response.text)
            self.assertEqual(response.json()["action"], "create_annotation")
            self.assertEqual(response.json()["next_safe_action"], "desktop_action")
            self.assertEqual(
                before,
                {
                    path.relative_to(context["root"]): path.read_bytes()
                    for path in context["root"].rglob("*")
                    if path.is_file()
                },
            )


class ExploreStageApiTests(unittest.TestCase):
    def test_current_question_preflight_composes_exact_context_without_writing(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            context = _context(Path(directory))
            client = TestClient(create_app())
            self.assertEqual(
                client.post(
                    "/api/analysis/open", json={"path": str(context["root"])}
                ).status_code,
                200,
            )
            before = {
                path.relative_to(context["root"]): path.read_bytes()
                for path in context["root"].rglob("*")
                if path.is_file()
            }

            response = client.post(
                f"/api/analysis/investigations/{context['investigation_id']}/planning/preflight",
                headers={"X-Workbench-Mode": "desktop_authoring"},
                json={
                    "goals": [
                        {
                            "goal_id": "classification",
                            "result_type": "race_classification",
                            "result_schema_version": 1,
                            "session_id": context["session"].session_id,
                            "origin": "analyst_selection",
                        }
                    ]
                },
            )

            self.assertEqual(response.status_code, 200, response.text)
            payload = response.json()
            self.assertEqual(payload["outcome"], "ready")
            self.assertEqual(
                payload["question_revision_id"],
                context["question"].question_revision_id,
            )
            self.assertEqual(
                payload["question_fingerprint"],
                context["question"].question_fingerprint,
            )
            snapshot = payload["planning_request"]["snapshots"][0]
            self.assertEqual(snapshot["session_id"], context["session"].session_id)
            self.assertEqual(
                snapshot["snapshot_id"], context["session"].snapshot.snapshot_id
            )
            after = {
                path.relative_to(context["root"]): path.read_bytes()
                for path in context["root"].rglob("*")
                if path.is_file()
            }
            self.assertEqual(before, after)

            bounded = client.post(
                f"/api/analysis/investigations/{context['investigation_id']}/planning/preflight",
                headers={"X-Workbench-Mode": "bounded_review"},
                json={},
            )
            self.assertEqual(bounded.status_code, 403, bounded.text)
            self.assertEqual(bounded.json()["action"], "preflight_plan")
            self.assertEqual(before, {
                path.relative_to(context["root"]): path.read_bytes()
                for path in context["root"].rglob("*")
                if path.is_file()
            })

    def test_current_question_preflight_rejects_a_session_outside_the_brief(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            context = _context(Path(directory))
            client = TestClient(create_app())
            self.assertEqual(
                client.post(
                    "/api/analysis/open", json={"path": str(context["root"])}
                ).status_code,
                200,
            )
            response = client.post(
                f"/api/analysis/investigations/{context['investigation_id']}/planning/preflight",
                json={
                    "goals": [
                        {
                            "goal_id": "classification",
                            "result_type": "race_classification",
                            "result_schema_version": 1,
                            "session_id": "session-outside-question",
                            "origin": "analyst_selection",
                        }
                    ]
                },
            )
            self.assertEqual(response.status_code, 422, response.text)
            self.assertIn("current Question", response.text)

    def test_plan_creation_and_attachment_are_separate_desktop_actions(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            context = _context(Path(directory))
            client = TestClient(create_app())
            self.assertEqual(
                client.post(
                    "/api/analysis/open", json={"path": str(context["root"])}
                ).status_code,
                200,
            )
            request = _planning_request(context).model_dump(mode="json")
            record_before = context["record_path"].read_bytes()

            blocked = client.post(
                "/api/analysis/plans",
                headers={"X-Workbench-Mode": "bounded_review"},
                json=request,
            )
            self.assertEqual(blocked.status_code, 403, blocked.text)
            self.assertEqual(blocked.json()["action"], "create_plan")
            self.assertEqual(context["record_path"].read_bytes(), record_before)

            created = client.post(
                "/api/analysis/plans",
                headers={"X-Workbench-Mode": "desktop_authoring"},
                json=request,
            )
            self.assertEqual(created.status_code, 200, created.text)
            plan_id = created.json()["plan_id"]
            self.assertEqual(context["record_path"].read_bytes(), record_before)
            self.assertEqual(
                context["service"].execution().store.count_runs(
                    context["investigation_id"]
                ),
                0,
            )

            blocked_attach = client.post(
                f"/api/analysis/investigations/{context['investigation_id']}/plans/{plan_id}/attach",
                headers={"X-Workbench-Mode": "bounded_review"},
                json={
                    "actor_id": "nelson",
                    "reason": "Attach reviewed Plan",
                    "token": context["token"].model_dump(mode="json"),
                },
            )
            self.assertEqual(blocked_attach.status_code, 403, blocked_attach.text)
            self.assertEqual(blocked_attach.json()["action"], "attach_authority")
            self.assertEqual(context["record_path"].read_bytes(), record_before)

            attached = client.post(
                f"/api/analysis/investigations/{context['investigation_id']}/plans/{plan_id}/attach",
                headers={"X-Workbench-Mode": "desktop_authoring"},
                json={
                    "actor_id": "nelson",
                    "reason": "Attach reviewed Plan",
                    "token": context["token"].model_dump(mode="json"),
                },
            )
            self.assertEqual(attached.status_code, 200, attached.text)
            view = client.get(
                f"/api/analysis/investigations/{context['investigation_id']}/stages/explore"
            )
            self.assertEqual(view.status_code, 200, view.text)
            saved = next(
                item for item in view.json()["plans"] if item["plan"]["plan_id"] == plan_id
            )
            self.assertEqual(saved["authority_reference"]["attachment_state"], "active")
            self.assertEqual(view.json()["run_total"], 0)

    def test_explore_stage_keeps_plan_run_and_question_authorities_separate(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            context = _context(Path(directory))
            request = _planning_request(context)
            plan = context["service"].planning().create_or_retrieve(request)
            context["service"].planning().attach(
                context["investigation_id"],
                plan.plan_id,
                actor=Actor(kind="human", actor_id="nelson"),
                token=context["token"],
                reason="Attach reviewed Plan",
            )
            run = context["service"].execution().start(
                context["investigation_id"], plan.plan_id
            )
            paths = (
                context["record_path"],
                context["index_path"],
                context["service"].planning().store.path(
                    context["investigation_id"], plan.plan_id
                ),
                context["service"].execution().store.run_path(
                    context["investigation_id"], run.run_id
                ),
            )
            before = {path: path.read_bytes() for path in paths}
            client = TestClient(create_app())
            self.assertEqual(
                client.post(
                    "/api/analysis/open", json={"path": str(context["root"])}
                ).status_code,
                200,
            )

            response = client.get(
                f"/api/analysis/investigations/{context['investigation_id']}/stages/explore",
                params={
                    "mode": "bounded_review",
                    "plan_limit": 1,
                    "run_limit": 1,
                },
            )
            self.assertEqual(response.status_code, 200, response.text)
            payload = response.json()
            self.assertEqual(payload["mode"], "bounded_review")
            self.assertEqual(
                payload["current_question"]["question_revision_id"],
                context["question"].question_revision_id,
            )
            self.assertEqual(payload["plan_total"], 1)
            self.assertEqual(payload["plans"][0]["plan"]["plan_id"], plan.plan_id)
            self.assertEqual(payload["plans"][0]["currency"]["status"], "current")
            self.assertEqual(
                payload["plans"][0]["authority_reference"]["attachment_state"],
                "active",
            )
            self.assertEqual(payload["run_total"], 1)
            self.assertEqual(payload["runs"][0]["run"]["run_id"], run.run_id)
            self.assertEqual(payload["runs"][0]["currency"], "current")
            progress = payload["runs"][0]["progress"]
            self.assertEqual(
                progress["total"],
                progress["pending"]
                + progress["completed"]
                + progress["reused"]
                + progress["failed"]
                + progress["blocked"]
                + progress["cancelled"],
            )
            permissions = {
                item["action"]: item["allowed"] for item in payload["permissions"]
            }
            self.assertFalse(permissions["create_plan"])
            self.assertFalse(permissions["start_run"])
            self.assertTrue(permissions["cancel_run"])
            self.assertEqual(before, {path: path.read_bytes() for path in paths})

    def test_run_authorization_requires_a_separate_attached_current_plan(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            context = _context(Path(directory))
            client = TestClient(create_app())
            self.assertEqual(
                client.post(
                    "/api/analysis/open", json={"path": str(context["root"])}
                ).status_code,
                200,
            )
            request = _planning_request(context).model_dump(mode="json")
            created = client.post(
                "/api/analysis/plans",
                headers={"X-Workbench-Mode": "desktop_authoring"},
                json=request,
            )
            self.assertEqual(created.status_code, 200, created.text)
            plan_id = created.json()["plan_id"]
            run_url = (
                f"/api/analysis/investigations/{context['investigation_id']}"
                f"/plans/{plan_id}/runs"
            )
            run_request = {
                "mode": "normal",
                "historical_replay": None,
                "force_recompute": False,
                "request_token": "spec-020-run-confirmation",
            }

            unattached = client.post(
                run_url,
                headers={"X-Workbench-Mode": "desktop_authoring"},
                json=run_request,
            )
            self.assertEqual(unattached.status_code, 422, unattached.text)
            self.assertEqual(unattached.json()["diagnostics"][0]["code"], "plan_not_attached")
            self.assertEqual(context["service"].execution().store.count_runs(context["investigation_id"]), 0)

            attached = client.post(
                f"/api/analysis/investigations/{context['investigation_id']}/plans/{plan_id}/attach",
                headers={"X-Workbench-Mode": "desktop_authoring"},
                json={
                    "actor_id": "nelson",
                    "reason": "Attach reviewed Plan",
                    "token": context["token"].model_dump(mode="json"),
                },
            )
            self.assertEqual(attached.status_code, 200, attached.text)
            record_before_run = context["record_path"].read_bytes()
            index_before_run = context["index_path"].read_bytes()

            bounded = client.post(
                run_url,
                headers={"X-Workbench-Mode": "bounded_review"},
                json=run_request,
            )
            self.assertEqual(bounded.status_code, 403, bounded.text)
            self.assertEqual(bounded.json()["action"], "start_run")
            self.assertEqual(context["service"].execution().store.count_runs(context["investigation_id"]), 0)

            started = client.post(
                run_url,
                headers={"X-Workbench-Mode": "desktop_authoring"},
                json=run_request,
            )
            self.assertEqual(started.status_code, 200, started.text)
            self.assertEqual(started.json()["plan_id"], plan_id)
            self.assertEqual(started.json()["mode"], "normal")
            self.assertEqual(context["record_path"].read_bytes(), record_before_run)
            self.assertEqual(context["index_path"].read_bytes(), index_before_run)
            self.assertEqual(context["service"].execution().store.count_runs(context["investigation_id"]), 1)

            repeated = client.post(
                run_url,
                headers={"X-Workbench-Mode": "desktop_authoring"},
                json=run_request,
            )
            self.assertEqual(repeated.status_code, 200, repeated.text)
            self.assertEqual(repeated.json()["run_id"], started.json()["run_id"])
            self.assertEqual(context["service"].execution().store.count_runs(context["investigation_id"]), 1)

    def test_advanced_run_actions_stay_separate_and_bounded_review_only_allows_cancel(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            context = _context(Path(directory))
            plan = context["service"].planning().create_or_retrieve(
                _planning_request(context)
            )
            attached_plan = context["service"].planning().attach(
                context["investigation_id"],
                plan.plan_id,
                actor=Actor(kind="human", actor_id="nelson"),
                token=context["token"],
                reason="Attach reviewed Plan",
            )
            client = TestClient(create_app())
            self.assertEqual(
                client.post(
                    "/api/analysis/open", json={"path": str(context["root"])}
                ).status_code,
                200,
            )
            run_url = (
                f"/api/analysis/investigations/{context['investigation_id']}"
                f"/plans/{plan.plan_id}/runs"
            )
            started = client.post(
                run_url,
                headers={"X-Workbench-Mode": "desktop_authoring"},
                json={
                    "mode": "normal",
                    "force_recompute": False,
                    "request_token": "spec-020-advanced-base",
                },
            )
            self.assertEqual(started.status_code, 200, started.text)
            run_id = started.json()["run_id"]
            self.assertEqual(started.json()["lifecycle"], "succeeded")

            for suffix, expected_action, body in (
                ("retry", "retry_run", {"reason": "Try the same Plan again"}),
                ("recover", "recover_run", None),
                ("attach", "attach_run", {
                    "actor_id": "nelson",
                    "reason": "Attach terminal Run",
                    "token": {
                        "expected_record_revision": attached_plan.record_revision,
                        "expected_record_fingerprint": attached_plan.record_fingerprint,
                        "expected_index_revision": attached_plan.index_revision,
                        "expected_index_fingerprint": attached_plan.index_fingerprint,
                    },
                }),
            ):
                denied = client.post(
                    f"/api/analysis/investigations/{context['investigation_id']}/runs/{run_id}/{suffix}",
                    headers={"X-Workbench-Mode": "bounded_review"},
                    json=body,
                )
                self.assertEqual(denied.status_code, 403, denied.text)
                self.assertEqual(denied.json()["action"], expected_action)
            cleanup_denied = client.post(
                "/api/analysis/investigation-results/cleanup",
                headers={"X-Workbench-Mode": "bounded_review"},
                json={"preview": {}, "reuse_keys": []},
            )
            self.assertEqual(cleanup_denied.status_code, 403, cleanup_denied.text)
            self.assertEqual(cleanup_denied.json()["action"], "cleanup_results")

            retried = client.post(
                f"/api/analysis/investigations/{context['investigation_id']}/runs/{run_id}/retry",
                headers={"X-Workbench-Mode": "desktop_authoring"},
                json={"reason": "Try the same exact Plan again"},
            )
            self.assertEqual(retried.status_code, 200, retried.text)
            self.assertNotEqual(retried.json()["run_id"], run_id)
            self.assertEqual(retried.json()["retry_of_run_id"], run_id)

            attached_run = client.post(
                f"/api/analysis/investigations/{context['investigation_id']}/runs/{run_id}/attach",
                headers={"X-Workbench-Mode": "desktop_authoring"},
                json={
                    "actor_id": "nelson",
                    "reason": "Attach reviewed terminal Run",
                    "token": {
                        "expected_record_revision": attached_plan.record_revision,
                        "expected_record_fingerprint": attached_plan.record_fingerprint,
                        "expected_index_revision": attached_plan.index_revision,
                        "expected_index_fingerprint": attached_plan.index_fingerprint,
                    },
                },
            )
            self.assertEqual(attached_run.status_code, 200, attached_run.text)
            view = client.get(
                f"/api/analysis/investigations/{context['investigation_id']}/stages/explore"
            )
            self.assertEqual(view.status_code, 200, view.text)
            attached_view = next(
                item for item in view.json()["runs"] if item["run"]["run_id"] == run_id
            )
            self.assertEqual(
                attached_view["authority_reference"]["attachment_state"], "active"
            )

            bounded_cancel = client.post(
                f"/api/analysis/investigations/{context['investigation_id']}/runs/{run_id}/cancel",
                headers={"X-Workbench-Mode": "bounded_review"},
                json={"actor_id": "nelson", "reason": "Stop active work"},
            )
            self.assertEqual(bounded_cancel.status_code, 409, bounded_cancel.text)
            self.assertNotEqual(bounded_cancel.json().get("code"), "unsupported_mode")

    def test_question_revision_marks_retained_plan_and_run_outdated(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            context = _context(Path(directory))
            plan = context["service"].planning().create_or_retrieve(
                _planning_request(context)
            )
            attachment = context["service"].planning().attach(
                context["investigation_id"],
                plan.plan_id,
                actor=Actor(kind="human", actor_id="nelson"),
                token=context["token"],
                reason="Attach reviewed Plan",
            )
            run = context["service"].execution().start(
                context["investigation_id"], plan.plan_id
            )
            revised_content = context["question"].content.model_copy(
                update={"question_text": "What recorded events accompanied PER's race?"}
            )
            context["service"].investigations().add_question_revision(
                context["investigation_id"],
                content=revised_content,
                actor=Actor(kind="human", actor_id="nelson"),
                token=MutationToken(
                    expected_record_revision=attachment.record_revision,
                    expected_record_fingerprint=attachment.record_fingerprint,
                    expected_index_revision=attachment.index_revision,
                    expected_index_fingerprint=attachment.index_fingerprint,
                ),
                revision_reason="Reframe subject",
                parent_question_revision_id=context["question"].question_revision_id,
            )

            view = context["service"].workbench().explore_stage(
                context["investigation_id"]
            )
            self.assertEqual(view.plans[0].currency.status, "outdated")
            self.assertIn(
                "question_revision_changed", view.plans[0].currency.mismatch_reasons
            )
            self.assertEqual(
                view.plans[0].historical_replay_reasons,
                ("question_revision_changed",),
            )
            self.assertEqual(view.runs[0].run.run_id, run.run_id)
            self.assertEqual(view.runs[0].currency, "outdated")
            self.assertIn("question_revision_changed", view.runs[0].outdated_reasons)


class CompareStageApiTests(unittest.TestCase):
    def test_compare_preserves_requested_goal_and_plan_order_without_writing(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            context = _context(Path(directory))
            plan = context["service"].planning().create_or_retrieve(
                _planning_request_two_goals(context)
            )
            attached_plan = context["service"].planning().attach(
                context["investigation_id"],
                plan.plan_id,
                actor=Actor(kind="human", actor_id="nelson"),
                token=context["token"],
                reason="Attach reviewed comparison Plan",
            )
            run = context["service"].execution().start(
                context["investigation_id"], plan.plan_id
            )
            attached_run = context["service"].execution().attach(
                context["investigation_id"],
                run.run_id,
                actor=Actor(kind="human", actor_id="nelson"),
                token=MutationToken(
                    expected_record_revision=attached_plan.record_revision,
                    expected_record_fingerprint=attached_plan.record_fingerprint,
                    expected_index_revision=attached_plan.index_revision,
                    expected_index_fingerprint=attached_plan.index_fingerprint,
                ),
                reason="Attach reviewed terminal Run",
            )
            self.assertGreater(attached_run.record_revision, attached_plan.record_revision)
            evidence = context["service"].evidence()
            evidence.create_graph(
                context["investigation_id"], context["question"].question_revision_id
            )
            evidence.refresh_attached_runs(
                context["investigation_id"],
                {
                    task.task_id: EvidenceComparisonBasis(
                        session_ids=(context["session"].session_id,),
                        subject_ids=("VER", "PER"),
                        method_basis="Exact provider result",
                    )
                    for task in run.tasks
                },
            )
            client = TestClient(create_app())
            self.assertEqual(
                client.post("/api/analysis/open", json={"path": str(context["root"])}).status_code,
                200,
            )
            before = {
                path.relative_to(context["root"]): path.read_bytes()
                for path in context["root"].rglob("*")
                if path.is_file()
            }

            response = client.get(
                f"/api/analysis/investigations/{context['investigation_id']}/stages/compare",
                params={"mode": "bounded_review"},
            )
            self.assertEqual(response.status_code, 200, response.text)
            payload = response.json()
            self.assertEqual(payload["selected_run_id"], run.run_id)
            self.assertEqual(payload["selected_run_kind"], "current")
            self.assertEqual(payload["selected_plan"]["plan_id"], plan.plan_id)
            self.assertEqual(
                [item["goal"]["goal_id"] for item in payload["goal_groups"]],
                ["stops-first", "classification-second"],
            )
            plan_positions = {node.task_id: index for index, node in enumerate(plan.nodes)}
            for group in payload["goal_groups"]:
                positions = [plan_positions[item["task_id"]] for item in group["results"]]
                self.assertEqual(positions, sorted(positions))
            results = [item for group in payload["goal_groups"] for item in group["results"]]
            self.assertTrue(results)
            self.assertTrue(any(item["envelope"] for item in results))
            loaded = next(item for item in results if item["envelope"])
            self.assertEqual(loaded["result_id"], loaded["envelope"]["result"]["result_id"])
            self.assertIn("analytical_basis", loaded["envelope"]["result"])
            self.assertIn("coverage", loaded["envelope"]["result"])
            self.assertIn("quality", loaded["envelope"]["result"])
            self.assertTrue(payload["evidence"]["complete"])
            self.assertTrue(payload["evidence"]["review_available"])
            self.assertEqual(
                payload["evidence"]["normalized_item_count"],
                payload["evidence"]["expected_item_count"],
            )
            self.assertEqual(before, {
                path.relative_to(context["root"]): path.read_bytes()
                for path in context["root"].rglob("*")
                if path.is_file()
            })

    def test_compare_requires_explicit_historical_run_selection(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            context = _context(Path(directory))
            plan = context["service"].planning().create_or_retrieve(
                _planning_request(context)
            )
            attached_plan = context["service"].planning().attach(
                context["investigation_id"], plan.plan_id,
                actor=Actor(kind="human", actor_id="nelson"), token=context["token"],
                reason="Attach reviewed Plan",
            )
            current = context["service"].execution().start(
                context["investigation_id"], plan.plan_id
            )
            context["service"].execution().attach(
                context["investigation_id"], current.run_id,
                actor=Actor(kind="human", actor_id="nelson"),
                token=MutationToken(
                    expected_record_revision=attached_plan.record_revision,
                    expected_record_fingerprint=attached_plan.record_fingerprint,
                    expected_index_revision=attached_plan.index_revision,
                    expected_index_fingerprint=attached_plan.index_fingerprint,
                ),
                reason="Attach current Run",
            )
            historical = context["service"].execution().retry(
                context["investigation_id"], current.run_id, reason="Historical alternative"
            )
            client = TestClient(create_app())
            self.assertEqual(client.post("/api/analysis/open", json={"path": str(context["root"])}).status_code, 200)
            url = f"/api/analysis/investigations/{context['investigation_id']}/stages/compare"
            default = client.get(url).json()
            self.assertEqual(default["selected_run_id"], current.run_id)
            self.assertEqual(default["selected_run_kind"], "current")
            selected = client.get(url, params={"run_id": historical.run_id}).json()
            self.assertEqual(selected["selected_run_id"], historical.run_id)
            self.assertEqual(selected["selected_run_kind"], "historical")
            self.assertEqual(
                [item["run_id"] for item in selected["run_options"]],
                [historical.run_id, current.run_id],
            )


class ExplainStageApiTests(unittest.TestCase):
    def test_fixed_scale_explain_pages_10_hypotheses_and_200_matrix_rows(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            context = _context(Path(directory))
            investigations = context["service"].investigations()
            for index in range(10):
                investigations.create_hypothesis(
                    context["investigation_id"],
                    text=f"Acceptance hypothesis {index + 1}",
                    linked_question_revision_ids=(context["question"].question_revision_id,),
                    actor=Actor(kind="human", actor_id="acceptance"),
                    token=_current_token(context),
                    revision_reason="Fixed-scale acceptance fixture",
                )
            hypotheses = investigations.inspect(context["investigation_id"]).hypotheses
            plan = context["service"].planning().create_or_retrieve(_planning_request(context))
            plan_path = (
                context["root"] / "investigations" / context["investigation_id"]
                / "plans" / plan.plan_id / "plan.json"
            )
            source_path = plan_path.relative_to(context["root"]).as_posix()
            evidence = context["service"].evidence()
            graph = evidence.create_graph(
                context["investigation_id"], context["question"].question_revision_id
            )
            basis = EvidenceComparisonBasis(
                session_ids=(context["session"].session_id,),
                subject_ids=("VER", "PER"),
                method_basis="Fixed-scale acceptance basis",
            )
            targets = tuple(
                evidence.confirm_target(
                    context["investigation_id"],
                    context["question"].question_revision_id,
                    hypothesis.hypothesis_id,
                    hypothesis.current_revision_id,
                    claim_kind="factual",
                    comparison_basis=basis,
                    actor=Actor(kind="human", actor_id="acceptance"),
                )
                for hypothesis in hypotheses
            )
            graph = evidence.store.load_graph(context["investigation_id"])
            items = []
            relationships = []
            for index in range(200):
                payload = {
                    "analysis_id": graph.analysis_id,
                    "investigation_id": graph.investigation_id,
                    "question_revision_id": graph.question_revision_id,
                    "question_fingerprint": graph.question_fingerprint,
                    "item_kind": "availability_record",
                    "availability": "partial",
                    "source": EvidenceSourceReference(
                        source_type="feasibility_record",
                        source_id=f"{plan.plan_id}:diagnostic-{index:03d}",
                        source_fingerprint=plan.plan_fingerprint,
                        source_schema_version=1,
                        source_status="needs_input",
                        source_reason_codes=("fixed_scale",),
                        relative_path=source_path,
                    ),
                    "comparison_basis": basis,
                    "measurement_category": "not_applicable",
                    "limitations": (f"Fixed-scale limitation {index + 1}",),
                }
                fingerprint = semantic_fingerprint(evidence_item_payload(payload))
                item = EvidenceItem.model_validate({
                    **payload,
                    "evidence_item_id": f"evi-{fingerprint}",
                    "item_fingerprint": fingerprint,
                })
                items.append(item)
                relationships.append(evidence._new_relationship(
                    graph,
                    item,
                    targets[index % len(targets)],
                    role="supports",
                    materiality="supplementary",
                    origin="analyst",
                    rule=None,
                    analyst_rationale=f"Fixed-scale relationship {index + 1}",
                    compatibility=CompatibilityOutcome(
                        compatible=True, reason_codes=("same_session",)
                    ),
                    reason_codes=("fixed_scale",),
                ))
            evidence._commit_records(
                graph,
                tuple((*items, *relationships)),
                current_relationship_revision_ids=tuple(
                    item.relationship_revision_id for item in relationships
                ),
            )

            client = TestClient(create_app())
            self.assertEqual(
                client.post("/api/analysis/open", json={"path": str(context["root"])}).status_code,
                200,
            )
            url = f"/api/analysis/investigations/{context['investigation_id']}/stages/explain"
            response = client.get(url)
            self.assertEqual(response.status_code, 200, response.text)
            payload = response.json()
            self.assertEqual((payload["hypothesis_total"], len(payload["hypotheses"])), (10, 10))
            self.assertEqual((payload["evidence_total"], len(payload["evidence_rows"])), (200, 25))
            self.assertIsNotNone(payload["next_evidence_cursor"])
            self.assertEqual((payload["relationship_total"], len(payload["relationship_history"])), (200, 50))
            self.assertIsNotNone(payload["next_relationship_cursor"])

            evidence_ids = []
            cursor = None
            while True:
                params = {"evidence_limit": 100}
                if cursor is not None:
                    params["evidence_cursor"] = cursor
                page = client.get(
                    url, params=params
                ).json()
                evidence_ids.extend(
                    row["evidence_item"]["evidence_item_id"]
                    for row in page["evidence_rows"]
                )
                cursor = page["next_evidence_cursor"]
                if cursor is None:
                    break
            relationship_ids = []
            cursor = None
            while True:
                params = {"relationship_limit": 100}
                if cursor is not None:
                    params["relationship_cursor"] = cursor
                page = client.get(
                    url, params=params
                ).json()
                relationship_ids.extend(
                    item["relationship"]["relationship_revision_id"]
                    for item in page["relationship_history"]
                )
                cursor = page["next_relationship_cursor"]
                if cursor is None:
                    break
            self.assertEqual(len(evidence_ids), 200)
            self.assertEqual(len(set(evidence_ids)), 200)
            self.assertEqual(len(relationship_ids), 200)
            self.assertEqual(len(set(relationship_ids)), 200)

    def test_categorical_evaluation_is_explicit_stale_safe_and_desktop_only(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            context = _context(Path(directory))
            investigations = context["service"].investigations()
            investigations.create_hypothesis(
                context["investigation_id"],
                text="VER won through stronger race pace.",
                linked_question_revision_ids=(context["question"].question_revision_id,),
                actor=Actor(kind="human", actor_id="nelson"),
                token=context["token"],
                revision_reason="Record pace hypothesis",
            )
            hypothesis = investigations.inspect(context["investigation_id"]).hypotheses[0]
            plan = context["service"].planning().create_or_retrieve(_planning_request(context))
            attached_plan = context["service"].planning().attach(
                context["investigation_id"], plan.plan_id,
                actor=Actor(kind="human", actor_id="nelson"), token=_current_token(context),
                reason="Attach Evaluation fixture Plan",
            )
            run = context["service"].execution().start(context["investigation_id"], plan.plan_id)
            context["service"].execution().attach(
                context["investigation_id"], run.run_id,
                actor=Actor(kind="human", actor_id="nelson"),
                token=MutationToken(
                    expected_record_revision=attached_plan.record_revision,
                    expected_record_fingerprint=attached_plan.record_fingerprint,
                    expected_index_revision=attached_plan.index_revision,
                    expected_index_fingerprint=attached_plan.index_fingerprint,
                ),
                reason="Attach Evaluation fixture Run",
            )
            evidence = context["service"].evidence()
            evidence.create_graph(context["investigation_id"], context["question"].question_revision_id)
            basis = EvidenceComparisonBasis(
                session_ids=(context["session"].session_id,),
                subject_ids=("VER", "PER"),
                method_basis="Exact provider result",
            )
            evidence.refresh_attached_runs(
                context["investigation_id"], {task.task_id: basis for task in run.tasks}
            )
            graph = evidence.store.load_graph(context["investigation_id"])
            item_id = next(
                pointer.record_id for pointer in graph.pointers if pointer.record_kind == "item"
            )
            target = evidence.confirm_target(
                context["investigation_id"], context["question"].question_revision_id,
                hypothesis.hypothesis_id, hypothesis.current_revision_id,
                claim_kind="factual", comparison_basis=basis,
                actor=Actor(kind="human", actor_id="nelson"),
            )
            evidence.refresh_candidates(context["investigation_id"], target.target_id)
            evidence.propose_manual_relationship(
                context["investigation_id"], item_id, target.target_id,
                role="challenges", materiality="material",
                reason_codes=("alternative_explanation",),
                rationale="The mechanism remains unisolated.",
                actor=Actor(kind="human", actor_id="nelson"),
            )

            client = TestClient(create_app())
            self.assertEqual(
                client.post("/api/analysis/open", json={"path": str(context["root"])}).status_code,
                200,
            )
            stage_url = f"/api/analysis/investigations/{context['investigation_id']}/stages/explain"
            evaluation_url = f"/api/analysis/investigations/{context['investigation_id']}/evidence/evaluations"
            stage = client.get(stage_url).json()
            options = {
                item["disposition"]: item for item in stage["hypotheses"][0]["evaluation_options"]
            }
            self.assertTrue(options["unresolved"]["eligible"])
            self.assertEqual(options["unresolved"]["structural_blockers"], [])
            self.assertFalse(options["supported"]["eligible"])
            self.assertIn("material_review_incomplete", options["supported"]["structural_blockers"])
            payload = {
                "target_id": target.target_id,
                "disposition": "unresolved",
                "reason_codes": ["review_in_progress"],
                "rationale": "Material evidence still requires human review.",
                "limitations": ["The proposed mechanism is not isolated."],
                "actor_id": "nelson",
                "expected_graph_revision": stage["graph"]["record_revision"],
                "expected_graph_fingerprint": stage["graph"]["graph_fingerprint"],
            }
            before = evidence.store.load_graph(context["investigation_id"])
            denied = client.post(
                evaluation_url, json=payload,
                headers={"X-Workbench-Mode": "bounded_review"},
            )
            self.assertEqual(denied.status_code, 403, denied.text)
            self.assertEqual(
                evidence.store.load_graph(context["investigation_id"]).graph_fingerprint,
                before.graph_fingerprint,
            )

            recorded = client.post(
                evaluation_url, json=payload,
                headers={"X-Workbench-Mode": "desktop_authoring"},
            )
            self.assertEqual(recorded.status_code, 200, recorded.text)
            self.assertEqual(recorded.json()["disposition"], "unresolved")
            after = evidence.store.load_graph(context["investigation_id"])
            current_relationships = tuple(after.current_relationship_revision_ids)
            stale = client.post(
                evaluation_url, json=payload,
                headers={"X-Workbench-Mode": "desktop_authoring"},
            )
            self.assertEqual(stale.status_code, 409, stale.text)
            final_graph = evidence.store.load_graph(context["investigation_id"])
            self.assertEqual(final_graph.graph_fingerprint, after.graph_fingerprint)
            self.assertEqual(tuple(final_graph.current_relationship_revision_ids), current_relationships)
            refreshed = client.get(stage_url).json()["hypotheses"][0]
            self.assertEqual(refreshed["evaluation"]["evaluation_id"], recorded.json()["evaluation_id"])
            self.assertEqual(refreshed["evaluation_freshness"], "current")

    def test_scope_stage_is_bounded_exact_and_side_effect_free(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            context = _context(Path(directory))
            investigations = context["service"].investigations()
            investigations.create_hypothesis(
                context["investigation_id"],
                text="VER won through stronger recorded race pace.",
                linked_question_revision_ids=(context["question"].question_revision_id,),
                actor=Actor(kind="human", actor_id="nelson"),
                token=context["token"],
                revision_reason="Record Scope fixture Hypothesis",
            )
            hypothesis = investigations.inspect(context["investigation_id"]).hypotheses[0]
            plan = context["service"].planning().create_or_retrieve(
                _planning_request_two_goals(context)
            )
            attached_plan = context["service"].planning().attach(
                context["investigation_id"],
                plan.plan_id,
                actor=Actor(kind="human", actor_id="nelson"),
                token=_current_token(context),
                reason="Attach Scope fixture Plan",
            )
            run = context["service"].execution().start(
                context["investigation_id"], plan.plan_id
            )
            context["service"].execution().attach(
                context["investigation_id"],
                run.run_id,
                actor=Actor(kind="human", actor_id="nelson"),
                token=MutationToken(
                    expected_record_revision=attached_plan.record_revision,
                    expected_record_fingerprint=attached_plan.record_fingerprint,
                    expected_index_revision=attached_plan.index_revision,
                    expected_index_fingerprint=attached_plan.index_fingerprint,
                ),
                reason="Attach Scope fixture Run",
            )
            evidence = context["service"].evidence()
            evidence.create_graph(
                context["investigation_id"], context["question"].question_revision_id
            )
            basis = EvidenceComparisonBasis(
                session_ids=(context["session"].session_id,),
                subject_ids=("VER", "PER"),
                method_basis="Exact provider result",
            )
            evidence.refresh_attached_runs(
                context["investigation_id"],
                {task.task_id: basis for task in run.tasks},
            )
            graph = evidence.store.load_graph(context["investigation_id"])
            item_ids = tuple(
                pointer.record_id
                for pointer in graph.pointers
                if pointer.record_kind == "item"
            )
            self.assertEqual(len(item_ids), 2)
            target = evidence.confirm_target(
                context["investigation_id"],
                context["question"].question_revision_id,
                hypothesis.hypothesis_id,
                hypothesis.current_revision_id,
                claim_kind="factual",
                comparison_basis=basis,
                actor=Actor(kind="human", actor_id="nelson"),
            )
            evidence.refresh_candidates(context["investigation_id"], target.target_id)
            evidence.propose_manual_relationship(
                context["investigation_id"],
                item_ids[0],
                target.target_id,
                role="supports",
                materiality="material",
                reason_codes=("recorded_support",),
                rationale="The exact result supports the recorded claim.",
                actor=Actor(kind="human", actor_id="nelson"),
            )
            evidence.propose_manual_relationship(
                context["investigation_id"],
                item_ids[1],
                target.target_id,
                role="challenges",
                materiality="material",
                reason_codes=("recorded_challenge",),
                rationale="The exact result supplies material adverse evidence.",
                actor=Actor(kind="human", actor_id="nelson"),
            )
            graph = evidence.store.load_graph(context["investigation_id"])
            for relationship_id in tuple(graph.current_relationship_revision_ids):
                relationship_record = evidence.store.load_record(
                    graph, "relationship", relationship_id
                )
                if relationship_record.review_status != "proposed":
                    continue
                evidence.review_relationship(
                    context["investigation_id"],
                    relationship_id,
                    decision="accepted",
                    reason_codes=("reviewed",),
                    rationale="The exact result is suitable for promotion.",
                    actor=Actor(kind="human", actor_id="nelson"),
                    expected_graph_revision=graph.record_revision,
                    expected_graph_fingerprint=graph.graph_fingerprint,
                )
                graph = evidence.store.load_graph(context["investigation_id"])
            graph = evidence.store.load_graph(context["investigation_id"])
            evaluation = evidence.evaluate(
                context["investigation_id"],
                target.target_id,
                disposition="unresolved",
                reason_codes=("bounded_claim",),
                rationale="The recorded result is promotable without a causal conclusion.",
                actor=Actor(kind="human", actor_id="nelson"),
                expected_graph_revision=graph.record_revision,
                expected_graph_fingerprint=graph.graph_fingerprint,
            )

            client = TestClient(create_app())
            self.assertEqual(
                client.post(
                    "/api/analysis/open", json={"path": str(context["root"])}
                ).status_code,
                200,
            )
            url = (
                f"/api/analysis/investigations/{context['investigation_id']}"
                "/stages/scope"
            )
            before = {
                path.relative_to(context["root"]): path.read_bytes()
                for path in context["root"].rglob("*")
                if path.is_file()
            }
            response = client.get(
                url,
                params={
                    "mode": "bounded_review",
                    "candidate_limit": 200,
                    "history_limit": 1,
                },
            )
            self.assertEqual(response.status_code, 200, response.text)
            payload = response.json()
            self.assertEqual(payload["mode"], "bounded_review")
            self.assertEqual(payload["graph"]["readiness"], "ready_for_scope")
            self.assertEqual(payload["inclusion_roles"], [
                "candidate_finding", "context", "limitation"
            ])
            self.assertGreaterEqual(payload["candidate_total"], 1)
            self.assertEqual(
                payload["eligible_candidate_count"], payload["candidate_total"]
            )
            candidate = next(
                candidate
                for candidate in payload["candidates"]
                if candidate["relationship"]["role"] == "supports"
            )
            adverse_candidate = next(
                candidate
                for candidate in payload["candidates"]
                if candidate["relationship"]["role"] == "challenges"
            )
            self.assertTrue(candidate["eligible"])
            self.assertEqual(candidate["ineligibility_reasons"], [])
            self.assertEqual(
                candidate["evidence_item"]["evidence_item_id"], item_ids[0]
            )
            self.assertEqual(
                candidate["relationship"]["review_status"], "accepted"
            )
            self.assertEqual(
                candidate["evaluation"]["evaluation_id"], evaluation.evaluation_id
            )
            self.assertEqual(payload["history_total"], 0)
            self.assertEqual(before, {
                path.relative_to(context["root"]): path.read_bytes()
                for path in context["root"].rglob("*")
                if path.is_file()
            })

            selected_relationship_id = candidate["relationship"][
                "relationship_revision_id"
            ]
            omitted_relationship_id = adverse_candidate["relationship"][
                "relationship_revision_id"
            ]
            selection = {
                "evidence_item_id": item_ids[0],
                "relationship_revision_id": selected_relationship_id,
                "evaluation_id": evaluation.evaluation_id,
                "inclusion_role": "candidate_finding",
                "retained_conditions": evaluation.model_dump(mode="json")["conditions"],
                "retained_limitations": list(
                    dict.fromkeys(
                        (
                            *candidate["evidence_item"]["limitations"],
                            *candidate["relationship"]["limitations"],
                            *evaluation.limitations,
                        )
                    )
                ),
            }
            confirmation_url = f"{url}/confirmation"
            preview_before = {
                path.relative_to(context["root"]): path.read_bytes()
                for path in context["root"].rglob("*")
                if path.is_file()
            }
            preview = client.post(
                confirmation_url,
                json={"selections": [selection]},
                headers={"X-Workbench-Mode": "desktop_authoring"},
            )
            self.assertEqual(preview.status_code, 200, preview.text)
            confirmation = preview.json()
            self.assertTrue(confirmation["confirmation"]["eligible"])
            self.assertEqual(
                confirmation["confirmation"]["omitted_adverse_relationship_revision_ids"],
                [omitted_relationship_id],
            )
            self.assertEqual(
                confirmation["omitted_adverse_candidates"][0]["relationship"][
                    "relationship_revision_id"
                ],
                omitted_relationship_id,
            )
            self.assertEqual(
                confirmation["selected_candidates"][0]["relationship"][
                    "relationship_revision_id"
                ],
                selected_relationship_id,
            )
            self.assertEqual(len(confirmation["confirmation"]["dependency_fingerprint"]), 64)
            self.assertEqual(preview_before, {
                path.relative_to(context["root"]): path.read_bytes()
                for path in context["root"].rglob("*")
                if path.is_file()
            })

            graph = evidence.store.load_graph(context["investigation_id"])
            create_payload = {
                "selections": [selection],
                "rationale": "Promote the exact reviewed authority.",
                "actor_id": "nelson",
                "acknowledged_omitted_relationship_revision_ids": [],
                "expected_graph_revision": graph.record_revision,
                "expected_graph_fingerprint": graph.graph_fingerprint,
            }
            graph_before_denied = evidence.store.load_graph(context["investigation_id"])
            denied_preview = client.post(
                confirmation_url,
                json={"selections": [selection]},
                headers={"X-Workbench-Mode": "bounded_review"},
            )
            self.assertEqual(denied_preview.status_code, 403, denied_preview.text)
            denied_create = client.post(
                f"/api/analysis/investigations/{context['investigation_id']}/evidence/scopes",
                json=create_payload,
                headers={"X-Workbench-Mode": "bounded_review"},
            )
            self.assertEqual(denied_create.status_code, 403, denied_create.text)
            self.assertEqual(
                evidence.store.load_graph(context["investigation_id"]).graph_fingerprint,
                graph_before_denied.graph_fingerprint,
            )
            rejected = client.post(
                f"/api/analysis/investigations/{context['investigation_id']}/evidence/scopes",
                json=create_payload,
                headers={"X-Workbench-Mode": "desktop_authoring"},
            )
            self.assertEqual(rejected.status_code, 422, rejected.text)
            self.assertIn("scope_omission_acknowledgement_mismatch", rejected.text)
            self.assertIsNone(
                evidence.store.load_graph(context["investigation_id"]).current_scope_revision_id
            )

            publication_before = {
                path.relative_to(context["root"]): path.read_bytes()
                for path in context["root"].rglob("*")
                if path.is_file()
                and not (
                    len(path.relative_to(context["root"]).parts) >= 3
                    and path.relative_to(context["root"]).parts[0] == "investigations"
                    and path.relative_to(context["root"]).parts[1]
                    == context["investigation_id"]
                    and path.relative_to(context["root"]).parts[2] == "evidence"
                )
            }
            create_payload["acknowledged_omitted_relationship_revision_ids"] = [
                omitted_relationship_id
            ]
            created = client.post(
                f"/api/analysis/investigations/{context['investigation_id']}/evidence/scopes",
                json=create_payload,
                headers={"X-Workbench-Mode": "desktop_authoring"},
            )
            self.assertEqual(created.status_code, 200, created.text)
            scope = created.json()
            self.assertEqual(
                scope["acknowledged_omitted_relationship_revision_ids"],
                [omitted_relationship_id],
            )
            tampered_scope = {**scope, "acknowledged_omitted_relationship_revision_ids": []}
            with self.assertRaises(ValueError):
                EvidenceScopeRevision.model_validate(tampered_scope)
            self.assertEqual(publication_before, {
                path.relative_to(context["root"]): path.read_bytes()
                for path in context["root"].rglob("*")
                if path.is_file()
                and not (
                    len(path.relative_to(context["root"]).parts) >= 3
                    and path.relative_to(context["root"]).parts[0] == "investigations"
                    and path.relative_to(context["root"]).parts[1]
                    == context["investigation_id"]
                    and path.relative_to(context["root"]).parts[2] == "evidence"
                )
            })
            retained = client.get(url).json()
            self.assertEqual(retained["history_total"], 1)
            self.assertEqual(
                retained["graph"]["current_scope_revision_id"],
                scope["scope_revision_id"],
            )
            self.assertTrue(retained["history"][0]["current"])
            self.assertEqual(retained["history"][0]["freshness"], "current")
            self.assertEqual(
                retained["history"][0]["scope"]["selections"][0][
                    "relationship_revision_id"
                ],
                selected_relationship_id,
            )
            self.assertEqual(
                retained["history"][0]["scope"][
                    "acknowledged_omitted_relationship_revision_ids"
                ],
                [omitted_relationship_id],
            )

    def test_gap_controls_are_bounded_separate_and_desktop_only(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            context = _evaluated_context(_context(Path(directory)))
            evidence = context["evidence"]
            client = TestClient(create_app())
            self.assertEqual(
                client.post("/api/analysis/open", json={"path": str(context["root"])}).status_code,
                200,
            )
            stage_url = f"/api/analysis/investigations/{context['investigation_id']}/stages/explain"
            gap_url = f"/api/analysis/investigations/{context['investigation_id']}/evidence/gaps"
            gap_payload = {
                "evaluation_id": context["evaluation"].evaluation_id,
                "kind": "missing_measurement",
                "reason_codes": ["next_measurement_needed"],
                "relationship_revision_ids": [],
            }
            graph_before = evidence.store.load_graph(context["investigation_id"])
            denied_create = client.post(
                gap_url, json=gap_payload, headers={"X-Workbench-Mode": "bounded_review"}
            )
            self.assertEqual(denied_create.status_code, 403, denied_create.text)
            self.assertEqual(
                evidence.store.load_graph(context["investigation_id"]).graph_fingerprint,
                graph_before.graph_fingerprint,
            )
            created = client.post(
                gap_url, json=gap_payload, headers={"X-Workbench-Mode": "desktop_authoring"}
            )
            self.assertEqual(created.status_code, 200, created.text)
            second_gap = evidence.create_gap(
                context["investigation_id"],
                context["evaluation"].evaluation_id,
                kind="missing_measurement",
                reason_codes=("alternative_measurement_needed",),
            )
            denied_generate = client.post(
                f"/api/analysis/investigations/{context['investigation_id']}/evidence/evaluations/{context['evaluation'].evaluation_id}/gap-proposals",
                headers={"X-Workbench-Mode": "bounded_review"},
            )
            self.assertEqual(denied_generate.status_code, 403, denied_generate.text)
            evidence.generate_gap_proposals(
                context["investigation_id"], context["evaluation"].evaluation_id
            )

            before_read = {
                path.relative_to(context["root"]): path.read_bytes()
                for path in context["root"].rglob("*") if path.is_file()
            }
            stage_response = client.get(
                stage_url,
                params={"gap_limit": 1, "proposal_set_limit": 1},
            )
            self.assertEqual(stage_response.status_code, 200, stage_response.text)
            stage = stage_response.json()
            self.assertEqual(stage["gap_policy"], {
                "policy_id": "gap-policy-v1",
                "policy_version": 1,
                "maximum_active_gaps": 5,
                "maximum_proposals_per_gap": 3,
                "maximum_proposals_per_evaluation": 8,
            })
            self.assertEqual(stage["active_gap_count"], 2)
            self.assertEqual(
                stage["active_gap_counts_by_evaluation"],
                {context["evaluation"].evaluation_id: 2},
            )
            self.assertEqual(stage["gap_total"], 2)
            self.assertIsNotNone(stage["next_gap_cursor"])
            self.assertEqual(stage["proposal_set_total"], 2)
            self.assertIsNotNone(stage["next_proposal_set_cursor"])
            self.assertEqual(before_read, {
                path.relative_to(context["root"]): path.read_bytes()
                for path in context["root"].rglob("*") if path.is_file()
            })

            full_stage = client.get(stage_url).json()
            proposal_set = next(item for item in full_stage["proposal_sets"] if item["current"])
            proposal = proposal_set["proposal_set"]["proposals"][0]
            graph = evidence.store.load_graph(context["investigation_id"])
            acceptance_payload = {
                "actor_id": "nelson",
                "rationale": "Use the bounded follow-up in planning.",
                "expected_graph_revision": graph.record_revision,
                "expected_graph_fingerprint": graph.graph_fingerprint,
            }
            acceptance_url = (
                f"/api/analysis/investigations/{context['investigation_id']}/evidence/proposal-sets/"
                f"{proposal_set['proposal_set']['proposal_set_id']}/proposals/{proposal['proposal_id']}/accept"
            )
            denied_accept = client.post(
                acceptance_url, json=acceptance_payload,
                headers={"X-Workbench-Mode": "bounded_review"},
            )
            self.assertEqual(denied_accept.status_code, 403, denied_accept.text)
            plan_files_before = tuple(context["root"].glob("investigations/*/plans/*/plan.json"))
            run_files_before = tuple(context["root"].glob("investigations/*/runs/*/run.json"))
            accepted = client.post(
                acceptance_url, json=acceptance_payload,
                headers={"X-Workbench-Mode": "desktop_authoring"},
            )
            self.assertEqual(accepted.status_code, 200, accepted.text)
            self.assertEqual(accepted.json()["goals"][0]["pinned_capability_id"], "race.classification")
            self.assertEqual(plan_files_before, tuple(context["root"].glob("investigations/*/plans/*/plan.json")))
            self.assertEqual(run_files_before, tuple(context["root"].glob("investigations/*/runs/*/run.json")))

            current_stage = client.get(stage_url).json()
            current_gap = next(item for item in current_stage["gaps"] if item["gap"]["gap_id"] == second_gap.gap_id)
            stop_payload = {
                "stop_state": "analyst_stopped",
                "rationale": "No further analysis is proportionate.",
                "actor_id": "nelson",
                "expected_graph_revision": current_stage["graph"]["record_revision"],
                "expected_graph_fingerprint": current_stage["graph"]["graph_fingerprint"],
            }
            stop_url = f"{gap_url}/{current_gap['gap']['gap_id']}/stop"
            denied_stop = client.post(
                stop_url, json=stop_payload, headers={"X-Workbench-Mode": "bounded_review"}
            )
            self.assertEqual(denied_stop.status_code, 403, denied_stop.text)
            stopped = client.post(
                stop_url, json=stop_payload, headers={"X-Workbench-Mode": "desktop_authoring"}
            )
            self.assertEqual(stopped.status_code, 200, stopped.text)
            self.assertEqual(stopped.json()["stop_state"], "analyst_stopped")
            stale = client.post(
                stop_url, json=stop_payload, headers={"X-Workbench-Mode": "desktop_authoring"}
            )
            self.assertEqual(stale.status_code, 409, stale.text)
            final_stage = client.get(stage_url).json()
            self.assertEqual(final_stage["hypotheses"][0]["evaluation"]["evaluation_id"], context["evaluation"].evaluation_id)
            self.assertEqual(final_stage["hypotheses"][0]["evaluation"]["disposition"], "unresolved")

    def test_hypothesis_authoring_is_immutable_explicit_and_desktop_only(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            context = _context(Path(directory))
            client = TestClient(create_app())
            self.assertEqual(
                client.post(
                    "/api/analysis/open", json={"path": str(context["root"])}
                ).status_code,
                200,
            )
            url = f"/api/analysis/investigations/{context['investigation_id']}/hypotheses"
            payload = {
                "actor_id": "nelson",
                "reason": "Record pace alternative",
                "text": "VER won through stronger race pace.",
                "linked_question_revision_ids": [
                    context["question"].question_revision_id
                ],
                "token": context["token"].model_dump(mode="json"),
            }
            before_record = context["record_path"].read_bytes()
            before_index = context["index_path"].read_bytes()
            denied = client.post(
                url,
                json=payload,
                headers={"X-Workbench-Mode": "bounded_review"},
            )
            self.assertEqual(denied.status_code, 403, denied.text)
            self.assertEqual(before_record, context["record_path"].read_bytes())
            self.assertEqual(before_index, context["index_path"].read_bytes())

            created = client.post(
                url,
                json=payload,
                headers={"X-Workbench-Mode": "desktop_authoring"},
            )
            self.assertEqual(created.status_code, 200, created.text)
            created_token = {
                "expected_record_revision": created.json()["record_revision"],
                "expected_record_fingerprint": created.json()["record_fingerprint"],
                "expected_index_revision": created.json()["index_revision"],
                "expected_index_fingerprint": created.json()["index_fingerprint"],
            }
            stage = client.get(
                f"/api/analysis/investigations/{context['investigation_id']}/stages/explain"
            ).json()
            hypothesis = stage["hypotheses"][0]
            hypothesis_id = hypothesis["hypothesis"]["hypothesis_id"]
            first_revision_id = hypothesis["current_revision"][
                "hypothesis_revision_id"
            ]

            revised = client.post(
                f"{url}/{hypothesis_id}",
                json={
                    **payload,
                    "reason": "Clarify the observable mechanism",
                    "text": "VER won through stronger recorded stint pace.",
                    "token": created_token,
                },
                headers={"X-Workbench-Mode": "desktop_authoring"},
            )
            self.assertEqual(revised.status_code, 200, revised.text)
            revised_token = {
                "expected_record_revision": revised.json()["record_revision"],
                "expected_record_fingerprint": revised.json()["record_fingerprint"],
                "expected_index_revision": revised.json()["index_revision"],
                "expected_index_fingerprint": revised.json()["index_fingerprint"],
            }
            retired = client.post(
                f"{url}/{hypothesis_id}/retire",
                json={
                    "actor_id": "nelson",
                    "reason": "Preserve as a retired alternative",
                    "token": revised_token,
                },
                headers={"X-Workbench-Mode": "desktop_authoring"},
            )
            self.assertEqual(retired.status_code, 200, retired.text)

            stage = client.get(
                f"/api/analysis/investigations/{context['investigation_id']}/stages/explain"
            ).json()
            hypothesis = stage["hypotheses"][0]
            self.assertEqual(hypothesis["hypothesis"]["lifecycle"], "retired")
            self.assertEqual(hypothesis["current_revision"]["revision_number"], 2)
            self.assertEqual(
                hypothesis["current_revision"]["text"],
                "VER won through stronger recorded stint pace.",
            )
            self.assertEqual(len(hypothesis["hypothesis"]["revisions"]), 2)
            self.assertEqual(
                hypothesis["hypothesis"]["revisions"][0][
                    "hypothesis_revision_id"
                ],
                first_revision_id,
            )
            self.assertEqual(
                hypothesis["current_revision"]["linked_question_revision_ids"],
                [context["question"].question_revision_id],
            )

    def test_explain_without_graph_lists_hypotheses_without_creating_authority(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            context = _context(Path(directory))
            investigations = context["service"].investigations()
            investigations.create_hypothesis(
                context["investigation_id"],
                text="VER controlled the race after the opening stint.",
                linked_question_revision_ids=(context["question"].question_revision_id,),
                actor=Actor(kind="human", actor_id="nelson"),
                token=context["token"],
                revision_reason="Record first alternative",
            )
            client = TestClient(create_app())
            self.assertEqual(
                client.post("/api/analysis/open", json={"path": str(context["root"])}).status_code,
                200,
            )
            before = {
                path.relative_to(context["root"]): path.read_bytes()
                for path in context["root"].rglob("*")
                if path.is_file()
            }

            response = client.get(
                f"/api/analysis/investigations/{context['investigation_id']}/stages/explain",
                params={"mode": "bounded_review"},
            )
            self.assertEqual(response.status_code, 200, response.text)
            payload = response.json()
            self.assertFalse(payload["graph"]["available"])
            self.assertEqual(payload["graph"]["readiness"], "needs_review")
            self.assertEqual(payload["hypothesis_total"], 1)
            self.assertEqual(
                payload["hypotheses"][0]["current_revision"]["text"],
                "VER controlled the race after the opening stint.",
            )
            self.assertEqual(payload["evidence_rows"], [])
            self.assertFalse(
                (context["root"] / "investigations" / context["investigation_id"] / "evidence").exists()
            )
            self.assertEqual(before, {
                path.relative_to(context["root"]): path.read_bytes()
                for path in context["root"].rglob("*")
                if path.is_file()
            })

    def test_relationship_proposal_and_review_are_separate_stale_safe_actions(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            context = _context(Path(directory))
            investigations = context["service"].investigations()
            investigations.create_hypothesis(
                context["investigation_id"],
                text="VER won through stronger race pace.",
                linked_question_revision_ids=(context["question"].question_revision_id,),
                actor=Actor(kind="human", actor_id="nelson"),
                token=context["token"],
                revision_reason="Record pace hypothesis",
            )
            hypothesis = investigations.inspect(context["investigation_id"]).hypotheses[0]
            plan = context["service"].planning().create_or_retrieve(_planning_request(context))
            attached_plan = context["service"].planning().attach(
                context["investigation_id"], plan.plan_id,
                actor=Actor(kind="human", actor_id="nelson"), token=_current_token(context),
                reason="Attach Explain fixture Plan",
            )
            run = context["service"].execution().start(context["investigation_id"], plan.plan_id)
            context["service"].execution().attach(
                context["investigation_id"], run.run_id,
                actor=Actor(kind="human", actor_id="nelson"),
                token=MutationToken(
                    expected_record_revision=attached_plan.record_revision,
                    expected_record_fingerprint=attached_plan.record_fingerprint,
                    expected_index_revision=attached_plan.index_revision,
                    expected_index_fingerprint=attached_plan.index_fingerprint,
                ),
                reason="Attach Explain fixture Run",
            )
            evidence = context["service"].evidence()
            evidence.create_graph(context["investigation_id"], context["question"].question_revision_id)
            basis = EvidenceComparisonBasis(
                session_ids=(context["session"].session_id,),
                subject_ids=("VER", "PER"),
                method_basis="Exact provider result",
            )
            evidence.refresh_attached_runs(
                context["investigation_id"], {task.task_id: basis for task in run.tasks}
            )
            graph = evidence.store.load_graph(context["investigation_id"])
            item_id = next(pointer.record_id for pointer in graph.pointers if pointer.record_kind == "item")
            target = evidence.confirm_target(
                context["investigation_id"], context["question"].question_revision_id,
                hypothesis.hypothesis_id, hypothesis.current_revision_id,
                claim_kind="factual", comparison_basis=basis,
                actor=Actor(kind="human", actor_id="nelson"),
            )

            client = TestClient(create_app())
            self.assertEqual(client.post("/api/analysis/open", json={"path": str(context["root"])}).status_code, 200)
            stage_url = f"/api/analysis/investigations/{context['investigation_id']}/stages/explain"
            relationship_url = f"/api/analysis/investigations/{context['investigation_id']}/evidence/relationships/manual"
            stage = client.get(stage_url).json()
            proposal_payload = {
                "evidence_item_id": item_id,
                "target_id": target.target_id,
                "role": "challenges",
                "materiality": "material",
                "reason_codes": ["alternative_explanation"],
                "rationale": "The result does not isolate the proposed mechanism.",
                "actor_id": "nelson",
                "expected_graph_revision": stage["graph"]["record_revision"],
                "expected_graph_fingerprint": stage["graph"]["graph_fingerprint"],
            }
            blocked = client.post(
                relationship_url, json=proposal_payload,
                headers={"X-Workbench-Mode": "bounded_review"},
            )
            self.assertEqual(blocked.status_code, 403, blocked.text)

            proposed = client.post(
                relationship_url, json=proposal_payload,
                headers={"X-Workbench-Mode": "desktop_authoring"},
            )
            self.assertEqual(proposed.status_code, 200, proposed.text)
            self.assertEqual(proposed.json()["review_status"], "proposed")
            self.assertEqual(proposed.json()["origin"], "analyst")
            self.assertEqual(
                [pointer for pointer in evidence.store.load_graph(context["investigation_id"]).pointers if pointer.record_kind == "evaluation"],
                [],
            )

            current_stage = client.get(stage_url, params={"mode": "bounded_review"}).json()
            review_url = (
                f"/api/analysis/investigations/{context['investigation_id']}/evidence/relationships/"
                f"{proposed.json()['relationship_revision_id']}/review"
            )
            review_payload = {
                "decision": "accepted",
                "reason_codes": ["reviewed"],
                "rationale": "The alternative is material.",
                "actor_id": "nelson",
                "expected_graph_revision": current_stage["graph"]["record_revision"],
                "expected_graph_fingerprint": current_stage["graph"]["graph_fingerprint"],
            }
            accepted = client.post(
                review_url, json=review_payload,
                headers={"X-Workbench-Mode": "bounded_review"},
            )
            self.assertEqual(accepted.status_code, 200, accepted.text)
            self.assertEqual(accepted.json()["review_status"], "accepted")
            self.assertEqual(accepted.json()["parent_relationship_revision_id"], proposed.json()["relationship_revision_id"])
            after_review = evidence.store.load_graph(context["investigation_id"])
            stale = client.post(
                review_url, json=review_payload,
                headers={"X-Workbench-Mode": "bounded_review"},
            )
            self.assertEqual(stale.status_code, 409, stale.text)
            self.assertEqual(
                evidence.store.load_graph(context["investigation_id"]).graph_fingerprint,
                after_review.graph_fingerprint,
            )
            self.assertEqual(
                [pointer for pointer in after_review.pointers if pointer.record_kind == "evaluation"],
                [],
            )

    def test_explain_preserves_peer_order_matrix_roles_history_and_bytes(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            context = _context(Path(directory))
            investigations = context["service"].investigations()
            first = investigations.create_hypothesis(
                context["investigation_id"],
                text="VER won through stronger race pace.",
                linked_question_revision_ids=(context["question"].question_revision_id,),
                actor=Actor(kind="human", actor_id="nelson"),
                token=context["token"],
                revision_reason="Record pace hypothesis",
            )
            first_record = investigations.inspect(context["investigation_id"])
            second = investigations.create_hypothesis(
                context["investigation_id"],
                text="VER won through track position.",
                linked_question_revision_ids=(context["question"].question_revision_id,),
                actor=Actor(kind="human", actor_id="nelson"),
                token=_current_token(context),
                revision_reason="Record track-position alternative",
            )
            record = investigations.inspect(context["investigation_id"])
            hypotheses = list(record.hypotheses)
            first_hypothesis, second_hypothesis = hypotheses
            investigations.set_hypothesis_lifecycle(
                context["investigation_id"],
                second_hypothesis.hypothesis_id,
                lifecycle="retired",
                actor=Actor(kind="human", actor_id="nelson"),
                token=_current_token(context),
                reason="Keep the alternative as history",
            )

            plan = context["service"].planning().create_or_retrieve(_planning_request(context))
            attached_plan = context["service"].planning().attach(
                context["investigation_id"], plan.plan_id,
                actor=Actor(kind="human", actor_id="nelson"), token=_current_token(context),
                reason="Attach Explain fixture Plan",
            )
            run = context["service"].execution().start(context["investigation_id"], plan.plan_id)
            context["service"].execution().attach(
                context["investigation_id"], run.run_id,
                actor=Actor(kind="human", actor_id="nelson"),
                token=MutationToken(
                    expected_record_revision=attached_plan.record_revision,
                    expected_record_fingerprint=attached_plan.record_fingerprint,
                    expected_index_revision=attached_plan.index_revision,
                    expected_index_fingerprint=attached_plan.index_fingerprint,
                ),
                reason="Attach Explain fixture Run",
            )
            evidence = context["service"].evidence()
            evidence.create_graph(context["investigation_id"], context["question"].question_revision_id)
            basis = EvidenceComparisonBasis(
                session_ids=(context["session"].session_id,),
                subject_ids=("VER", "PER"),
                method_basis="Exact provider result",
            )
            evidence.refresh_attached_runs(
                context["investigation_id"], {task.task_id: basis for task in run.tasks}
            )
            graph = evidence.store.load_graph(context["investigation_id"])
            item_id = next(pointer.record_id for pointer in graph.pointers if pointer.record_kind == "item")
            target = evidence.confirm_target(
                context["investigation_id"], context["question"].question_revision_id,
                first_hypothesis.hypothesis_id, first_hypothesis.current_revision_id,
                claim_kind="factual", comparison_basis=basis,
                actor=Actor(kind="human", actor_id="nelson"),
            )
            proposed = evidence.propose_manual_relationship(
                context["investigation_id"], item_id, target.target_id,
                role="challenges", materiality="material",
                reason_codes=("alternative_explanation",),
                rationale="The result does not isolate the proposed mechanism.",
                actor=Actor(kind="human", actor_id="nelson"),
            )
            graph = evidence.store.load_graph(context["investigation_id"])
            accepted = evidence.review_relationship(
                context["investigation_id"], proposed.relationship_revision_id,
                decision="accepted", reason_codes=("reviewed",),
                rationale="The challenge is material.", actor=Actor(kind="human", actor_id="nelson"),
                expected_graph_revision=graph.record_revision,
                expected_graph_fingerprint=graph.graph_fingerprint,
            )
            self.assertEqual(accepted.review_status, "accepted")

            client = TestClient(create_app())
            self.assertEqual(client.post("/api/analysis/open", json={"path": str(context["root"])}).status_code, 200)
            before = {
                path.relative_to(context["root"]): path.read_bytes()
                for path in context["root"].rglob("*") if path.is_file()
            }
            url = f"/api/analysis/investigations/{context['investigation_id']}/stages/explain"
            response = client.get(url, params={"evidence_limit": 1, "relationship_limit": 1})
            self.assertEqual(response.status_code, 200, response.text)
            payload = response.json()
            self.assertTrue(payload["graph"]["available"])
            self.assertEqual(
                [item["hypothesis"]["hypothesis_id"] for item in payload["hypotheses"]],
                [first_hypothesis.hypothesis_id, second_hypothesis.hypothesis_id],
            )
            self.assertEqual([item["hypothesis"]["lifecycle"] for item in payload["hypotheses"]], ["active", "retired"])
            self.assertEqual(payload["hypotheses"][0]["target"]["target_id"], target.target_id)
            self.assertTrue(payload["hypotheses"][0]["target_current"])
            self.assertEqual(len(payload["evidence_rows"]), 1)
            cell = payload["evidence_rows"][0]["relationships"][0]
            self.assertEqual(cell["relationship"]["role"], "challenges")
            self.assertEqual(cell["relationship"]["review_status"], "accepted")
            self.assertEqual(cell["freshness"], "current")
            self.assertEqual(payload["relationship_total"], 2)
            self.assertIsNotNone(payload["next_relationship_cursor"])
            history = client.get(
                url,
                params={
                    "relationship_cursor": payload["next_relationship_cursor"],
                    "relationship_limit": 1,
                },
            )
            self.assertEqual(history.status_code, 200, history.text)
            self.assertEqual(len(history.json()["relationship_history"]), 1)
            self.assertEqual(before, {
                path.relative_to(context["root"]): path.read_bytes()
                for path in context["root"].rglob("*") if path.is_file()
            })


def _context(root: Path) -> dict:
    service = AnalysisService(root)
    analysis = service.create("Workbench")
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
    session_id = analysis.sessions[0].session_id
    investigations = service.investigations()
    empty = investigations.list()
    result = investigations.create(
        title="Race chronology",
        actor=Actor(kind="human", actor_id="nelson"),
        expected_index_revision=empty.index_revision,
        expected_index_fingerprint=empty.index_fingerprint,
        question=_question(session_id),
    )
    record = investigations.inspect(result.investigation_id)
    question = record.question_revisions[0]
    return {
        "root": root,
        "service": service,
        "analysis": analysis,
        "session": analysis.sessions[0],
        "investigation_id": result.investigation_id,
        "question": question,
        "token": MutationToken(
            expected_record_revision=result.record_revision,
            expected_record_fingerprint=result.record_fingerprint,
            expected_index_revision=result.index_revision,
            expected_index_fingerprint=result.index_fingerprint,
        ),
        "record_path": root
        / "investigations"
        / result.investigation_id
        / "investigation.json",
        "index_path": root / "investigations" / "index.json",
    }


def _current_token(context: dict) -> MutationToken:
    record = context["service"].investigations().inspect(context["investigation_id"])
    index = context["service"].investigations().store.load_index()
    return MutationToken(
        expected_record_revision=record.record_revision,
        expected_record_fingerprint=record.record_fingerprint,
        expected_index_revision=index.index_revision,
        expected_index_fingerprint=index.index_fingerprint,
    )


def _evaluated_context(context: dict, *, gap_rule_count: int = 3) -> dict:
    rules = tuple(
        GapProposalRule(
            rule_id=f"workbench.gap.{index}",
            rule_version=1,
            gap_kinds=("missing_measurement",),
            capability_id="race.classification",
            capability_version=1,
            result_type="race_classification",
            result_schema_version=1,
            expected_observations=("A typed classification observation",),
            directional_bearing=("Compare the declared alternatives",),
            resource_expectation="small",
            limitations=("Classification does not identify mechanism",),
        )
        for index in range(gap_rule_count)
    )
    evidence = EvidenceService(
        context["root"], gap_rules=GapProposalRuleRegistry(rules)
    )
    investigations = context["service"].investigations()
    investigations.create_hypothesis(
        context["investigation_id"],
        text="VER won through stronger race pace.",
        linked_question_revision_ids=(context["question"].question_revision_id,),
        actor=Actor(kind="human", actor_id="nelson"),
        token=context["token"],
        revision_reason="Record a bounded-gap target",
    )
    hypothesis = investigations.inspect(context["investigation_id"]).hypotheses[0]
    evidence.create_graph(
        context["investigation_id"], context["question"].question_revision_id
    )
    basis = EvidenceComparisonBasis(
        session_ids=(context["session"].session_id,),
        subject_ids=("VER", "PER"),
        method_basis="Exact declared comparison",
    )
    target = evidence.confirm_target(
        context["investigation_id"],
        context["question"].question_revision_id,
        hypothesis.hypothesis_id,
        hypothesis.current_revision_id,
        claim_kind="factual",
        comparison_basis=basis,
        actor=Actor(kind="human", actor_id="nelson"),
    )
    evidence.refresh_candidates(context["investigation_id"], target.target_id)
    graph = evidence.store.load_graph(context["investigation_id"])
    evaluation = evidence.evaluate(
        context["investigation_id"],
        target.target_id,
        disposition="unresolved",
        reason_codes=("more_evidence_needed",),
        rationale="The current evidence cannot resolve the proposed mechanism.",
        actor=Actor(kind="human", actor_id="nelson"),
        expected_graph_revision=graph.record_revision,
        expected_graph_fingerprint=graph.graph_fingerprint,
    )
    return {**context, "evidence": evidence, "evaluation": evaluation}


def _planning_request(context: dict) -> PlanningRequest:
    session = context["session"]
    snapshot = session.snapshot
    assert snapshot is not None
    question = context["question"]
    return PlanningRequest(
        analysis_id=context["analysis"].analysis_id,
        investigation_id=context["investigation_id"],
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


def _planning_request_two_goals(context: dict) -> PlanningRequest:
    request = _planning_request(context)
    return request.model_copy(
        update={
            "goals": (
                PlanningGoal(
                    goal_id="stops-first",
                    result_type="pit_stop_sequence",
                    result_schema_version=1,
                    session_id=context["session"].session_id,
                    origin="analyst_selection",
                ),
                PlanningGoal(
                    goal_id="classification-second",
                    result_type="race_classification",
                    result_schema_version=1,
                    session_id=context["session"].session_id,
                    origin="analyst_selection",
                ),
            )
        }
    )


def _question(session_id: str) -> QuestionContent:
    provenance = SelectionProvenance(
        origin="analyst",
        confirmed_by="nelson",
        confirmed_at=datetime(2026, 9, 8, tzinfo=timezone.utc),
    )
    return QuestionContent(
        question_text="What recorded events accompanied VER's race?",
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
        intended_use="Recorded chronology",
    )


if __name__ == "__main__":
    unittest.main()
