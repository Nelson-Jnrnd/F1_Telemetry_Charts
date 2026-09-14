from __future__ import annotations

import math
import unittest
from datetime import datetime, timezone

from pydantic import ValidationError

from f1_telemetry_charts.analysis.investigations import (
    Actor,
    IntervalSelection,
    QuestionContent,
    SelectionProvenance,
    SessionSelection,
    SubjectSelection,
)
from f1_telemetry_charts.analysis.investigations.serialization import (
    canonical_json_bytes,
    opaque_id,
    question_fingerprint,
)


class InvestigationModelTests(unittest.TestCase):
    def test_question_fingerprint_is_deterministic_and_rejects_non_finite_values(self) -> None:
        content = _question()
        self.assertEqual(question_fingerprint(content), question_fingerprint(content.model_copy()))
        self.assertEqual(
            canonical_json_bytes({"b": 2, "a": 1}),
            canonical_json_bytes({"a": 1, "b": 2}),
        )
        with self.assertRaises(ValueError):
            canonical_json_bytes({"bad": math.nan})

    def test_question_fingerprint_excludes_ids_confirmation_timestamps_and_set_order(self) -> None:
        first = _question()
        raw = first.model_dump(mode="python")
        raw["intervals"][0]["interval_id"] = opaque_id("int")
        for collection in ("sessions", "focal_subjects", "comparison_subjects", "intervals"):
            for item in raw[collection]:
                item["provenance"]["confirmed_by"] = "another-human"
                item["provenance"]["confirmed_at"] = datetime(
                    2026, 9, 5, tzinfo=timezone.utc
                )
        raw["comparison_subjects"] = list(reversed(raw["comparison_subjects"]))
        second = QuestionContent.model_validate(raw)
        self.assertEqual(question_fingerprint(first), question_fingerprint(second))

    def test_selection_origins_require_their_authority_metadata(self) -> None:
        with self.assertRaises(ValidationError):
            SelectionProvenance(origin="catalogue_default")
        with self.assertRaises(ValidationError):
            SelectionProvenance(origin="deterministic_derivation", rule_id="rule")
        derived = SelectionProvenance(
            origin="deterministic_derivation",
            rule_id="clean-laps",
            rule_version="1",
            source_fingerprints=("a" * 64,),
        )
        self.assertEqual(derived.origin, "deterministic_derivation")

    def test_question_contract_forbids_outcome_fields_and_non_finite_intervals(self) -> None:
        with self.assertRaises(ValidationError):
            QuestionContent.model_validate(
                {**_question().model_dump(mode="python"), "confidence": 0.8}
            )
        with self.assertRaises(ValidationError):
            IntervalSelection(
                interval_id=opaque_id("int"),
                kind="distance_range",
                start=float("inf"),
                provenance=_provenance(),
            )


def _provenance() -> SelectionProvenance:
    return SelectionProvenance(
        origin="analyst",
        confirmed_by="nelson",
        confirmed_at=datetime(2026, 9, 4, tzinfo=timezone.utc),
    )


def _question(session_id: str = "session-1") -> QuestionContent:
    provenance = _provenance()
    return QuestionContent(
        question_text="How did HAM's direct gap to VER change over the declared interval?",
        requested_answer_mode="descriptive",
        sessions=(
            SessionSelection(
                session_id=session_id,
                event_year=2023,
                event_name="Bahrain",
                session_name="R",
                competitive_session_type="race",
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
        intervals=(
            IntervalSelection(
                interval_id=opaque_id("int"),
                kind="lap_range",
                start=10,
                end=20,
                unit="lap",
                provenance=provenance,
            ),
        ),
        intended_use="Analyst comparison",
    )


if __name__ == "__main__":
    unittest.main()
