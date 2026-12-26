from __future__ import annotations

import unittest

from f1_telemetry_charts.session_report import build_report, draw
from f1_telemetry_charts.session_report.explore import Explorer
from f1_telemetry_charts.session_report.field_charts import car_speeds
from f1_telemetry_charts.session_report.metrics import best_lap, lap_trace, laps_by_driver
from f1_telemetry_charts.session_report.models import View
from tests import synthetic


def charts(dataset) -> dict:
    report, style = build_report(dataset)
    return {
        chart.chart_id: (chart, style) for section in report.sections for chart in section.charts
    }


def drawn(entry):
    chart, style = entry
    figure = draw.new_figure(chart.size, style)
    chart.draw(figure, style)
    figure.canvas.draw()
    return figure.axes[0]


def words(axes) -> list[str]:
    return [text.get_text() for text in axes.texts]


def race_with_sectors():
    """The synthetic race, with NOR gaining its time in sector 2 and VER quick on the straight."""

    dataset = synthetic.race()
    laps = []
    for lap in dataset.laps:
        seconds, gain = lap.lap_time_seconds, 0.5 if lap.driver == "NOR" else 0.0
        laps.append(
            lap.model_copy(
                update={
                    "sector_1_time_seconds": seconds * 0.3 + gain,
                    "sector_2_time_seconds": seconds * 0.4 - gain,
                    "sector_3_time_seconds": seconds * 0.3,
                    "speed_trap_kph": 330.0 if lap.driver == "VER" else 310.0,
                }
            )
        )
    return dataset.model_copy(update={"laps": laps})


class RaceChartTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.dataset = race_with_sectors()
        cls.charts = charts(cls.dataset)

    def test_the_race_has_its_full_set_of_charts(self) -> None:
        self.assertEqual(
            set(self.charts),
            {
                "positions", "gap-to-leader", "places", "race-trace", "race-pace", "lap-times",
                "lap-map", "sector-pace", "traffic", "top-speed", "strategy", "tyre-wear",
                "stint-pace", "pit-lane",
            },
        )

    def test_the_winner_ends_level_with_its_own_average(self) -> None:
        axes = drawn(self.charts["race-trace"])
        ends = [line.get_ydata()[-1] for line in axes.lines if len(line.get_xdata()) > 10]
        self.assertAlmostEqual(ends[0], 0.0, places=6)
        self.assertTrue(all(value < 0 for value in ends[1:]))

    def test_the_best_sector_and_the_top_speed_go_to_the_right_driver(self) -> None:
        axes = drawn(self.charts["sector-pace"])
        names = [label.get_text() for label in axes.get_yticklabels()]
        middle = [text for text in axes.texts if text.xy[0] == 1.5]
        best = next(text for text in middle if text.get_text() == "best")
        self.assertEqual(names[int(best.xy[1])], "NOR")
        axes = drawn(self.charts["top-speed"])
        self.assertEqual(axes.get_yticklabels()[0].get_text(), "VER")

    def test_charts_without_their_data_are_left_out(self) -> None:
        found = charts(synthetic.race())
        self.assertNotIn("sector-pace", found)
        self.assertNotIn("top-speed", found)
        bare = synthetic.race()
        bare.laps = [
            lap.model_copy(update={"lap_start_time_seconds": None, "lap_end_time_seconds": None})
            for lap in bare.laps
        ]
        self.assertNotIn("race-trace", charts(bare))


class BestLapChartTests(unittest.TestCase):
    def test_qualifying_and_practice_have_their_full_set(self) -> None:
        shared = {"speed-trace", "pedals", "track-map", "sector-gaps", "ideal-lap", "attempts"}
        self.assertLessEqual(
            shared | {"gap-to-pole", "teammates"}, set(charts(synthetic.qualifying()))
        )
        self.assertLessEqual(shared - {"ideal-lap"} | {"run-plan"}, set(charts(synthetic.practice())))

    def test_the_driver_who_takes_the_top_spot_last_is_named(self) -> None:
        self.assertIn("NOR", words(drawn(charts(synthetic.qualifying())["attempts"])))

    def test_corner_speed_follows_the_time_spent_in_corners(self) -> None:
        dataset = synthetic.qualifying()
        laps = [
            best_lap([lap for lap in own if lap.qualifying_segment == "Q3"])
            for driver, own in laps_by_driver(dataset).items()
            if driver in {"NOR", "VER"}
        ]
        cars = {car.driver: car for car in car_speeds(dataset, laps)}
        self.assertEqual(set(cars), {"NOR", "VER"})
        for car in cars.values():
            self.assertLess(car.corners, car.top)

    def test_brake_and_gear_are_never_averaged(self) -> None:
        dataset = synthetic.qualifying()
        driver = dataset.telemetry[0].driver
        number = dataset.telemetry[0].lap_number
        lap = next(
            lap for lap in dataset.laps if (lap.driver, lap.lap_number) == (driver, number)
        )
        trace = lap_trace(dataset, lap)
        self.assertEqual(set(trace.brake), {0.0, 1.0})
        self.assertEqual(set(trace.gear), {6.0})

    def test_best_laps_can_be_explored_with_throttle_and_gear(self) -> None:
        dataset = synthetic.qualifying()
        answer = Explorer(dataset, build_report(dataset)[0]).answer(View(kind="lap"))
        self.assertEqual([panel.unit for panel in answer.panels], ["speed", "seconds", "percent", "gear"])


if __name__ == "__main__":
    unittest.main()
