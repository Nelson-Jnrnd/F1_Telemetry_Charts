from __future__ import annotations

import csv
import json
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path
from unittest.mock import patch

from f1_telemetry_charts.data.models import LapRecord, SessionDataset, WeatherSample
from f1_telemetry_charts.session_report import ReportError, list_reports, write_report
from f1_telemetry_charts.session_report.loading import load_file
from f1_telemetry_charts.session_report.metrics import (
    Pace,
    best_lap,
    clean_laps,
    compare,
    format_lap,
    fuel_seconds_per_lap,
    ideal_lap,
    lap_trace,
    slope,
    split_stints,
    traffic_laps,
)
from f1_telemetry_charts.session_report.race import RaceData
from f1_telemetry_charts.session_report.service import build_report, report_id
from tests import synthetic

FIXTURE = Path("tests/fixtures/2023_bahrain_race_dataset.json")


def lap(number: int, seconds: float | None = 90.0, **values) -> LapRecord:
    return LapRecord(
        **{
            "driver": "VER",
            "lap_number": number,
            "lap_time_seconds": seconds,
            "compound": "HARD",
            "stint": 1,
            "track_status": "1",
            "is_accurate": True,
            **values,
        }
    )


def texts(dataset: SessionDataset, **options) -> str:
    report, _ = build_report(dataset, **options)
    return "\n".join(item.text for item in report.insights)


class MetricTests(unittest.TestCase):
    def test_clean_laps_remove_everything_that_is_not_car_pace(self) -> None:
        laps = [
            lap(1),
            lap(2),
            lap(3),
            lap(4),
            lap(5, is_pit_in_lap=True),
            lap(6, is_pit_out_lap=True, stint=2),
            lap(7, stint=2, track_status="24"),
            lap(8, stint=2, track_status="6"),
            lap(9, stint=2, is_deleted=True),
            lap(10, stint=2, is_generated=True),
            lap(11, stint=2, is_accurate=False),
            lap(12, None, stint=2),
            lap(13, stint=2),
            lap(14, stint=2),
            lap(15, 99.0, stint=2),
        ]

        self.assertEqual([item.lap_number for item in clean_laps(laps)], [2, 3, 4, 13, 14])

    def test_a_yellow_flag_alone_does_not_remove_a_lap(self) -> None:
        self.assertEqual(len(clean_laps([lap(2, track_status="12"), lap(3)])), 2)

    def test_stints_split_on_compound_when_the_stint_number_is_wrong(self) -> None:
        stints = split_stints([lap(1), lap(2), lap(3, compound="SOFT")])
        self.assertEqual([len(stint) for stint in stints], [2, 1])

    def test_slope_ignores_one_bad_lap(self) -> None:
        points = [(float(age), 90 + 0.05 * age) for age in range(12)]
        points[6] = (6.0, 93.0)
        self.assertAlmostEqual(slope(points), 0.05, places=2)

    def test_comparison_names_the_reason_when_it_is_not_clear(self) -> None:
        quick = Pace("AAA", 90.0, 20, 0.2)
        self.assertEqual(compare(quick, Pace("BBB", 90.5, 20, 0.2)), "clear")
        self.assertEqual(compare(quick, Pace("BBB", 90.05, 20, 0.2)), "close")
        self.assertEqual(compare(quick, Pace("BBB", 90.5, 4, 0.2)), "few laps")

    def test_traffic_is_a_car_less_than_two_seconds_ahead(self) -> None:
        def line(driver: str, start: float) -> list[LapRecord]:
            return [
                lap(1, driver=driver, lap_start_time_seconds=0, lap_end_time_seconds=start),
                lap(2, driver=driver, lap_start_time_seconds=start, lap_end_time_seconds=start + 90),
            ]

        dataset = synthetic.race().model_copy(
            update={"laps": line("AAA", 100) + line("BBB", 101.5) + line("CCC", 104)}
        )
        self.assertEqual(traffic_laps(dataset), {("BBB", 2)})

    def test_best_and_ideal_laps_skip_deleted_laps(self) -> None:
        def timed(number: int, parts: tuple[float, float, float], **values) -> LapRecord:
            return lap(
                number,
                sum(parts),
                sector_1_time_seconds=parts[0],
                sector_2_time_seconds=parts[1],
                sector_3_time_seconds=parts[2],
                **values,
            )

        laps = [
            timed(2, (30.0, 31.0, 30.0)),
            timed(3, (31.0, 29.0, 30.5)),
            timed(4, (20.0, 20.0, 20.0), is_deleted=True),
        ]
        self.assertEqual(best_lap(laps).lap_number, 3)
        self.assertAlmostEqual(ideal_lap(laps), 89.0)

    def test_lap_times_round_across_the_minute(self) -> None:
        self.assertEqual(format_lap(59.9999), "1:00.000")
        self.assertEqual(format_lap(83.4), "1:23.400")

    def test_fuel_effect_does_not_treat_a_sprint_as_a_full_race(self) -> None:
        race = fuel_seconds_per_lap(synthetic.race(), 57)
        sprint = fuel_seconds_per_lap(synthetic.race("Sprint", total=19), 19)
        self.assertAlmostEqual(race, 0.053, places=3)
        self.assertAlmostEqual(sprint, race, delta=0.003)

    def test_a_trace_ends_on_the_official_lap_time(self) -> None:
        dataset = synthetic.qualifying()
        pole = min(
            (item for item in dataset.laps if item.driver == "NOR"),
            key=lambda item: item.lap_time_seconds,
        )
        trace = lap_trace(dataset, pole)
        self.assertEqual(trace.elapsed[0], 0.0)
        self.assertAlmostEqual(trace.elapsed[-1], pole.lap_time_seconds, places=6)

    def test_a_lap_whose_samples_start_late_still_lines_up(self) -> None:
        dataset = synthetic.qualifying()
        pole = min(
            (item for item in dataset.laps if item.driver == "NOR"),
            key=lambda item: item.lap_time_seconds,
        )
        late = pole.lap_start_time_seconds + 0.3
        cut = dataset.model_copy(
            update={
                "telemetry": [
                    sample
                    for sample in dataset.telemetry
                    if sample.driver != "NOR" or sample.session_time_seconds >= late
                ]
            }
        )
        self.assertLess(len(cut.telemetry), len(dataset.telemetry))
        full = lap_trace(dataset, pole)
        trace = lap_trace(cut, pole, full)
        self.assertEqual(trace.distance, full.distance)
        self.assertEqual(trace.sector_lines, full.sector_lines)
        worst = max(abs(a - b) for a, b in zip(trace.elapsed, full.elapsed, strict=True))
        self.assertLess(worst, 0.03)


class RaceReportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.dataset = synthetic.race()
        cls.race = RaceData(cls.dataset)

    def test_known_tyre_wear_is_recovered(self) -> None:
        for compound in ("MEDIUM", "HARD"):
            slopes = sorted(item.slope for item in self.race.wear if item.compound == compound)
            middle = slopes[len(slopes) // 2]
            self.assertAlmostEqual(middle, synthetic.WEAR[compound], delta=0.015)

    def test_result_movers_and_neutralisation_are_reported(self) -> None:
        found = texts(self.dataset)
        self.assertIn("Driver NOR won from P10", found)
        self.assertIn("NOR gained the most places: P10 to P1 (+9)", found)
        self.assertIn("SC on laps 30–33", found)

    def test_pit_stops_have_lane_time_and_tyres(self) -> None:
        stop = next(item for item in self.race.stops if item.driver == "VER")
        self.assertAlmostEqual(stop.lane_seconds, 22.5, places=3)
        self.assertEqual((stop.before, stop.after), ("SOFT", "HARD"))

    def test_a_small_pace_gap_is_not_presented_as_clear(self) -> None:
        report, _ = build_report(self.dataset)
        pace = next(item for item in report.insights if "race pace" in item.text)
        self.assertEqual(pace.strength, "close")
        self.assertIn("clean laps", pace.basis)

    def test_undercut_is_found_between_direct_rivals(self) -> None:
        def run(driver: str, stop: int, before: int, after: int, offset: float) -> list[LapRecord]:
            return [
                lap(
                    number,
                    driver=driver,
                    position=before if number <= 11 else after,
                    lap_end_time_seconds=number * 90 + offset,
                    is_pit_in_lap=number == stop,
                    is_pit_out_lap=number == stop + 1,
                    stint=1 if number <= stop else 2,
                )
                for number in range(1, 21)
            ]

        dataset = SessionDataset(
            metadata=self.dataset.metadata,
            drivers=[],
            laps=run("AAA", 12, 1, 2, 0.0) + run("BBB", 10, 2, 1, 1.5),
            provenance=self.dataset.provenance,
        )
        self.assertEqual(RaceData(dataset).undercuts(), [("BBB", "AAA", 10, 12)])
        self.assertIn("BBB passed AAA (undercut, laps 10 and 12)", texts(dataset))

    def test_wet_race_does_not_report_tyre_wear(self) -> None:
        wet = self.dataset.model_copy(
            update={"weather": [WeatherSample(time_seconds=0, rainfall=True)]}
        )
        self.assertNotIn("Tyre wear", texts(wet))

    def test_sprint_uses_the_race_report(self) -> None:
        report, _ = build_report(synthetic.race("Sprint", total=19))
        self.assertEqual((report.kind, report.subtitle), ("race", "Sprint"))

    def test_two_lap_session_without_results_still_gives_a_report(self) -> None:
        report, _ = build_report(load_file(FIXTURE))
        self.assertIn("official result not available", report.insights[0].basis)
        self.assertFalse(any("race pace" in item.text for item in report.insights))


class QualifyingReportTests(unittest.TestCase):
    def test_pole_sector_and_cut_offs_are_reported(self) -> None:
        dataset = synthetic.qualifying()
        found = texts(dataset)
        self.assertIn("Driver NOR took pole", found)
        self.assertIn("NOR gained the most in sector 2", found)
        self.assertIn("missed Q2 by", found)
        self.assertIn("missed Q3 by", found)

    def test_report_works_without_telemetry_or_segments(self) -> None:
        dataset = synthetic.qualifying("Sprint Qualifying").model_copy(
            update={"telemetry": [], "qualifying_segments": []}
        )
        report, _ = build_report(dataset)
        charts = [chart.chart_id for section in report.sections for chart in section.charts]
        self.assertEqual(report.kind, "qualifying")
        self.assertNotIn("speed-trace", charts)
        self.assertTrue(report.insights)


class PracticeReportTests(unittest.TestCase):
    def test_long_runs_are_ranked_without_overclaiming(self) -> None:
        report, _ = build_report(synthetic.practice())
        run = next(item for item in report.insights if "long run" in item.text)
        self.assertIn("NOR", run.text)
        self.assertEqual(run.strength, "close")
        self.assertIn("fuel loads are unknown", run.basis)


class LeadTests(unittest.TestCase):
    def test_every_lead_has_a_basis(self) -> None:
        for dataset in (synthetic.race(), synthetic.qualifying(), synthetic.practice()):
            report, _ = build_report(dataset)
            self.assertTrue(report.insights)
            for insight in report.insights:
                self.assertTrue(insight.basis.strip(), insight.text)


class WrittenReportTests(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def test_every_session_type_writes_a_self_contained_report(self) -> None:
        for dataset in (synthetic.race(), synthetic.qualifying(), synthetic.practice()):
            with self.subTest(session=dataset.metadata.session):
                written = write_report(dataset, self.root)
                html = written.html.read_text(encoding="utf-8")
                links = _Links()
                links.feed(html)
                self.assertTrue(links.images)
                self.assertTrue(all(src.startswith("data:image/png") for src in links.images))
                self.assertFalse([url for url in links.other if url.startswith("http")])
                self.assertTrue(all(links.alternatives))
                self.assertEqual(
                    len(list((written.path / "charts").glob("*.png"))),
                    len(written.summary["charts"]),
                )
                for path in (written.path / "data").glob("*.csv"):
                    rows = list(csv.reader(path.read_text(encoding="utf-8-sig").splitlines()))
                    self.assertEqual({len(row) for row in rows}, {len(rows[0])}, path.name)
                markdown = (written.path / "report.md").read_text(encoding="utf-8")
                for chart in written.summary["charts"]:
                    self.assertIn(chart["path"], markdown)
        self.assertEqual(len(list_reports(self.root)), 3)

    def test_phones_get_narrow_charts_and_folded_long_tables(self) -> None:
        written = write_report(synthetic.race(), self.root)
        wide = list((written.path / "charts").glob("*.png"))
        narrow = {path.name for path in (written.path / "charts" / "phone").glob("*.png")}
        self.assertEqual({path.name for path in wide}, narrow)
        content = written.html.read_text(encoding="utf-8")
        self.assertEqual(content.count('<source media="(max-width: 640px)"'), len(wide))
        rows = [
            len(table.rows)
            for section in build_report(synthetic.race())[0].sections
            for table in section.tables
        ]
        self.assertEqual(content.count("<details"), sum(count > 24 for count in rows))

    def test_accents_stay_readable_in_the_folder_name(self) -> None:
        dataset = synthetic.race()
        dataset.metadata.event = "São Paulo Grand Prix"
        self.assertIn("-sao-paulo-grand-prix-", report_id(dataset))

    def test_source_text_is_escaped(self) -> None:
        dataset = synthetic.practice()
        dataset.drivers[0].full_name = "<script>alert(1)</script>"
        dataset.drivers[0].team_name = "<b>Team</b>"
        html = write_report(dataset, self.root).html.read_text(encoding="utf-8")
        self.assertNotIn("<script>alert(1)", html)
        self.assertNotIn("<b>Team</b>", html)

    def test_a_race_without_tyre_data_leaves_the_strategy_out(self) -> None:
        dataset = synthetic.race()
        bare = dataset.model_copy(
            update={
                "laps": [
                    lap.model_copy(update={"compound": None})
                    for lap in dataset.laps
                    if lap.lap_number <= 3
                ],
                "telemetry": [],
            }
        )
        report, _ = build_report(bare)
        self.assertFalse(any("?" in item.text for item in report.insights))
        charts = [chart.chart_id for section in report.sections for chart in section.charts]
        self.assertNotIn("strategy", charts)
        self.assertIn("positions", charts)

    def test_unknown_driver_or_theme_is_refused(self) -> None:
        with self.assertRaisesRegex(ReportError, "Not in this session: XXX"):
            write_report(synthetic.practice(), self.root, focus=["VER", "XXX"])
        with self.assertRaisesRegex(ReportError, "Unknown theme"):
            write_report(synthetic.practice(), self.root, theme="pink")
        self.assertEqual(list(self.root.iterdir()), [])

    def test_a_failure_keeps_the_previous_report(self) -> None:
        dataset = load_file(FIXTURE)
        before = write_report(dataset, self.root)
        content = json.loads((before.path / "report.json").read_text(encoding="utf-8"))
        with (
            patch(
                "f1_telemetry_charts.session_report.service.page.render_html",
                side_effect=OSError("disk full"),
            ),
            self.assertRaises(OSError),
        ):
            write_report(dataset, self.root)

        after = json.loads((before.path / "report.json").read_text(encoding="utf-8"))
        self.assertEqual(content, after)
        self.assertEqual([path.name for path in self.root.iterdir()], [before.path.name])

    def test_an_unrelated_folder_is_never_overwritten(self) -> None:
        folder = self.root / "2023-bahrain-grand-prix-race"
        folder.mkdir()
        (folder / "mine.txt").write_text("keep", encoding="utf-8")
        with self.assertRaisesRegex(ReportError, "is not a report"):
            write_report(load_file(FIXTURE), self.root)
        self.assertEqual((folder / "mine.txt").read_text(encoding="utf-8"), "keep")


class _Links(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.images: list[str] = []
        self.alternatives: list[str | None] = []
        self.other: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = dict(attrs)
        if tag == "img" and values.get("src"):
            self.images.append(values["src"])
            self.alternatives.append(values.get("alt"))
        elif tag in {"link", "script", "a"}:
            self.other.append(values.get("href") or values.get("src") or "")


if __name__ == "__main__":
    unittest.main()
