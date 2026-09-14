from __future__ import annotations

import hashlib
import json
import unittest
from pathlib import Path

from pydantic import ValidationError

from f1_telemetry_charts.analysis.investigations import (
    CatalogueAcceptanceManifest,
    built_in_capability_registry,
    built_in_question_catalogue,
)


ROOT = Path(__file__).resolve().parents[1]
MANIFEST_DIR = ROOT / "review-packages" / "SPEC-019-acceptance"


class Spec019AcceptanceTests(unittest.TestCase):
    def test_seven_fixed_cases_are_current_and_automatically_accepted(self) -> None:
        manifests = _manifests()
        catalogue = built_in_question_catalogue()
        registry = built_in_capability_registry()

        self.assertEqual(
            {item.case_id for item in manifests},
            {
                "2023-bahrain-race",
                "2024-bahrain-qualifying",
                "2022-austria-qualifying",
                "2021-belgium-qualifying",
                "2024-bahrain-fp2",
                "2023-netherlands-fp2",
                "2022-japan-fp2",
            },
        )
        for manifest in manifests:
            self.assertEqual(manifest.automated_verdict, "passed")
            self.assertEqual(manifest.human_analytical_verdict, "accepted")
            self.assertEqual(
                manifest.catalogue_fingerprint,
                catalogue.inspect().semantic_fingerprint,
            )
            self.assertEqual(manifest.capability_registry_fingerprint, registry.fingerprint)
            for template_id, version, fingerprint in manifest.template_references:
                self.assertEqual(catalogue.get(template_id, version).semantic_fingerprint, fingerprint)
            for reference in manifest.capability_references:
                descriptor = registry.get(reference.capability_id, reference.capability_version)
                self.assertEqual(descriptor.semantic_fingerprint, reference.capability_fingerprint)

    def test_local_package_hashes_and_result_identities_are_exact(self) -> None:
        for manifest in _manifests():
            self.assertTrue(manifest.result_references)
            self.assertEqual(
                len({item.result_id for item in manifest.result_references}),
                len(manifest.result_references),
            )
            artifact = ROOT / manifest.source_artifact
            if artifact.is_file():
                self.assertEqual(_sha256(artifact), manifest.source_artifact_sha256)

    def test_approved_neutral_selections_and_adverse_states_are_preserved(self) -> None:
        manifests = {item.case_id: item for item in _manifests()}
        race = manifests["2023-bahrain-race"]
        self.assertEqual(
            {item.name: item.value for item in race.selections},
            {
                "focal_driver": "VER",
                "reference_driver": "PER",
                "lap_interval": "1-10",
                "focal_stop": "VER Stop 1 (pit-in lap 14)",
                "post_stop_window": 3,
                "driver_stints": ("VER:1", "PER:1"),
            },
        )
        status_by_case = {
            case_id: {item.analytical_status for item in manifest.result_references}
            for case_id, manifest in manifests.items()
        }
        self.assertIn("source_conflict", status_by_case["2022-austria-qualifying"])
        self.assertIn("comparable", status_by_case["2024-bahrain-fp2"])
        self.assertIn("confounded", status_by_case["2023-netherlands-fp2"])
        self.assertIn("unknown", status_by_case["2022-japan-fp2"])
        self.assertIn("confounded", status_by_case["2023-bahrain-race"])

    def test_manifest_tampering_invalidates_identity(self) -> None:
        raw = json.loads(next(MANIFEST_DIR.glob("*.json")).read_text(encoding="utf-8"))
        raw["expected_outcomes"][0] = "tampered"
        with self.assertRaises(ValidationError):
            CatalogueAcceptanceManifest.model_validate(raw)


def _manifests() -> list[CatalogueAcceptanceManifest]:
    return [
        CatalogueAcceptanceManifest.model_validate_json(path.read_text(encoding="utf-8"))
        for path in sorted(MANIFEST_DIR.glob("*.json"))
    ]


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


if __name__ == "__main__":
    unittest.main()
