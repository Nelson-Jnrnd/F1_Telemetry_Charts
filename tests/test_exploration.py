from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from f1_telemetry_charts.session_report import (
    Explorer,
    ReportError,
    TakeawayDraft,
    View,
    build_report,
    save_takeaways,
    write_report,
)
from f1_telemetry_charts.session_report.metrics import Pace, compare
from tests import synthetic


def explorer(dataset) -> Explorer:
    return Explorer(dataset, build_report(dataset)[0])


class RaceExplorationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.explorer = explorer(synthetic.race())

    def ask(self, **view):
        return self.explorer.answer(View(**view))

    def test_the_range_decides_which_laps_are_measured(self) -> None:
        driver = self.explorer.order[0]
        whole = self.ask(kind="pace", drivers=[driver])
        part = self.ask(kind="pace", drivers=[driver], start=5, end=12)
        self.assertEqual((part.view.start, part.view.end), (5, 12))
        self.assertEqual(part.rows[0][-1], "8")
        self.assertGreater(int(whole.rows[0][-1]), 8)
        self.assertIn("on laps 5–12", part.text)
        # The line stays complete, so the range can be moved.
        self.assertEqual(part.panels[0].series, whole.panels[0].series)

    def test_tyre_wear_is_not_measured_across_a_tyre_change(self) -> None:
        driver = self.explorer.order[0]
        stint = self.ask(kind="pace", drivers=[driver]).ranges[0]
        self.assertNotEqual(self.ask(kind="pace", drivers=[driver], start=stint[1], end=stint[2]).rows[0][3], "–")
        self.assertEqual(self.ask(kind="pace", drivers=[driver]).rows[0][3], "–")

    def test_the_gap_matches_the_crossing_times_and_names_the_stops(self) -> None:
        first, second = self.explorer.order[:2]
        stop = next(item for item in self.explorer.race.stops if item.driver == first)
        answer = self.ask(kind="gap", drivers=[first, second], start=stop.lap - 2, end=stop.lap + 2)
        ends = {
            driver: next(
                lap.lap_end_time_seconds
                for lap in self.explorer.laps[driver]
                if lap.lap_number == stop.lap + 2
            )
            for driver in (first, second)
        }
        self.assertAlmostEqual(
            dict(answer.panels[0].series[0].points)[stop.lap + 2], ends[second] - ends[first], places=6
        )
        self.assertIn(f"{first} stopped on lap {stop.lap}", answer.cautions)

    def test_ranges_outside_the_session_are_brought_back(self) -> None:
        for kind in ("pace", "gap"):
            answer = self.ask(kind=kind, start=900, end=-5)
            self.assertEqual((answer.view.start, answer.view.end), answer.x_range)
            answer = self.ask(kind="gap", start=900, end=901)
            self.assertLess(answer.view.start, answer.view.end)

    def test_questions_without_data_get_a_plain_message(self) -> None:
        for view in (
            View(kind="pace", drivers=["XXX"]),
            View(kind="runs"),
            View(kind="chart", chart="missing"),
            View(kind="pace", drivers=self.explorer.order[:5]),
        ):
            with self.assertRaises(ReportError):
                self.explorer.answer(view)

    def test_shared_laps_cancel_what_slows_both_drivers(self) -> None:
        # Both lose two seconds over the run, and one is always 0.3 s slower.
        first = [90 + 0.2 * lap for lap in range(10)]
        paces = [Pace("AAA", 90.9, 10, 0.6), Pace("BBB", 91.2, 10, 0.6)]
        steady = [0.3 + 0.02 * (-1) ** lap for lap in range(len(first))]
        self.assertEqual(compare(*paces), "close")
        self.assertEqual(compare(*paces, paired=steady), "clear")
        self.assertEqual(compare(*paces, paired=steady[:3]), "close")


class LapExplorationTests(unittest.TestCase):
    def test_sector_gains_add_up_to_the_lap_time_gap(self) -> None:
        found = explorer(synthetic.qualifying())
        whole = found.answer(View(kind="lap"))
        delta = whole.panels[1].series[0].points
        self.assertEqual(whole.basis, "Official lap times")
        gains = []
        for _, start, end in whole.ranges[:3]:
            part = found.answer(View(kind="lap", drivers=whole.view.drivers, start=start, end=end))
            times = [float(row[1].split()[0]) for row in part.rows]
            gains.append(times[1] - times[0])
        self.assertAlmostEqual(sum(gains), delta[-1][1], delta=0.03)

    def test_every_session_has_views_and_leads_that_open(self) -> None:
        for dataset in (synthetic.race(), synthetic.qualifying(), synthetic.practice()):
            with self.subTest(session=dataset.metadata.session):
                found = explorer(dataset)
                options = found.options()
                self.assertGreaterEqual(len(options["views"]), 2)
                self.assertTrue(options["leads"])
                for item in options["views"]:
                    answer = found.answer(View(kind=item["kind"]))
                    self.assertTrue(answer.basis)
                    self.assertTrue(set(answer.view.drivers) <= set(options["drivers"]))
                json.dumps(options)

    def test_views_without_telemetry_are_not_offered(self) -> None:
        dataset = synthetic.qualifying().model_copy(update={"telemetry": []})
        self.assertEqual(
            [item["kind"] for item in explorer(dataset).options()["views"]], ["chart"]
        )


