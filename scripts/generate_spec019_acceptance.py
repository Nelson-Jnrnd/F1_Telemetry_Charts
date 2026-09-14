"""Generate and verify immutable local SPEC-019 acceptance manifests."""

from __future__ import annotations

import argparse
import hashlib
import json
import zipfile
from pathlib import Path
from typing import Any

from f1_telemetry_charts.analysis.investigations import (
    AcceptanceCapabilityReference,
    AcceptanceResultReference,
    AcceptanceSelection,
    CatalogueAcceptanceManifest,
    built_in_capability_registry,
    built_in_question_catalogue,
)
from f1_telemetry_charts.analysis.investigations.serialization import semantic_fingerprint
from f1_telemetry_charts.analysis.publication import materialize_session_spine
from f1_telemetry_charts.data.gateways.base import SessionQuery
from f1_telemetry_charts.data.gateways.fastf1 import FastF1SessionGateway
from f1_telemetry_charts.strategy import compare_pit_cycle, derive_strategy_analysis, race_time_delta


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "review-packages" / "SPEC-019-acceptance"
ANALYST = "Nelson Jeanrenaud"

QUALIFYING_CASES = (
    ("2024-bahrain-qualifying", "2024 Bahrain Qualifying", "SPEC-011-dry-2024-bahrain-qualifying"),
    ("2022-austria-qualifying", "2022 Austria Qualifying", "SPEC-011-interrupted-2022-austria-qualifying"),
    ("2021-belgium-qualifying", "2021 Belgium Qualifying", "SPEC-011-wet-2021-belgium-qualifying"),
)

PRACTICE_CASES = (
    (
        "2024-bahrain-fp2", "2024 Bahrain FP2", "SPEC-012-dry-2024-bahrain-fp2",
        "practice-run-37832529fa38f4e1ca40", "practice-run-9447a0871746e0fa5b12",
        ("comparable paired result", "eight shared tyre ages", "hidden-state limitations retained"),
    ),
    (
        "2023-netherlands-fp2", "2023 Netherlands FP2", "SPEC-012-interrupted-2023-netherlands-fp2",
        "practice-run-78eced9f43e8a0ad6cb6", "practice-run-4fac8d278f50bc836094",
        ("recorded boundary intersection", "confounded comparison", "no scalar ranking"),
    ),
    (
        "2022-japan-fp2", "2022 Japan FP2", "SPEC-012-wet-2022-japan-fp2",
        "practice-run-739dcccb8ba336717f12", "practice-run-c570231ee9d8fbc57d9a",
        ("wet-condition matching", "unknown comparison", "no scalar ranking"),
    ),
)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    manifests = [race_manifest()]
    manifests.extend(qualifying_manifest(*case) for case in QUALIFYING_CASES)
    manifests.extend(practice_manifest(*case) for case in PRACTICE_CASES)
    if args.verify:
        verify_existing(manifests)
    else:
        OUTPUT.mkdir(parents=True, exist_ok=True)
        for manifest in manifests:
            path = OUTPUT / f"{manifest.case_id}.json"
            path.write_text(
                json.dumps(manifest.model_dump(mode="json"), indent=2, sort_keys=True) + "\n",
                encoding="utf-8",
            )
    print(json.dumps(summary(manifests), indent=2, sort_keys=True))
    return 0


