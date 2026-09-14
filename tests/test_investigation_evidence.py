from __future__ import annotations

import tempfile
import unittest
import json
from datetime import datetime, timezone
from pathlib import Path

from pydantic import ValidationError

from f1_telemetry_charts.analysis.findings import AnalyticalResultRecord
from f1_telemetry_charts.analysis.investigations import (
    Actor,
    EvidenceComparisonBasis,
    EvidenceEligibilityError,
    EvidenceScopeSelection,
    EvidenceItem,
    EvidenceService,
    ExpectedObservationPredicate,
    GapProposalRule,
    GapProposalRuleRegistry,
    MutationToken,
    QuestionContent,
    PlanningGoal,
    PlanningRequest,
    SnapshotMetadata,
    PlanStore,
    RelationshipRule,
    RelationshipRuleRegistry,
    SelectionProvenance,
    SessionSelection,
    SubjectSelection,
    TaskResultEnvelope,
)
from f1_telemetry_charts.analysis.investigations.execution_models import (
    result_envelope_payload,
)
from f1_telemetry_charts.analysis.investigations.serialization import (
    atomic_write_json,
    semantic_fingerprint,
)
from f1_telemetry_charts.analysis.workspace import AnalysisService
from f1_telemetry_charts.config.models import DataCacheConfig, SessionConfig
from f1_telemetry_charts.ui.server import create_app
from fastapi.testclient import TestClient
from f1_telemetry_charts.data import SessionDataset


NOW = datetime(2026, 9, 7, 12, tzinfo=timezone.utc)


