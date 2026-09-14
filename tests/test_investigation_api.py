from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from f1_telemetry_charts.analysis.workspace import AnalysisService
from f1_telemetry_charts.config.models import SessionConfig
from f1_telemetry_charts.ui.server import create_app


class InvestigationApiTests(unittest.TestCase):
    def test_bounded_create_inspect_lifecycle_and_stale_contract(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            analysis_service = AnalysisService(root)
            analysis = analysis_service.create("API Analysis")
            analysis = analysis_service.add_session(
                analysis,
                session=SessionConfig(season=2023, event="Bahrain", session="R"),
                drivers=["HAM", "VER"],
                load=False,
            )
            session_id = analysis.sessions[0].session_id
            client = TestClient(create_app())
            opened = client.post("/api/analysis/open", json={"path": str(root)})
            self.assertEqual(opened.status_code, 200)

            listed = client.get("/api/analysis/investigations")
            self.assertEqual(listed.status_code, 200)
            empty = listed.json()
            self.assertEqual(empty["items"], [])
            self.assertIsNone(empty["focused_investigation_id"])
            self.assertFalse((root / "investigations").exists())

            question = {
                "question_text": "How did HAM's direct gap to VER change?",
                "requested_answer_mode": "descriptive",
                "sessions": [
                    {
                        "session_id": session_id,
                        "event_year": 2023,
                        "event_name": "Bahrain",
                        "session_name": "R",
                        "competitive_session_type": "race",
                        "provenance": _provenance(),
                    }
                ],
                "focal_subjects": [
                    {
                        "subject_id": "HAM",
                        "subject_kind": "driver",
                        "provenance": _provenance(),
                    }
                ],
                "comparison_subjects": [
                    {
                        "subject_id": "VER",
                        "subject_kind": "driver",
                        "provenance": _provenance(),
                    }
                ],
                "intended_use": "Analyst comparison",
            }
            created = client.post(
                "/api/analysis/investigations",
                json={
                    "title": "Gap review",
                    "actor_id": "nelson",
                    "expected_index_revision": empty["index_revision"],
                    "expected_index_fingerprint": empty["index_fingerprint"],
                    "question": question,
                },
            )
            self.assertEqual(created.status_code, 200, created.text)
            result = created.json()
            investigation_id = result["investigation_id"]

            after_create = client.get("/api/analysis/investigations").json()
            self.assertIsNone(after_create["focused_investigation_id"])
            self.assertIn("updated_at", after_create["items"][0])

            summary = client.get(f"/api/analysis/investigations/{investigation_id}")
            self.assertEqual(summary.status_code, 200)
            self.assertNotIn("audit_entries", summary.json())
            questions = client.get(
                f"/api/analysis/investigations/{investigation_id}/collections/question_revisions",
                params={"limit": 1},
            )
            self.assertEqual(questions.status_code, 200, questions.text)
            self.assertEqual(len(questions.json()["items"]), 1)

            request = {
                "actor_id": "nelson",
                "reason": "Start investigation",
                "token": {
                    "expected_record_revision": result["record_revision"],
                    "expected_record_fingerprint": result["record_fingerprint"],
                    "expected_index_revision": result["index_revision"],
                    "expected_index_fingerprint": result["index_fingerprint"],
                },
            }
            unresolved_reference = client.post(
                f"/api/analysis/investigations/{investigation_id}/references",
                json={
                    **request,
                    "reason": "Attempt exact plan attachment",
                    "authority_kind": "plan",
                    "record_id": "missing-plan",
                    "governing_version": "SPEC-016-v1",
                    "semantic_fingerprint": "c" * 64,
                    "question_revision_id": questions.json()["items"][0][
                        "question_revision_id"
                    ],
                },
            )
            self.assertEqual(unresolved_reference.status_code, 404)
            activated = client.post(
                f"/api/analysis/investigations/{investigation_id}/lifecycle/activate",
                json=request,
            )
            self.assertEqual(activated.status_code, 200, activated.text)
            stale = client.post(
                f"/api/analysis/investigations/{investigation_id}/lifecycle/complete",
                json=request,
            )
            self.assertEqual(stale.status_code, 409)
            self.assertEqual(stale.json()["next_safe_action"], "refresh")

            focused = client.post(
                f"/api/analysis/investigations/{investigation_id}/focus",
                json={
                    "actor_id": "nelson",
                    "reason": "Select investigation in Workbench",
                    "token": {
                        "expected_record_revision": activated.json()["record_revision"],
                        "expected_record_fingerprint": activated.json()["record_fingerprint"],
                        "expected_index_revision": activated.json()["index_revision"],
                        "expected_index_fingerprint": activated.json()["index_fingerprint"],
                    },
                },
            )
            self.assertEqual(focused.status_code, 200, focused.text)
            self.assertEqual(
                client.get("/api/analysis/investigations").json()[
                    "focused_investigation_id"
                ],
                investigation_id,
            )

            audit = client.get(f"/api/analysis/investigations/{investigation_id}/audit")
            self.assertEqual(audit.status_code, 200, audit.text)
            self.assertEqual(len(audit.json()["items"]), 3)


def _provenance() -> dict:
    return {
        "origin": "analyst",
        "confirmed_by": "nelson",
        "confirmed_at": "2026-09-04T00:00:00Z",
    }


if __name__ == "__main__":
    unittest.main()