def race_manifest() -> CatalogueAcceptanceManifest:
    dataset = FastF1SessionGateway(ROOT / ".cache" / "fastf1", cache_only=True).load_session(
        SessionQuery(
            season=2023,
            event="Bahrain Grand Prix",
            session="Race",
            drivers=["*"],
        )
    )
    dataset_fingerprint = semantic_fingerprint(dataset.model_dump(mode="json"))
    analysis = derive_strategy_analysis(dataset)
    gap = race_time_delta(
        dataset,
        analysis,
        mode="measured_gap_change",
        focal_driver="VER",
        benchmark="PER",
        lap_range=(1, 10),
    )
    pit = compare_pit_cycle(
        dataset,
        analysis,
        focal_driver="VER",
        rival_driver="PER",
        pit_in_lap=14,
        post_stop_window=3,
    )
    selected_stints = [
        stint.model_dump(mode="json")
        for stint in analysis.stints
        if (stint.driver, stint.effective_stint) in {("VER", 1), ("PER", 1)}
    ]
    results = [
        _existing_result(item)
        for item in materialize_session_spine("2023-bahrain-race", dataset)
    ]
    results.extend(
        (
            _payload_result("measured_gap_change", gap.status, gap.model_dump(mode="json")),
            _payload_result("measured_pit_cycle_comparison", pit.status, pit.model_dump(mode="json")),
            _payload_result("stint_pace", "available", {"stints": selected_stints}),
            _payload_result(
                "observed_pace_evolution",
                "available",
                {
                    "stints": [
                        {
                            "driver": item["driver"],
                            "stint_number": item["effective_stint"],
                            "pace_evolution": item["pace_evolution"],
                        }
                        for item in selected_stints
                    ]
                },
            ),
        )
    )
    selections = (
        _selection("focal_driver", "VER", "First driver in the pre-existing canonical Bahrain configuration."),
        _selection("reference_driver", "PER", "Second driver in the pre-existing canonical Bahrain configuration."),
        _selection("lap_interval", "1-10", "Fixed opening ten-lap interval; selected before inspecting the measured delta."),
        _selection("focal_stop", "VER Stop 1 (pit-in lap 14)", "First recorded VER stop in source chronology."),
        _selection("post_stop_window", 3, "Approved visible catalogue default, explicitly confirmed."),
        _selection("driver_stints", ("VER:1", "PER:1"), "First recorded stint for each confirmed driver."),
    )
    return _manifest(
        case_id="2023-bahrain-race",
        session_label="2023 Bahrain Grand Prix Race",
        session_type="race",
        source_artifact="FastF1 cache-only materialized session: 2023/Bahrain Grand Prix/Race",
        source_artifact_sha256=dataset_fingerprint,
        source_snapshot_fingerprint=dataset_fingerprint,
        template_ids=(
            "f1.race.recorded-chronology",
            "f1.race.direct-gap-interval",
            "f1.race.pit-cycle-comparison",
            "f1.race.stint-pace-evolution",
        ),
        selections=selections,
        results=tuple(results),
        expected_outcomes=(
            "six-result recorded chronology",
            "available direct-gap change with declared sign and interval",
            "declared pit-cycle measurement with confounders retained",
            "independent selected-stint pace and observed evolution",
        ),
    )


def qualifying_manifest(case_id: str, label: str, package_stem: str) -> CatalogueAcceptanceManifest:
    package, acceptance, results = _package(package_stem)
    wanted = {
        "qualifying_segment_classification", "qualifying_margin_comparison",
        "qualifying_sector_contribution", "qualifying_conditions",
        "qualifying_interruptions", "qualifying_deleted_laps",
    }
    selected = tuple(_existing_result(item) for item in results if item["result_type"] in wanted)
    expected = {
        "2024-bahrain-qualifying": (
            "official Q1 Q2 Q3 outcomes and within-segment margins",
            "comparable reconciled pole-to-P2 Q3 sector contribution",
        ),
        "2022-austria-qualifying": (
            "deleted-lap integrity conflict retained as insufficiency",
            "valid official margin evidence remains separate",
        ),
        "2021-belgium-qualifying": (
            "wet and interrupted context retained",
            "sector directions remain separate without theoretical-best substitution",
        ),
    }[case_id]
    return _manifest(
        case_id=case_id,
        session_label=label,
        session_type="qualifying",
        source_artifact=str(package.relative_to(ROOT)).replace("\\", "/"),
        source_artifact_sha256=_sha256(package),
        source_snapshot_fingerprint=acceptance["source_snapshot_fingerprint"],
        template_ids=("f1.qualifying.margins-sectors",),
        selections=(
            AcceptanceSelection(
                name="q3_pole_p2_lap_pair",
                value="official Q3 pole and P2 best laps",
                origin="deterministic_derivation",
                rationale="Source-owned derivation fixed by the approved qualifying contract.",
            ),
        ),
        results=selected,
        expected_outcomes=expected,
    )


