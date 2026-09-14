from __future__ import annotations

import unittest

from fastapi.testclient import TestClient
from pydantic import ValidationError

from f1_telemetry_charts.analysis.investigations import (
    CatalogueParameterValue,
    CatalogueSelectionRequest,
    QuestionTemplateDescriptor,
    built_in_f1_relationship_rule_registry,
    built_in_question_catalogue,
)
from f1_telemetry_charts.ui.server import create_app


class QuestionCatalogueTests(unittest.TestCase):
    def test_catalogue_has_approved_identity_order_and_scope(self) -> None:
        inspection = built_in_question_catalogue().inspect()

        self.assertEqual(inspection.catalogue_id, "f1-question-catalogue")
        self.assertEqual(inspection.catalogue_version, 1)
        self.assertEqual(len(inspection.items), 6)
        self.assertEqual(
            tuple(item.template_id for item in inspection.items),
            (
                "f1.race.recorded-chronology",
                "f1.race.direct-gap-interval",
                "f1.race.pit-cycle-comparison",
                "f1.race.stint-pace-evolution",
                "f1.qualifying.margins-sectors",
                "f1.practice.matched-long-runs",
            ),
        )
        self.assertEqual(tuple(item.order for item in inspection.items), (1, 2, 3, 4, 5, 6))
        self.assertTrue(all(item.one_session_only for item in inspection.items))
        self.assertEqual(len(inspection.relationship_rules), 7)

    def test_all_goal_mappings_resolve_without_becoming_capabilities(self) -> None:
        catalogue = built_in_question_catalogue()
        inspection = catalogue.inspect()

        for template in inspection.items:
            self.assertEqual(catalogue.compatibility(template.template_id), "compatible")
            self.assertTrue(all(not goal.result_type.startswith("f1.") for goal in template.required_goals))
        self.assertEqual(catalogue.compatibility("f1.race.unknown"), "unsupported")

    def test_display_only_edit_does_not_change_semantic_fingerprint(self) -> None:
        template = built_in_question_catalogue().inspect().items[0]
        display_edit = template.model_copy(
            update={"display_name": "Chronology", "question_text": "Display-only wording", "order": 6}
        )
        semantic_edit = template.model_copy(
            update={"safe_answer_boundary": "A materially different answer contract."}
        )

        self.assertEqual(display_edit.semantic_fingerprint, template.semantic_fingerprint)
        self.assertNotEqual(semantic_edit.semantic_fingerprint, template.semantic_fingerprint)

    def test_pit_cycle_default_is_visible_and_requires_confirmation(self) -> None:
        catalogue = built_in_question_catalogue()
        request = CatalogueSelectionRequest(
            template_id="f1.race.pit-cycle-comparison",
            competitive_session_type="race",
            claim_kind="comparative",
            parameter_values=(
                _confirmed("focal_driver", "VER"),
                _confirmed("rival_driver", "PER"),
                _confirmed("focal_stop", "VER-stop-1"),
            ),
        )
        proposal = catalogue.propose(request)

        self.assertEqual(proposal.state, "needs_input")
        self.assertIn("unconfirmed_parameter:post_stop_window", proposal.diagnostics)
        self.assertEqual(
            next(item.value for item in proposal.proposed_parameters if item.name == "post_stop_window"),
            3,
        )
        ready = catalogue.propose(
            request.model_copy(
                update={
                    "parameter_values": (*request.parameter_values, _confirmed("post_stop_window", 5))
                }
            )
        )
        self.assertEqual(ready.state, "ready")

    def test_scope_and_claim_fail_honestly_without_fallback(self) -> None:
        catalogue = built_in_question_catalogue()
        sprint = catalogue.propose(
            CatalogueSelectionRequest(
                template_id="f1.race.recorded-chronology",
                competitive_session_type="sprint",
                claim_kind="factual",
                parameter_values=(_confirmed("focal_driver", "VER"),),
            )
        )
        causal = catalogue.propose(
            CatalogueSelectionRequest(
                template_id="f1.practice.matched-long-runs",
                competitive_session_type="practice",
                claim_kind="causal",
            )
        )
        unknown = catalogue.propose(
            CatalogueSelectionRequest(
                template_id="f1.race.not-a-template",
                competitive_session_type="race",
                claim_kind="factual",
            )
        )

        self.assertEqual(sprint.state, "unavailable")
        self.assertIn("unsupported_session_type", sprint.diagnostics)
        self.assertEqual(causal.state, "not_identifiable")
        self.assertIn("non_identifiable_claim", causal.diagnostics)
        self.assertEqual(unknown.diagnostics, ("unsupported_template_version",))

    def test_practice_hidden_state_limit_is_always_attached(self) -> None:
        template = built_in_question_catalogue().get("f1.practice.matched-long-runs")
        limitation = " ".join(template.limitations).lower()
        for term in (
            "fuel", "deployment mode", "setup", "tyre preparation", "cooling", "traffic",
            "programme", "management", "damage", "intent",
        ):
            self.assertIn(term, limitation)

    def test_runtime_relationship_registry_is_finite_and_ordered(self) -> None:
        rules = built_in_f1_relationship_rule_registry().rules
        self.assertEqual(len(rules), 7)
        self.assertEqual(tuple(item.precedence for item in rules), tuple(range(1, 8)))
        directional = rules[:3]
        self.assertTrue(all(item.requires_expected_observation for item in directional))
        self.assertTrue(all(item.availabilities == ("available",) for item in directional))
        self.assertTrue(all(item.required_source_reason_codes for item in directional))
        restraint = rules[-1]
        self.assertEqual(restraint.role, "insufficient")

    def test_catalogue_text_is_bounded_inert_data(self) -> None:
        template = built_in_question_catalogue().inspect().items[0]
        with self.assertRaises(ValidationError):
            QuestionTemplateDescriptor.model_validate(
                {**template.model_dump(mode="json"), "question_text": "x" * 501}
            )

    def test_read_and_proposal_apis_are_side_effect_free(self) -> None:
        client = TestClient(create_app())
        listed = client.get("/api/analysis/question-catalogue")
        detail = client.get("/api/analysis/question-catalogue/f1.race.direct-gap-interval")
        proposal = client.post(
            "/api/analysis/question-catalogue/proposals",
            json={
                "template_id": "f1.race.direct-gap-interval",
                "competitive_session_type": "race",
                "claim_kind": "comparative",
                "parameter_values": [
                    _confirmed("focal_driver", "VER").model_dump(mode="json"),
                    _confirmed("reference_driver", "PER").model_dump(mode="json"),
                    _confirmed("start_lap", 10).model_dump(mode="json"),
                    _confirmed("end_lap", 20).model_dump(mode="json"),
                ],
            },
        )

        self.assertEqual(listed.status_code, 200, listed.text)
        self.assertEqual(len(listed.json()["items"]), 6)
        self.assertEqual(detail.status_code, 200, detail.text)
        self.assertEqual(proposal.status_code, 200, proposal.text)
        self.assertEqual(proposal.json()["state"], "ready")


def _confirmed(name: str, value: str | int | tuple[str, ...]) -> CatalogueParameterValue:
    return CatalogueParameterValue(
        name=name,
        value=value,
        confirmed=True,
        confirmation_id=f"confirmation-{name}",
    )


if __name__ == "__main__":
    unittest.main()