class InvestigationEvidenceTests(unittest.TestCase):
    def test_unavailable_feasibility_is_non_directional_and_can_be_human_evaluated(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            context = _context(Path(directory))
            snapshot = context["analysis"].sessions[0].snapshot
            assert snapshot is not None
            request = PlanningRequest(
                analysis_id=context["analysis"].analysis_id,
                investigation_id=context["investigation_id"],
                question_revision_id=context["question_revision_id"],
                question_fingerprint=context["question_fingerprint"],
                goals=(
                    PlanningGoal(
                        goal_id="unregistered-measurement",
                        result_type="unregistered_result",
                        result_schema_version=1,
                        session_id=context["session_id"],
                        origin="analyst_selection",
                    ),
                ),
                snapshots=(
                    SnapshotMetadata(
                        session_id=context["session_id"],
                        competitive_session_type="race",
                        snapshot_id=snapshot.snapshot_id,
                        dataset_hash=snapshot.dataset_hash,
                        dataset_fields=tuple(sorted(SessionDataset.model_fields)),
                        metadata={"session": "Race"},
                        coverage=snapshot.coverage,
                    ),
                ),
            )
            plan = context["service"].planning().create_or_retrieve(request)
            self.assertTrue(plan.diagnostics)
            item = context["evidence"].normalize_feasibility(
                context["investigation_id"],
                context["question_revision_id"],
                plan,
                plan.diagnostics[0],
                context["basis"],
                source_relative_path=PlanStore(context["root"]).relative_path(
                    context["investigation_id"], plan.plan_id
                ),
            )
            self.assertIn(item.availability, {"unavailable", "not_identifiable"})
            target = context["evidence"].confirm_target(
                context["investigation_id"],
                context["question_revision_id"],
                context["hypothesis_id"],
                context["hypothesis_revision_id"],
                claim_kind="factual",
                comparison_basis=context["basis"],
                actor=context["actor"],
            )
            with self.assertRaises(EvidenceEligibilityError):
                context["evidence"].propose_manual_relationship(
                    context["investigation_id"],
                    item.evidence_item_id,
                    target.target_id,
                    role="challenges",
                    materiality="material",
                    reason_codes=("missing",),
                    rationale="A missing result is not adverse evidence.",
                    actor=context["actor"],
                )
            graph = context["evidence"].store.load_graph(context["investigation_id"])
            relationship = context["evidence"].propose_manual_relationship(
                context["investigation_id"],
                item.evidence_item_id,
                target.target_id,
                role="insufficient",
                materiality="material",
                reason_codes=("required_evidence_unavailable",),
                rationale="The registered catalogue cannot produce this evidence.",
                actor=context["actor"],
                expected_graph_revision=graph.record_revision,
                expected_graph_fingerprint=graph.graph_fingerprint,
            )
            context["evidence"].refresh_candidates(
                context["investigation_id"], target.target_id
            )
            graph = context["evidence"].store.load_graph(context["investigation_id"])
            reviewed = context["evidence"].review_relationship(
                context["investigation_id"],
                relationship.relationship_revision_id,
                decision="accepted",
                reason_codes=("reviewed_unavailable",),
                rationale="The missing evidence is material.",
                actor=context["actor"],
                expected_graph_revision=graph.record_revision,
                expected_graph_fingerprint=graph.graph_fingerprint,
            )
            graph = context["evidence"].store.load_graph(context["investigation_id"])
            evaluation = context["evidence"].evaluate(
                context["investigation_id"],
                target.target_id,
                disposition="unavailable",
                reason_codes=("required_evidence_unavailable",),
                rationale="The required evidence is unavailable.",
                actor=context["actor"],
                expected_graph_revision=graph.record_revision,
                expected_graph_fingerprint=graph.graph_fingerprint,
            )
            self.assertEqual(evaluation.disposition, "unavailable")
            self.assertEqual(reviewed.role, "insufficient")

    def test_source_change_stales_only_dependent_review_layers(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            context = _reviewed_context(
                Path(directory), gap_rules=GapProposalRuleRegistry()
            )
            evidence = context["evidence"]
            graph = evidence.store.load_graph(context["investigation_id"])
            evaluation = evidence.store.load_record(
                graph, "evaluation", context["evaluation_id"]
            )
            item = next(
                evidence.store.load_pointer(graph, pointer)
                for pointer in graph.pointers
                if pointer.record_kind == "item"
            )
            self.assertEqual(evidence.evaluation_freshness(graph, evaluation), "current")
            source_path = context["root"] / item.source.relative_path
            raw = json.loads(source_path.read_text(encoding="utf-8"))
            raw["envelope_fingerprint"] = "f" * 64
            source_path.write_text(json.dumps(raw), encoding="utf-8")
            self.assertEqual(evidence.item_freshness(item), "outdated")
            self.assertEqual(
                evidence.relationship_freshness(graph, context["relationship"]),
                "outdated",
            )
            self.assertEqual(evidence.evaluation_freshness(graph, evaluation), "outdated")
            self.assertEqual(evidence.readiness(graph), "stale")

    def test_local_api_separates_target_relationship_evaluation_and_scope_actions(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            context = _context(Path(directory))
            envelope, relative = _write_envelope(context["root"], context["session_id"])
            item = context["evidence"].normalize_result(
                context["investigation_id"],
                context["question_revision_id"],
                envelope,
                context["basis"],
                source_relative_path=relative,
            )
            client = TestClient(create_app())
            opened = client.post("/api/analysis/open", json={"path": str(context["root"])})
            self.assertEqual(opened.status_code, 200, opened.text)
            target_response = client.post(
                f"/api/analysis/investigations/{context['investigation_id']}/evidence/targets",
                json={
                    "question_revision_id": context["question_revision_id"],
                    "hypothesis_id": context["hypothesis_id"],
                    "hypothesis_revision_id": context["hypothesis_revision_id"],
                    "claim_kind": "factual",
                    "comparison_basis": context["basis"].model_dump(mode="json"),
                    "actor_id": "nelson",
                },
            )
            self.assertEqual(target_response.status_code, 200, target_response.text)
            target = target_response.json()
            graph_before_proposal = client.get(
                f"/api/analysis/investigations/{context['investigation_id']}/evidence"
            ).json()["graph"]
            proposed_response = client.post(
                f"/api/analysis/investigations/{context['investigation_id']}/evidence/relationships/manual",
                json={
                    "evidence_item_id": item.evidence_item_id,
                    "target_id": target["target_id"],
                    "role": "contextualizes",
                    "materiality": "material",
                    "reason_codes": ["relevant_context"],
                    "rationale": "Relevant typed context without directional interpretation.",
                    "actor_id": "nelson",
                    "expected_graph_revision": graph_before_proposal["record_revision"],
                    "expected_graph_fingerprint": graph_before_proposal["graph_fingerprint"],
                },
            )
            self.assertEqual(proposed_response.status_code, 200, proposed_response.text)
            proposed = proposed_response.json()
            candidates = client.post(
                f"/api/analysis/investigations/{context['investigation_id']}/evidence/targets/{target['target_id']}/candidates/refresh"
            )
            self.assertEqual(candidates.status_code, 200, candidates.text)
            inspection = client.get(
                f"/api/analysis/investigations/{context['investigation_id']}/evidence"
            ).json()
            graph = inspection["graph"]
            stale = client.post(
                f"/api/analysis/investigations/{context['investigation_id']}/evidence/relationships/{proposed['relationship_revision_id']}/review",
                json={
                    "decision": "accepted",
                    "reason_codes": ["reviewed"],
                    "rationale": "Reviewed.",
                    "actor_id": "nelson",
                    "expected_graph_revision": graph["record_revision"] - 1,
                    "expected_graph_fingerprint": graph["graph_fingerprint"],
                },
            )
            self.assertEqual(stale.status_code, 409, stale.text)
            reviewed_response = client.post(
                f"/api/analysis/investigations/{context['investigation_id']}/evidence/relationships/{proposed['relationship_revision_id']}/review",
                json={
                    "decision": "accepted",
                    "reason_codes": ["reviewed"],
                    "rationale": "Reviewed.",
                    "actor_id": "nelson",
                    "expected_graph_revision": graph["record_revision"],
                    "expected_graph_fingerprint": graph["graph_fingerprint"],
                },
            )
            self.assertEqual(reviewed_response.status_code, 200, reviewed_response.text)
            reviewed = reviewed_response.json()
            graph = client.get(
                f"/api/analysis/investigations/{context['investigation_id']}/evidence"
            ).json()["graph"]
            evaluation_response = client.post(
                f"/api/analysis/investigations/{context['investigation_id']}/evidence/evaluations",
                json={
                    "target_id": target["target_id"],
                    "disposition": "unresolved",
                    "reason_codes": ["context_only"],
                    "rationale": "Current evidence is contextual only.",
                    "actor_id": "nelson",
                    "expected_graph_revision": graph["record_revision"],
                    "expected_graph_fingerprint": graph["graph_fingerprint"],
                },
            )
            self.assertEqual(evaluation_response.status_code, 200, evaluation_response.text)
            evaluation = evaluation_response.json()
            graph = client.get(
                f"/api/analysis/investigations/{context['investigation_id']}/evidence"
            ).json()["graph"]
            scope = client.post(
                f"/api/analysis/investigations/{context['investigation_id']}/evidence/scopes",
                json={
                    "selections": [
                        {
                            "evidence_item_id": item.evidence_item_id,
                            "relationship_revision_id": reviewed["relationship_revision_id"],
                            "evaluation_id": evaluation["evaluation_id"],
                            "inclusion_role": "context",
                        }
                    ],
                    "rationale": "Promote reviewed context.",
                    "actor_id": "nelson",
                    "expected_graph_revision": graph["record_revision"],
                    "expected_graph_fingerprint": graph["graph_fingerprint"],
                },
            )
            self.assertEqual(scope.status_code, 200, scope.text)
            records = client.get(
                f"/api/analysis/investigations/{context['investigation_id']}/evidence/records",
                params={"limit": 2},
            )
            self.assertEqual(records.status_code, 200, records.text)
            self.assertEqual(len(records.json()["items"]), 2)
            self.assertIsNotNone(records.json()["next_cursor"])

    def test_normalization_is_content_addressed_deduplicated_and_source_backed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            context = _context(Path(directory))
            evidence = context["evidence"]
            envelope, relative_path = _write_envelope(context["root"], context["session_id"])
            first = evidence.normalize_result(
                context["investigation_id"],
                context["question_revision_id"],
                envelope,
                context["basis"],
                source_relative_path=relative_path,
            )
            second = evidence.normalize_result(
                context["investigation_id"],
                context["question_revision_id"],
                envelope,
                context["basis"],
                source_relative_path=relative_path,
            )
            self.assertEqual(first.evidence_item_id, second.evidence_item_id)
            self.assertEqual(evidence.item_freshness(first), "current")
            self.assertEqual(evidence.inspect(context["investigation_id"]).total_count, 1)
            with self.assertRaises(ValidationError):
                EvidenceItem.model_validate({**first.model_dump(mode="json"), "score": 0.9})

    def test_relationship_review_evaluation_and_scope_are_separate_human_actions(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            rule = RelationshipRule(
                rule_id="test.expected-observation",
                rule_version=1,
                item_kinds=("analytical_result",),
                claim_kinds=("factual",),
                role="supports",
                materiality="material",
                reason_codes=("observation_matches",),
            )
            context = _context(
                Path(directory), relationship_rules=RelationshipRuleRegistry((rule,))
            )
            evidence = context["evidence"]
            envelope, relative_path = _write_envelope(context["root"], context["session_id"])
            item = evidence.normalize_result(
                context["investigation_id"],
                context["question_revision_id"],
                envelope,
                context["basis"],
                source_relative_path=relative_path,
            )
            target = evidence.confirm_target(
                context["investigation_id"],
                context["question_revision_id"],
                context["hypothesis_id"],
                context["hypothesis_revision_id"],
                claim_kind="factual",
                comparison_basis=context["basis"],
                expected_observations=(
                    ExpectedObservationPredicate(
                        predicate_id="winner-is-ver",
                        field="winner",
                        operator="equals",
                        expected_value="VER",
                    ),
                ),
                actor=context["actor"],
            )
            candidate = evidence.refresh_candidates(
                context["investigation_id"], target.target_id
            )
            self.assertEqual(candidate.entries[0].accounting_status, "proposed")
            graph = evidence.store.load_graph(context["investigation_id"])
            relationship_id = candidate.entries[0].relationship_revision_id
            assert relationship_id is not None
            with self.assertRaises(EvidenceEligibilityError):
                evidence.evaluate(
                    context["investigation_id"],
                    target.target_id,
                    disposition="supported",
                    reason_codes=("review",),
                    rationale="Premature",
                    actor=context["actor"],
                    expected_graph_revision=graph.record_revision,
                    expected_graph_fingerprint=graph.graph_fingerprint,
                )
            relationship = evidence.review_relationship(
                context["investigation_id"],
                relationship_id,
                decision="accepted",
                reason_codes=("analyst_confirmed",),
                rationale="The typed result matches the declared observation.",
                actor=context["actor"],
                expected_graph_revision=graph.record_revision,
                expected_graph_fingerprint=graph.graph_fingerprint,
            )
            graph = evidence.store.load_graph(context["investigation_id"])
            evaluation = evidence.evaluate(
                context["investigation_id"],
                target.target_id,
                disposition="supported",
                reason_codes=("material_support",),
                rationale="Accepted current material support is present.",
                actor=context["actor"],
                expected_graph_revision=graph.record_revision,
                expected_graph_fingerprint=graph.graph_fingerprint,
            )
            graph = evidence.store.load_graph(context["investigation_id"])
            self.assertEqual(evidence.readiness(graph), "ready_for_scope")
            scope = evidence.create_scope(
                context["investigation_id"],
                (
                    EvidenceScopeSelection(
                        evidence_item_id=item.evidence_item_id,
                        relationship_revision_id=relationship.relationship_revision_id,
                        evaluation_id=evaluation.evaluation_id,
                        inclusion_role="candidate_finding",
                    ),
                ),
                rationale="Promote the reviewed result identity only.",
                actor=context["actor"],
                expected_graph_revision=graph.record_revision,
                expected_graph_fingerprint=graph.graph_fingerprint,
            )
            self.assertEqual(scope.selections[0].evidence_item_id, item.evidence_item_id)
            self.assertFalse((context["root"] / "report.json").exists())

    def test_non_result_directional_and_unsupported_causal_roles_are_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            context = _context(Path(directory))
            evidence = context["evidence"]
            envelope, relative_path = _write_envelope(context["root"], context["session_id"])
            item = evidence.normalize_result(
                context["investigation_id"],
                context["question_revision_id"],
                envelope,
                context["basis"],
                source_relative_path=relative_path,
            )
            target = evidence.confirm_target(
                context["investigation_id"],
                context["question_revision_id"],
                context["hypothesis_id"],
                context["hypothesis_revision_id"],
                claim_kind="causal",
                comparison_basis=context["basis"],
                actor=context["actor"],
            )
            with self.assertRaises(EvidenceEligibilityError):
                evidence.propose_manual_relationship(
                    context["investigation_id"],
                    item.evidence_item_id,
                    target.target_id,
                    role="supports",
                    materiality="material",
                    reason_codes=("association",),
                    rationale="Association does not establish cause.",
                    actor=context["actor"],
                )
            with self.assertRaises(EvidenceEligibilityError):
                evidence.propose_manual_relationship(
                    context["investigation_id"],
                    item.evidence_item_id,
                    target.target_id,
                    role="contradicts",
                    materiality="material",
                    reason_codes=("absence",),
                    rationale="Absence is not contradiction.",
                    actor=context["actor"],
                )

    def test_gap_generation_is_bounded_and_acceptance_only_returns_planning_request(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            rules = tuple(
                GapProposalRule(
                    rule_id=f"rule-{index}",
                    rule_version=1,
                    gap_kinds=("missing_measurement",),
                    capability_id=f"capability-{index}",
                    capability_version=1,
                    result_type=f"result-{index}",
                    result_schema_version=1,
                    expected_observations=("A typed observation",),
                    directional_bearing=("Compare the declared alternatives",),
                    resource_expectation="small",
                )
                for index in range(5)
            )
            context = _reviewed_context(
                Path(directory), gap_rules=GapProposalRuleRegistry(rules)
            )
            evidence = context["evidence"]
            gaps = tuple(
                evidence.create_gap(
                    context["investigation_id"],
                    context["evaluation_id"],
                    kind="missing_measurement",
                    reason_codes=(f"next_measurement_needed_{index}",),
                )
                for index in range(5)
            )
            with self.assertRaises(EvidenceEligibilityError):
                evidence.create_gap(
                    context["investigation_id"],
                    context["evaluation_id"],
                    kind="missing_measurement",
                    reason_codes=("one_too_many",),
                )
            proposal_sets = evidence.generate_gap_proposals(
                context["investigation_id"], context["evaluation_id"]
            )
            proposal_set = proposal_sets[0]
            self.assertEqual(len(proposal_set.proposals), 3)
            self.assertEqual(proposal_set.eligible_total, 5)
            self.assertTrue(proposal_set.truncated)
            self.assertEqual(sum(len(item.proposals) for item in proposal_sets), 8)
            graph = evidence.store.load_graph(context["investigation_id"])
            request = evidence.accept_gap_proposal(
                context["investigation_id"],
                proposal_set.proposal_set_id,
                proposal_set.proposals[0].proposal_id,
                actor=context["actor"],
                rationale="Investigate this bounded gap.",
                expected_graph_revision=graph.record_revision,
                expected_graph_fingerprint=graph.graph_fingerprint,
            )
            self.assertEqual(len(request.goals), 1)
            self.assertFalse((context["root"] / "investigations" / context["investigation_id"] / "plans").exists())
            self.assertEqual(gaps[0].stop_state, "awaiting_human")


def _context(
    root: Path,
    *,
    relationship_rules: RelationshipRuleRegistry | None = None,
    gap_rules: GapProposalRuleRegistry | None = None,
) -> dict:
    service = AnalysisService(root)
    analysis = service.create("Evidence")
    analysis = service.add_session(
        analysis,
        session=SessionConfig(season=2023, event="Bahrain Grand Prix", session="Race"),
        drivers=["VER", "PER"],
        data_cache=DataCacheConfig(
            fixture_path=Path("tests/fixtures/2023_bahrain_race_dataset.json")
        ),
    )
    session_id = analysis.sessions[0].session_id
    investigations = service.investigations()
    empty = investigations.list()
    actor = Actor(kind="human", actor_id="nelson")
    provenance = SelectionProvenance(
        origin="analyst", confirmed_by="nelson", confirmed_at=NOW
    )
    question = QuestionContent(
        question_text="Who won the Race?",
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
        intended_use="Review the recorded classification.",
    )
    created = investigations.create(
        title="Race winner",
        actor=actor,
        expected_index_revision=empty.index_revision,
        expected_index_fingerprint=empty.index_fingerprint,
        question=question,
    )
    record = investigations.inspect(created.investigation_id)
    token = _token(service, record)
    hypothesis_result = investigations.create_hypothesis(
        created.investigation_id,
        text="VER won the Race.",
        linked_question_revision_ids=(record.current_question_revision_id,),
        actor=actor,
        token=token,
        revision_reason="Initial hypothesis",
    )
    record = investigations.inspect(created.investigation_id)
    hypothesis = record.hypotheses[0]
    evidence = EvidenceService(
        root,
        relationship_rules=relationship_rules,
        gap_rules=gap_rules,
        clock=lambda: NOW,
    )
    return {
        "root": root,
        "service": service,
        "analysis": analysis,
        "evidence": evidence,
        "actor": actor,
        "investigation_id": record.investigation_id,
        "question_revision_id": record.current_question_revision_id,
        "question_fingerprint": record.question_revisions[0].question_fingerprint,
        "hypothesis_id": hypothesis.hypothesis_id,
        "hypothesis_revision_id": hypothesis.current_revision_id,
        "session_id": session_id,
        "basis": EvidenceComparisonBasis(
            session_ids=(session_id,),
            subject_ids=("VER",),
            method_basis="official classification",
        ),
    }


def _reviewed_context(root: Path, *, gap_rules: GapProposalRuleRegistry) -> dict:
    rule = RelationshipRule(
        rule_id="test.support",
        rule_version=1,
        item_kinds=("analytical_result",),
        claim_kinds=("factual",),
        role="supports",
        materiality="material",
        reason_codes=("matches",),
    )
    context = _context(
        root,
        relationship_rules=RelationshipRuleRegistry((rule,)),
        gap_rules=gap_rules,
    )
    evidence = context["evidence"]
    envelope, relative = _write_envelope(root, context["session_id"])
    evidence.normalize_result(
        context["investigation_id"],
        context["question_revision_id"],
        envelope,
        context["basis"],
        source_relative_path=relative,
    )
    target = evidence.confirm_target(
        context["investigation_id"],
        context["question_revision_id"],
        context["hypothesis_id"],
        context["hypothesis_revision_id"],
        claim_kind="factual",
        comparison_basis=context["basis"],
        actor=context["actor"],
    )
    candidate = evidence.refresh_candidates(context["investigation_id"], target.target_id)
    graph = evidence.store.load_graph(context["investigation_id"])
    relationship = evidence.review_relationship(
        context["investigation_id"],
        candidate.entries[0].relationship_revision_id,
        decision="accepted",
        reason_codes=("reviewed",),
        rationale="Reviewed.",
        actor=context["actor"],
        expected_graph_revision=graph.record_revision,
        expected_graph_fingerprint=graph.graph_fingerprint,
    )
    graph = evidence.store.load_graph(context["investigation_id"])
    evaluation = evidence.evaluate(
        context["investigation_id"],
        target.target_id,
        disposition="supported",
        reason_codes=("support",),
        rationale="Supported.",
        actor=context["actor"],
        expected_graph_revision=graph.record_revision,
        expected_graph_fingerprint=graph.graph_fingerprint,
    )
    context.update(evaluation_id=evaluation.evaluation_id, relationship=relationship)
    return context


def _write_envelope(root: Path, session_id: str) -> tuple[TaskResultEnvelope, str]:
    result = AnalyticalResultRecord(
        result_id="winner-result",
        result_type="race_classification",
        result_schema_version=1,
        target_session_id=session_id,
        result_fingerprint="2" * 64,
        analytical_status="available",
        measurement_category="measured",
        payload={"winner": "VER"},
        limitations=[],
    )
    payload = {
        "schema_version": 1,
        "execution_contract_version": 1,
        "reuse_key": "1" * 64,
        "analysis_id": "evidence",
        "task_fingerprint": "3" * 64,
        "capability_id": "race.classification",
        "capability_version": 1,
        "analysis_provider_id": "race-provider",
        "analysis_provider_version": 1,
        "method_id": "official-classification",
        "method_version": 1,
        "policy_id": "race-policy",
        "policy_version": 1,
        "result_type": "race_classification",
        "result_schema_version": 1,
        "session_id": session_id,
        "snapshot_id": "snapshot",
        "dataset_hash": "4" * 64,
        "parameters": (),
        "dependency_result_fingerprints": (),
        "result_id": result.result_id,
        "result_fingerprint": result.result_fingerprint,
        "result": result.model_dump(mode="json"),
    }
    # Analysis IDs are slugged by the workspace service.
    from f1_telemetry_charts.analysis.workspace import AnalysisService

    payload["analysis_id"] = AnalysisService(root).open().analysis_id
    payload["envelope_fingerprint"] = semantic_fingerprint(result_envelope_payload(payload))
    envelope = TaskResultEnvelope.model_validate(payload)
    relative = "investigation-results/test/result.json"
    atomic_write_json(root / relative, envelope)
    return envelope, relative


def _token(service: AnalysisService, record) -> MutationToken:
    index = service.investigations().list()
    return MutationToken(
        expected_record_revision=record.record_revision,
        expected_record_fingerprint=record.record_fingerprint,
        expected_index_revision=index.index_revision,
        expected_index_fingerprint=index.index_fingerprint,
    )


if __name__ == "__main__":
    unittest.main()