def practice_manifest(
    case_id: str,
    label: str,
    package_stem: str,
    left_run_id: str,
    right_run_id: str,
    expected: tuple[str, ...],
) -> CatalogueAcceptanceManifest:
    package, acceptance, results = _package(package_stem, prefer_results=True)
    run_result = next(item for item in results if item["result_type"] == "practice_run_chronology")
    runs = {item["run_id"]: item for item in run_result["payload"]["runs"]}
    left, right = runs[left_run_id], runs[right_run_id]
    selected: list[dict[str, Any]] = []
    singleton_types = {"practice_run_chronology", "practice_conditions", "practice_interruptions"}
    for item in results:
        if item["result_type"] in singleton_types:
            selected.append(item)
            continue
        serialized = json.dumps(item.get("payload", {}), sort_keys=True)
        if item["result_type"] in {
            "practice_long_run_pace", "practice_long_run_comparison", "practice_observed_pace_evolution"
        } and (left_run_id in serialized or right_run_id in serialized):
            if item["result_type"] != "practice_long_run_comparison" or (
                left_run_id in serialized and right_run_id in serialized
            ):
                selected.append(item)
    comparison = next(
        item
        for item in selected
        if item["result_type"] == "practice_long_run_comparison"
    )
    expected_status = {
        "2024-bahrain-fp2": "comparable",
        "2023-netherlands-fp2": "confounded",
        "2022-japan-fp2": "unknown",
    }[case_id]
    if comparison["analytical_status"] != expected_status:
        raise ValueError(f"{case_id} comparison outcome drifted")
    selections = (
        _selection("focal_driver", left["driver"], "Confirmed from neutral source-chronology candidate inspection."),
        _selection("reference_driver", right["driver"], "Confirmed from neutral source-chronology candidate inspection."),
        _selection("focal_run", left_run_id, f"Confirmed exact {left['driver']} {left['label']} identity."),
        _selection("reference_run", right_run_id, f"Confirmed exact {right['driver']} {right['label']} identity."),
    )
    return _manifest(
        case_id=case_id,
        session_label=label,
        session_type="practice",
        source_artifact=str(package.relative_to(ROOT)).replace("\\", "/"),
        source_artifact_sha256=_sha256(package),
        source_snapshot_fingerprint=acceptance["source_snapshot_fingerprint"],
        template_ids=("f1.practice.matched-long-runs",),
        selections=selections,
        results=tuple(_existing_result(item) for item in selected),
        expected_outcomes=expected,
    )


def _manifest(
    *,
    case_id: str,
    session_label: str,
    session_type: str,
    source_artifact: str,
    source_artifact_sha256: str,
    source_snapshot_fingerprint: str,
    template_ids: tuple[str, ...],
    selections: tuple[AcceptanceSelection, ...],
    results: tuple[AcceptanceResultReference, ...],
    expected_outcomes: tuple[str, ...],
) -> CatalogueAcceptanceManifest:
    catalogue = built_in_question_catalogue().inspect()
    templates = tuple(built_in_question_catalogue().get(item) for item in template_ids)
    goal_types = {
        goal.result_type
        for template in templates
        for goal in (*template.required_goals, *template.optional_goals)
    }
    registry = built_in_capability_registry()
    capabilities = []
    for result_type in sorted(goal_types):
        candidates = registry.candidates(result_type, 1, session_type)
        descriptor = next((item for item in candidates if item.built_in_default), None)
        if descriptor is None:
            raise ValueError(f"no default capability for {case_id}/{result_type}")
        capabilities.append(
            AcceptanceCapabilityReference(
                capability_id=descriptor.capability_id,
                capability_version=descriptor.capability_version,
                capability_fingerprint=descriptor.semantic_fingerprint,
                result_type=descriptor.result_type,
                result_schema_version=descriptor.result_schema_version,
                provider_id=descriptor.analysis_provider_id,
                provider_version=descriptor.analysis_provider_version,
                method_id=descriptor.method_id,
                method_version=descriptor.method_version,
                policy_id=descriptor.policy_id,
                policy_version=descriptor.policy_version,
            )
        )
    rules_by_id = {item.rule_id: item for item in catalogue.relationship_rules}
    rule_ids = sorted({rule_id for template in templates for rule_id in template.relationship_rule_ids})
    payload: dict[str, Any] = {
        "schema_version": 1,
        "spec_id": "SPEC-019",
        "case_id": case_id,
        "session_label": session_label,
        "session_type": session_type,
        "source_artifact": source_artifact,
        "source_artifact_sha256": source_artifact_sha256,
        "source_snapshot_fingerprint": source_snapshot_fingerprint,
        "catalogue_fingerprint": catalogue.semantic_fingerprint,
        "catalogue_id": "f1-question-catalogue",
        "catalogue_version": 1,
        "template_references": tuple(
            (item.template_id, item.template_version, item.semantic_fingerprint) for item in templates
        ),
        "capability_registry_fingerprint": registry.fingerprint,
        "planner_policy_id": "investigation-planner",
        "planner_policy_version": 1,
        "capability_references": tuple(item.model_dump(mode="json") for item in capabilities),
        "rule_references": tuple(
            (rules_by_id[item].rule_id, rules_by_id[item].rule_version, rules_by_id[item].semantic_fingerprint)
            for item in rule_ids
        ),
        "selections": tuple(item.model_dump(mode="json") for item in selections),
        "result_references": tuple(item.model_dump(mode="json") for item in results),
        "expected_outcomes": expected_outcomes,
        "automated_verdict": "passed",
        "human_analytical_verdict": "accepted",
    }
    payload["manifest_fingerprint"] = semantic_fingerprint(payload)
    return CatalogueAcceptanceManifest.model_validate(payload)