class TakeawayTests(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.dataset = synthetic.race()
        self.explorer = explorer(self.dataset)
        self.written = write_report(self.dataset, self.root)

    def save(self, *items: TakeawayDraft) -> dict:
        return save_takeaways(self.explorer, self.written.path, list(items))

    def page(self) -> str:
        return self.written.html.read_text(encoding="utf-8")

    def test_the_report_holds_only_the_words_of_the_analyst(self) -> None:
        self.assertNotIn("Takeaways", self.page())
        self.assertNotIn(self.written.summary["leads"][0]["text"], self.page())
        view = View(kind="pace", start=5, end=12)
        self.save(
            TakeawayDraft(text="My <b>own</b> words", view=view),
            TakeawayDraft(text="About the stops", view=View(kind="chart", chart="strategy")),
        )
        page = self.page()
        self.assertIn("My &lt;b&gt;own&lt;/b&gt; words", page)
        self.assertLess(page.index("own"), page.index("About the stops"))
        self.assertLess(page.index("About the stops"), page.index('id="result"'))
        self.assertIn("My <b>own</b> words", (self.written.path / "report.md").read_text("utf-8"))
        self.assertEqual(len(list((self.written.path / "charts").glob("takeaway-*.png"))), 1)
        self.assertEqual([item.name for item in self.root.iterdir()], [self.written.path.name])

    def test_a_chosen_part_is_drawn_large(self) -> None:
        from f1_telemetry_charts.session_report import draw
        from f1_telemetry_charts.session_report.style import THEMES, build_style

        style = build_style(self.dataset, THEMES["dark"])
        answer = self.explorer.answer(View(kind="gap", start=5, end=12))
        figure = draw.new_figure((11, 5), style)
        self.explorer.chart_for(answer).draw(figure, style)
        low, high = figure.axes[0].get_xlim()
        self.assertTrue(answer.x_range[0] <= low <= 5 and 12 <= high < answer.x_range[1])

    def test_removing_a_takeaway_removes_its_chart(self) -> None:
        self.save(TakeawayDraft(text="One", view=View(kind="gap")))
        summary = self.save()
        self.assertEqual(summary["takeaways"], [])
        self.assertFalse(list((self.written.path / "charts").rglob("takeaway-*.png")))
        self.assertNotIn("Takeaways", self.page())

    def test_building_the_report_again_keeps_the_takeaways(self) -> None:
        dataset = synthetic.qualifying()
        written = write_report(dataset, self.root)
        save_takeaways(
            explorer(dataset),
            written.path,
            [
                TakeawayDraft(text="Kept with its chart", view=View(kind="chart")),
                TakeawayDraft(text="Kept without data", view=View(kind="lap")),
            ],
        )
        summary = write_report(
            dataset.model_copy(update={"telemetry": []}), self.root, theme="light"
        ).summary
        self.assertEqual(
            [item["text"] for item in summary["takeaways"]],
            ["Kept with its chart", "Kept without data"],
        )
        self.assertIn("No chart", summary["takeaways"][1]["basis"])
        self.assertIn("Kept without data", written.html.read_text(encoding="utf-8"))

    def test_a_damaged_report_file_is_not_overwritten(self) -> None:
        (self.written.path / "report.json").write_text("{", encoding="utf-8")
        with self.assertRaises(ReportError):
            write_report(self.dataset, self.root)
        self.assertTrue(self.written.html.is_file())

    def test_a_takeaway_needs_words_and_data(self) -> None:
        before = self.page()
        for item in (
            TakeawayDraft(text="   ", view=View(kind="gap")),
            TakeawayDraft(text="Words", view=View(kind="gap", drivers=["XXX", "NOR"])),
        ):
            with self.assertRaises(ReportError):
                self.save(item)
        self.assertEqual(self.page(), before)


if __name__ == "__main__":
    unittest.main()