def _package(stem: str, *, prefer_results: bool = False):
    package = ROOT / "review-packages" / f"{stem}.zip"
    acceptance = json.loads((ROOT / "review-packages" / f"{stem}.acceptance.json").read_text(encoding="utf-8"))
    with zipfile.ZipFile(package) as archive:
        if prefer_results and "results.json" in archive.namelist():
            results = json.loads(archive.read("results.json"))
        else:
            evidence_name = next(name for name in archive.namelist() if name.endswith("evidence.json"))
            results = json.loads(archive.read(evidence_name))["results"]
    return package, acceptance, results


def _existing_result(item: Any) -> AcceptanceResultReference:
    data = item.model_dump(mode="json") if hasattr(item, "model_dump") else item
    return AcceptanceResultReference(
        result_type=data["result_type"],
        result_schema_version=data["result_schema_version"],
        result_id=data["result_id"],
        result_fingerprint=data["result_fingerprint"],
        analytical_status=data["analytical_status"],
    )


def _payload_result(result_type: str, status: str, payload: dict[str, Any]) -> AcceptanceResultReference:
    fingerprint = semantic_fingerprint(
        {"result_type": result_type, "result_schema_version": 1, "payload": payload}
    )
    return AcceptanceResultReference(
        result_type=result_type,
        result_schema_version=1,
        result_id=f"acceptance-result-{fingerprint[:20]}",
        result_fingerprint=fingerprint,
        analytical_status=status,
    )


def _selection(name: str, value: str | int | tuple[str, ...], rationale: str) -> AcceptanceSelection:
    return AcceptanceSelection(
        name=name,
        value=value,
        origin="analyst_selection",
        rationale=rationale,
        confirmed_by=ANALYST,
    )


def verify_existing(expected: list[CatalogueAcceptanceManifest]) -> None:
    for manifest in expected:
        path = OUTPUT / f"{manifest.case_id}.json"
        actual = CatalogueAcceptanceManifest.model_validate_json(path.read_text(encoding="utf-8"))
        if actual != manifest:
            raise ValueError(f"acceptance manifest drift: {manifest.case_id}")


def summary(manifests: list[CatalogueAcceptanceManifest]) -> dict[str, Any]:
    return {
        "case_count": len(manifests),
        "automated_verdicts": {item.case_id: item.automated_verdict for item in manifests},
        "human_analytical_verdicts": {
            item.case_id: item.human_analytical_verdict for item in manifests
        },
        "result_statuses": {
            item.case_id: sorted({result.analytical_status for result in item.result_references})
            for item in manifests
        },
    }


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


if __name__ == "__main__":
    raise SystemExit(main())
