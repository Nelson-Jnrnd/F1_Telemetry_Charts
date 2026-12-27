"""Answer the questions an analyst asks while looking at a session.

A view says what to look at: which drivers, over which laps or metres. The
explorer returns the lines to draw, the numbers for the chosen part, what could
mislead the reader, and a first sentence that the analyst is free to rewrite.
The same view later redraws the chart in the report.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from functools import cached_property
from statistics import mean
from typing import Any

from f1_telemetry_charts.data.models import LapRecord, SessionDataset
from f1_telemetry_charts.session_report import draw
from f1_telemetry_charts.session_report.metrics import (
    Pace,
    best_lap,
    compare,
    format_lap,
    join_names,
    laps_by_driver,
    measure_pace,
    paired_differences,
    plural,
    slope,
    split_stints,
    traffic_laps,
    tyre_age,
)
from f1_telemetry_charts.session_report.models import (
    Chart,
    ReportError,
    SessionReport,
    Strength,
    View,
)
from f1_telemetry_charts.session_report.practice import (
    FUEL_DOUBT_SECONDS,
    LONG_RUN_LAPS,
    PracticeData,
)
from f1_telemetry_charts.session_report.qualifying import QualifyingData
from f1_telemetry_charts.session_report.race import RaceData
from f1_telemetry_charts.session_report.style import LIGHT, Style, build_style
from f1_telemetry_charts.session_report.traces import LapComparison, compare_laps

LABELS = {
    "pace": "Pace",
    "gap": "Gap",
    "runs": "Long runs",
    "lap": "Best laps",
    "chart": "Report charts",
}
MAX_DRIVERS = {"pace": 4, "runs": 4, "gap": 2, "lap": 2}
TRAFFIC_DOUBT_SHARE = 0.4
TYRE_AGE_DOUBT_LAPS = 5
LAP_GAIN_DOUBT_SECONDS = 0.03
STEADY_GAP_SECONDS = 0.3
RANGE_MARGIN = 0.2
SLOW_CORNER_KPH = 150.0
# A driver needs this many samples in a lap for a corner-by-corner comparison.
MIN_TRACE_SAMPLES = 100


@dataclass(frozen=True)
class Series:
    driver: str
    points: list[tuple[float, float | None]]


@dataclass(frozen=True)
class Panel:
    label: str
    unit: str  # "lap" for lap times, "seconds", "speed", "percent" or "gear"
    series: list[Series]


@dataclass(frozen=True)
class Answer:
    """What a view shows. ``text`` is a suggestion, never a final statement."""

    view: View
    title: str
    x_label: str
    x_range: tuple[float, float]
    panels: list[Panel] = field(default_factory=list)
    periods: list[tuple[str, float, float]] = field(default_factory=list)
    marks: list[tuple[str, float]] = field(default_factory=list)
    ranges: list[tuple[str, float, float]] = field(default_factory=list)
    columns: list[str] = field(default_factory=list)
    rows: list[list[str]] = field(default_factory=list)
    text: str = ""
    basis: str = ""
    strength: Strength = "clear"
    cautions: list[str] = field(default_factory=list)


class Explorer:
    """Every view of one session. Keeps what is slow to compute."""

    def __init__(self, dataset: SessionDataset, report: SessionReport):
        self.dataset = dataset
        self.report = report
        self.laps = laps_by_driver(dataset)
        self.charts: dict[str, Chart] = {
            chart.chart_id: chart for section in report.sections for chart in section.charts
        }

    @cached_property
    def race(self) -> RaceData:
        return RaceData(self.dataset)

    @cached_property
    def practice(self) -> PracticeData:
        return PracticeData(self.dataset)

    @cached_property
    def traffic(self) -> set[tuple[str, int]]:
        return traffic_laps(self.dataset)

    @cached_property
    def order(self) -> list[str]:
        """Drivers in the order of the result."""

        if self.report.kind == "race":
            ranked = self.race.order
        elif self.report.kind == "practice":
            ranked = [runner.driver for runner in self.practice.runners]
        else:
            ranked = [entry.driver for entry in QualifyingData(self.dataset).entries]
        return [driver for driver in ranked if driver in self.laps]

    @cached_property
    def reference_laps(self) -> dict[str, LapRecord]:
        """The lap each driver is compared on, when it has full telemetry."""

        if self.report.kind == "qualifying":
            chosen = {item.driver: item.lap for item in QualifyingData(self.dataset).entries}
        else:
            chosen = {driver: best_lap(laps) for driver, laps in self.laps.items()}
        counts: dict[tuple[str, int], int] = {}
        for sample in self.dataset.telemetry:
            key = (sample.driver, sample.lap_number)
            counts[key] = counts.get(key, 0) + 1
        return {
            driver: lap
            for driver, lap in chosen.items()
            if lap and counts.get((driver, lap.lap_number), 0) >= MIN_TRACE_SAMPLES
        }

    def drivers_for(self, kind: str, tyre: str | None = None) -> list[str]:
        if kind == "pace":
            return [driver for driver in self.order if self.race.clean.get(driver)]
        if kind == "gap":
            return [
                driver
                for driver in self.order
                if any(lap.lap_end_time_seconds is not None for lap in self.laps[driver])
            ]
        if kind == "lap":
            return [driver for driver in self.order if driver in self.reference_laps]
        if kind == "runs":
            return [run.driver for run in self.practice.runs_by_compound().get(tyre or "", [])]
        return []

    def options(self) -> dict[str, Any]:
        """Which views exist, who can be compared in them, and where to start."""

        views = []
        kinds = {
            "race": ["pace", "gap", "lap"],
            "qualifying": ["lap"],
            "practice": ["runs", "lap"],
        }[self.report.kind]
        for kind in kinds:
            tyres = list(self.practice.runs_by_compound()) if kind == "runs" else []
            groups = {tyre: self.drivers_for(kind, tyre) for tyre in tyres}
            drivers = [] if tyres else self.drivers_for(kind)
            # One long run says something; one car has no gap and no rival lap.
            if any(groups.values()) or len(drivers) >= (1 if kind == "pace" else 2):
                views.append(
                    {
                        "kind": kind,
                        "label": LABELS[kind],
                        "drivers": drivers,
                        "tyres": groups,
                        "max_drivers": MAX_DRIVERS[kind],
                    }
                )
        if self.charts:
            views.append(
                {
                    "kind": "chart",
                    "label": LABELS["chart"],
                    "drivers": [],
                    "tyres": {},
                    "max_drivers": 0,
                    "charts": [
                        {"id": key, "title": chart.title} for key, chart in self.charts.items()
                    ],
                }
            )
        style = build_style(self.dataset, LIGHT)
        names = {item.abbreviation: item.full_name for item in self.dataset.drivers}
        drivers = {
            code: {
                "name": names.get(code) or code,
                "color": style.color(code),
                "second": code in style.second_drivers,
            }
            for code in self.order
        }
        return {"views": views, "drivers": drivers, "leads": self.leads()}

    def leads(self) -> list[dict[str, Any]]:
        """Automatic observations, each with the view that shows it."""

        result = []
        for insight in self.report.insights:
            if insight.view is None:
                continue
            try:
                view = self.answer(insight.view).view
            except ReportError:
                continue
            result.append(
                {"text": insight.text, "strength": insight.strength, "view": view.model_dump()}
            )
        return result

    def answer(self, view: View) -> Answer:
        handlers: dict[str, Callable[[View], Answer]] = {
            "pace": self._pace,
            "gap": self._gap,
            "runs": self._runs,
            "lap": self._lap,
            "chart": self._chart,
        }
        needed = {"pace": "race", "gap": "race", "runs": "practice"}.get(view.kind)
        if needed and self.report.kind != needed:
            raise ReportError(f"{LABELS[view.kind]} is not available for this session.")
        return handlers[view.kind](view)

    # --- Choosing drivers and range -----------------------------------------

    def _drivers(self, view: View, *, least: int = 1) -> list[str]:
        known = self.drivers_for(view.kind, view.tyre)
        chosen = list(dict.fromkeys(code.strip().upper() for code in view.drivers))
        missing = [code for code in chosen if code not in known]
        if missing:
            raise ReportError(f"No {LABELS[view.kind].lower()} data for {join_names(missing)}.")
        wanted = least if chosen else 2
        for code in known:
            if len(chosen) >= wanted:
                break
            if code not in chosen:
                chosen.append(code)
        if len(chosen) < least:
            raise ReportError("Not enough drivers have the data for this comparison.")
        if len(chosen) > MAX_DRIVERS[view.kind]:
            raise ReportError(f"Choose at most {MAX_DRIVERS[view.kind]} drivers.")
        return chosen

    @staticmethod
    def _range(view: View, low: float, high: float) -> tuple[float, float]:
        start = low if view.start is None else min(max(view.start, low), high)
        end = high if view.end is None else min(max(view.end, low), high)
        return (start, end) if start <= end else (end, start)

    # --- Pace over a range of race laps ---------------------------------------

    def _pace(self, view: View) -> Answer:
        race = self.race
        drivers = self._drivers(view)
        low, high = 1, race.total_laps
        start, end = self._range(view, low, high)
        start, end = round(start), round(end)
        inside = {
            driver: [lap for lap in race.clean[driver] if start <= lap.lap_number <= end]
            for driver in drivers
        }
        paces = _ranked(
            {driver: [race.corrected(lap) for lap in laps] for driver, laps in inside.items()}
        )
        where = "over the race" if (start, end) == (low, high) else _laps(start, end)
        # Across a tyre change, the slope mixes wear with the new tyre.
        trends = {
            driver: slope([(lap.lap_number, race.corrected(lap)) for lap in laps])
            if len(split_stints(laps)) == 1
            else None
            for driver, laps in inside.items()
        }
        rows = []
        for pace in paces:
            laps = inside[pace.driver]
            tyres = [
                draw.compound_letter(stint[0].compound) for stint in split_stints(laps)
            ]
            trend = trends[pace.driver]
            rows.append(
                [
                    pace.driver,
                    format_lap(pace.seconds),
                    _behind(pace, paces[0]),
                    f"{trend:+.3f}" if trend is not None and pace.laps >= 3 else "–",
                    "-".join(tyres),
                    f"{self._traffic_share(laps):.0%}",
                    str(pace.laps),
                ]
            )
        text, strength = _pace_text(
            paces,
            where,
            trends,
            {
                driver: {lap.lap_number: race.corrected(lap) for lap in laps}
                for driver, laps in inside.items()
            },
        )
        cautions = [f"{driver} has no clean lap here" for driver in drivers if not inside[driver]]
        cautions += self._pace_cautions(inside)
        if race.wet:
            cautions.append("track conditions changed with rain")
        first = drivers[0]
        ranges = [
            (f"{first} stint {index}", stint[0].lap_number, stint[-1].lap_number)
            for index, stint in enumerate(split_stints(self.laps[first]), start=1)
            if len(stint) >= 3
        ]
        return Answer(
            view=view.model_copy(update={"drivers": drivers, "start": start, "end": end}),
            title=f"Race pace: {join_names(drivers)}",
            x_label="Lap",
            x_range=(low, high),
            panels=[
                Panel(
                    "Lap time, corrected for fuel",
                    "lap",
                    [
                        Series(
                            driver,
                            _with_breaks(
                                [(lap.lap_number, race.corrected(lap)) for lap in race.clean[driver]]
                            ),
                        )
                        for driver in drivers
                    ],
                )
            ],
            periods=race.periods,
            ranges=ranges if len(ranges) > 1 else [],
            columns=["Driver", "Median", "Gap", "Trend per lap", "Tyres", "In traffic", "Laps"],
            rows=rows,
            text=text,
            basis=f"Median of {_counts(paces)}, corrected for fuel",
            strength=strength,
            cautions=cautions,
        )

    def _traffic_share(self, laps: list[LapRecord]) -> float:
        if not laps:
            return 0.0
        return sum((lap.driver, lap.lap_number) in self.traffic for lap in laps) / len(laps)

    def _pace_cautions(self, inside: dict[str, list[LapRecord]]) -> list[str]:
        filled = {driver: laps for driver, laps in inside.items() if laps}
        cautions = []
        if len(filled) > 1:
            tyres = {
                driver: frozenset(lap.compound for lap in laps if lap.compound)
                for driver, laps in filled.items()
            }
            if len(set(tyres.values())) > 1:
                cautions.append("the drivers used different tyres")
            ages = [
                mean(
                    tyre_age(lap, stint)
                    for stint in split_stints(laps)
                    for lap in stint
                )
                for laps in filled.values()
            ]
            if max(ages) - min(ages) >= TYRE_AGE_DOUBT_LAPS:
                cautions.append(f"tyre age differs by {max(ages) - min(ages):.0f} laps on average")
        cautions += [
            f"{driver} spent {share:.0%} of these laps in traffic"
            for driver, laps in filled.items()
            if (share := self._traffic_share(laps)) >= TRAFFIC_DOUBT_SHARE
        ]
        return cautions

    # --- Gap between two cars -------------------------------------------------

    def _gap(self, view: View) -> Answer:
        race = self.race
        first, second = drivers = self._drivers(view, least=2)
        ends = {
            driver: {
                lap.lap_number: lap.lap_end_time_seconds
                for lap in self.laps[driver]
                if lap.lap_end_time_seconds is not None
            }
            for driver in drivers
        }
        shared = sorted(ends[first].keys() & ends[second].keys())
        if len(shared) < 2:
            raise ReportError(f"{first} and {second} did not complete two laps together.")
        gaps = {number: ends[second][number] - ends[first][number] for number in shared}
        low, high = shared[0], shared[-1]
        start, end = self._range(view, low, high)
        start = min(shared, key=lambda number: abs(number - start))
        end = min(shared, key=lambda number: abs(number - end))
        if start == end:
            index = min(shared.index(start), len(shared) - 2)
            start, end = shared[index], shared[index + 1]
        stops = [
            (stop.driver, stop.lap)
            for stop in race.stops
            if stop.driver in drivers and start - 1 < stop.lap <= end
        ]
        cautions = [
            f"{driver} stopped on {_lap_list([lap for name, lap in stops if name == driver])}"
            for driver in dict.fromkeys(name for name, _ in stops)
        ]
        cautions += [
            f"{name} on {_laps(a, b, bare=True)}"
            for name, a, b in race.periods
            if a <= end and b >= start
        ]
        before, after = gaps[start], gaps[end]
        change = after - before
        edges = [low, *(stop.lap for stop in race.stops if stop.driver in drivers), high]
        phases = [(a + 2, b - 1) for a, b in zip(sorted(edges), sorted(edges)[1:], strict=False)]
        return Answer(
            view=view.model_copy(update={"drivers": drivers, "start": start, "end": end}),
            title=f"Gap: {first} and {second}",
            x_label="Lap",
            x_range=(low, high),
            panels=[
                Panel(
                    f"{second} behind {first} (s)",
                    "seconds",
                    [Series(second, [(number, gap) for number, gap in gaps.items()])],
                )
            ],
            periods=race.periods,
            ranges=[
                (_laps(a, b, bare=True).capitalize(), a, b) for a, b in phases if b - a >= 4
            ][:6],
            columns=["", f"Lap {start}", f"Lap {end}", "Change", "Per lap"],
            rows=[
                [
                    f"{second} behind {first}",
                    f"{before:+.1f} s",
                    f"{after:+.1f} s",
                    f"{change:+.1f} s",
                    f"{change / (end - start):+.2f} s",
                ]
            ],
            text=_gap_text(first, second, before, after, start, end),
            basis="Time between the two cars at the finish line",
            cautions=cautions,
        )

    # --- Long runs ------------------------------------------------------------

    def _runs(self, view: View) -> Answer:
        groups = self.practice.runs_by_compound()
        if not groups:
            raise ReportError("Nobody completed a long run in this session.")
        tyre = (view.tyre or next(iter(groups))).upper()
        if tyre not in groups:
            raise ReportError(f"There is no long run on {tyre.lower()} tyres.")
        view = view.model_copy(update={"tyre": tyre})
        drivers = self._drivers(view)
        runs = {run.driver: run for run in groups[tyre] if run.driver in drivers}
        high = max(len(run.points) for run in runs.values())
        start, end = (round(value) for value in self._range(view, 1, high))
        inside = {
            driver: [(x, y) for x, y in runs[driver].points if start <= x <= end]
            for driver in drivers
        }
        paces = _ranked({driver: [y for _, y in points] for driver, points in inside.items()})
        trends = {driver: slope(points) for driver, points in inside.items()}
        where = f"on {tyre.lower()} long runs"
        if (start, end) != (1, high):
            where += f", {_laps(start, end, bare=True)} of the run"
        text, strength = _pace_text(
            paces, where, trends, {driver: dict(points) for driver, points in inside.items()}
        )
        if (
            strength == "clear"
            and len(paces) > 1
            and paces[1].seconds - paces[0].seconds < FUEL_DOUBT_SECONDS
        ):
            strength = "close"
        ages = [runs[driver].start_age for driver in drivers]
        cautions = ["fuel loads are unknown"]
        if max(ages) - min(ages) >= TYRE_AGE_DOUBT_LAPS:
            cautions.append(f"tyre age at the start differs by {max(ages) - min(ages):.0f} laps")
        return Answer(
            view=view.model_copy(update={"drivers": drivers, "start": start, "end": end}),
            title=f"{tyre.title()} long runs: {join_names(drivers)}",
            x_label="Lap of the run",
            x_range=(1, high),
            panels=[
                Panel("Lap time", "lap", [Series(driver, runs[driver].points) for driver in drivers])
            ],
            columns=["Driver", "Median", "Gap", "Trend per lap", "Tyre age", "Laps"],
            rows=[
                [
                    pace.driver,
                    format_lap(pace.seconds),
                    _behind(pace, paces[0]),
                    f"{trends[pace.driver]:+.3f}" if pace.laps >= 3 else "–",
                    f"{runs[pace.driver].start_age:.0f}",
                    str(pace.laps),
                ]
                for pace in paces
            ],
            text=text,
            basis=f"Median of {_counts(paces, 'lap')}",
            strength=strength,
            cautions=cautions,
        )

    # --- Two best laps, corner by corner ----------------------------------------

    def _comparison(self, drivers: list[str]) -> LapComparison:
        laps = sorted(
            (self.reference_laps[driver] for driver in drivers),
            key=lambda lap: lap.lap_time_seconds,
        )
        comparison = compare_laps(self.dataset, *laps)
        if comparison is None:
            raise ReportError("There is not enough telemetry to compare these laps.")
        return comparison

    def lap_moments(self, view: View, driver: str) -> tuple[float, float]:
        """Seconds from the start line to both ends of a best-lap view."""

        if view.kind != "lap":
            raise ReportError("The start line can only be used with a best-lap view.")
        comparison = self._comparison(self._drivers(view, least=2))
        trace = next(
            (item for item in (comparison.first, comparison.second) if item.driver == driver),
            None,
        )
        if trace is None:
            raise ReportError(f"{driver} is not in this comparison.")
        start, end = self._range(view, 0.0, trace.distance[-1])
        return tuple(
            trace.elapsed[
                min(range(len(trace.distance)), key=lambda item: abs(trace.distance[item] - at))
            ]
            for at in (start, end)
        )

    def _lap(self, view: View) -> Answer:
        drivers = self._drivers(view, least=2)
        comparison = self._comparison(drivers)
        first, second = comparison.first, comparison.second
        distance, delta = first.distance, comparison.delta
        length = distance[-1]
        start, end = self._range(view, 0.0, length)
        a = min(range(len(distance)), key=lambda index: abs(distance[index] - start))
        b = min(range(len(distance)), key=lambda index: abs(distance[index] - end))
        if a == b:
            a, b = max(a - 1, 0), min(b + 1, len(distance) - 1)
        start, end = distance[a], distance[b]
        whole = a == 0 and b == len(distance) - 1
        gain = delta[b] - delta[a]
        ahead, behind = (first, second) if gain >= 0 else (second, first)
        lap_a, lap_b = (self.reference_laps[trace.driver] for trace in (first, second))
        if whole:
            text = f"{first.driver}'s best lap was {gain:.3f} s quicker than {second.driver}'s."
            basis, strength = "Official lap times", "clear"
        else:
            where = _place(start, end, comparison.corners)
            strength = "close" if abs(gain) < LAP_GAIN_DOUBT_SECONDS else "clear"
            text = (
                f"{ahead.driver} and {behind.driver} were equal {where}."
                if strength == "close"
                else f"{ahead.driver} gained {abs(gain):.2f} s on {behind.driver} {where}."
            )
            basis = "Telemetry of both best laps, about four samples per second"
        cautions = []
        if lap_a.compound != lap_b.compound and lap_a.compound and lap_b.compound:
            cautions.append(
                f"{first.driver} on {lap_a.compound.lower()} tyres, {second.driver} on {lap_b.compound.lower()}"
            )
        if self.report.kind == "qualifying" and lap_a.qualifying_segment != lap_b.qualifying_segment:
            cautions.append(
                f"the laps come from {lap_a.qualifying_segment} and {lap_b.qualifying_segment}, so the track changed"
            )
        if self.report.kind != "qualifying":
            cautions.append("fuel loads are unknown")
        if any(
            0 < index < len(distance) - 1 and first.speed[index] < SLOW_CORNER_KPH
            for index in (a, b)
        ):
            cautions.append("the range starts or ends in a slow corner, where the gap is less exact")
        lines = [0.0, *first.sector_lines, length]
        ranges = [
            (f"Sector {index}", low, high)
            for index, (low, high) in enumerate(zip(lines, lines[1:], strict=False), start=1)
        ]
        if len(ranges) != 3:
            ranges = []
        ranges += _biggest_gains(comparison)

        def row(trace: Any) -> list[str]:
            speed, throttle = trace.speed[a : b + 1], trace.throttle[a : b + 1]
            full = sum(value >= 98 for value in throttle) / len(throttle) if throttle else None
            return [
                trace.driver,
                f"{trace.elapsed[b] - trace.elapsed[a]:.3f} s",
                f"{min(speed):.0f} km/h",
                f"{max(speed):.0f} km/h",
                "–" if full is None else f"{full:.0%}",
            ]

        def points(values: list[float]) -> list[tuple[float, float | None]]:
            return [
                (round(x), round(y, 3)) for x, y in zip(distance, values, strict=True)
            ]

        return Answer(
            view=view.model_copy(update={"drivers": drivers, "start": start, "end": end}),
            title=f"Best laps: {first.driver} and {second.driver}",
            x_label="Distance (m)",
            x_range=(0.0, length),
            panels=[
                Panel(
                    "Speed (km/h)",
                    "speed",
                    [Series(first.driver, points(first.speed)), Series(second.driver, points(second.speed))],
                ),
                Panel(
                    f"{second.driver} behind {first.driver} (s)",
                    "seconds",
                    [Series(second.driver, points(delta))],
                ),
                *(
                    Panel(label, unit, [Series(trace.driver, points(getattr(trace, name))) for trace in (first, second)])
                    for label, unit, name in (("Throttle (%)", "percent", "throttle"), ("Gear", "gear", "gear"))
                    if getattr(first, name) and getattr(second, name)
                ),
            ],
            marks=comparison.corners,
            ranges=ranges,
            columns=["Driver", "Time here", "Lowest speed", "Top speed", "Full throttle"],
            rows=[row(first), row(second)],
            text=text,
            basis=basis,
            strength=strength,
            cautions=cautions,
        )

    # --- A chart that is already in the report ----------------------------------

    def _chart(self, view: View) -> Answer:
        chart = self.charts.get(view.chart or next(iter(self.charts), ""))
        if chart is None:
            raise ReportError("This chart is not in the report.")
        return Answer(
            view=View(kind="chart", chart=chart.chart_id),
            title=chart.title,
            x_label="",
            x_range=(0.0, 0.0),
            basis=chart.caption,
        )

    # --- Drawing for the report ---------------------------------------------------

    def chart_for(self, answer: Answer) -> Chart | None:
        """The chart that goes next to a takeaway, with its range marked."""

        if answer.view.kind == "chart":
            return self.charts[answer.view.chart]
        return Chart(
            chart_id=f"takeaway-{answer.view.key()}",
            title=answer.title,
            caption=answer.basis,
            draw=lambda figure, style: _draw_answer(figure, answer, style),
            size=(11.0, {1: 5.2, 2: 6.4, 3: 7.6}.get(len(answer.panels), 8.8)),
        )


# --- Words ------------------------------------------------------------------


def _ranked(times: dict[str, list[float]]) -> list[Pace]:
    paces = [measure_pace(driver, values) for driver, values in times.items()]
    return sorted((pace for pace in paces if pace), key=lambda pace: pace.seconds)


def _behind(pace: Pace, best: Pace) -> str:
    return "–" if pace is best else f"+{pace.seconds - best.seconds:.3f}"


def _counts(paces: list[Pace], noun: str = "clean lap") -> str:
    if len(paces) < 2:
        return plural(paces[0].laps, noun) if paces else f"0 {noun}s"
    return f"{join_names([str(pace.laps) for pace in paces])} {noun}s"


def _laps(start: float, end: float, *, bare: bool = False) -> str:
    text = f"lap {start:.0f}" if start == end else f"laps {start:.0f}–{end:.0f}"
    return text if bare else f"on {text}"


def _lap_list(laps: list[int]) -> str:
    return f"{'lap' if len(laps) == 1 else 'laps'} {join_names([str(lap) for lap in laps])}"


def _pace_text(
    paces: list[Pace],
    where: str,
    trends: dict[str, float | None],
    times: dict[str, dict[int, float]],
) -> tuple[str, Strength]:
    if not paces:
        return "", "few laps"
    best = paces[0]
    if len(paces) == 1:
        trend = trends.get(best.driver)
        strength: Strength = "clear" if best.laps >= LONG_RUN_LAPS else "few laps"
        if trend is None:
            return f"{best.driver} ran a median of {format_lap(best.seconds)} {where}.", strength
        verb = "lost" if trend >= 0 else "found"
        return f"{best.driver} {verb} {abs(trend):.3f} s per lap {where}.", strength
    second = paces[1]
    gap = second.seconds - best.seconds
    strength = compare(
        best, second, paired=paired_differences(times[best.driver], times[second.driver])
    )
    if strength == "close":
        text = f"{best.driver} and {second.driver} were closely matched {where}, {gap:.2f} s per lap apart."
    else:
        text = f"{best.driver} was {gap:.2f} s per lap quicker than {second.driver} {where}."
    if len(paces) > 2:
        others = [
            f"{pace.driver} was {pace.seconds - best.seconds:.2f} s off" for pace in paces[2:]
        ]
        text += f" {join_names(others)}."
    return text, strength


def _gap_text(
    first: str, second: str, before: float, after: float, start: int, end: int
) -> str:
    where = f"between laps {start} and {end}"
    if (before >= 0) != (after >= 0):
        winner, loser = (first, second) if after >= 0 else (second, first)
        return f"{winner} went from {abs(before):.1f} s behind {loser} to {abs(after):.1f} s ahead {where}."
    leader, chaser = (first, second) if after >= 0 else (second, first)
    change = abs(after) - abs(before)
    if abs(change) < STEADY_GAP_SECONDS:
        return f"{leader} kept {chaser} about {abs(after):.1f} s behind {where}."
    numbers = f"from {abs(before):.1f} to {abs(after):.1f} s {where}, {abs(change) / (end - start):.2f} s per lap"
    if change > 0:
        return f"{leader} pulled away from {chaser}, {numbers}."
    return f"{chaser} closed on {leader}, {numbers}."


def _place(start: float, end: float, corners: list[tuple[str, float]]) -> str:
    inside = [label for label, distance in corners if start <= distance <= end]
    if len(inside) == 1:
        return f"at turn {inside[0]}"
    if inside:
        return f"from turn {inside[0]} to turn {inside[-1]}"
    return f"between {start:.0f} and {end:.0f} m"


def _biggest_gains(comparison: LapComparison) -> list[tuple[str, float, float]]:
    """The stretch, from one speed peak to the next, where each driver gained most.

    Ten metres are worth 0.1 s at 100 km/h but 0.03 s at 320 km/h, so a gain is
    measured between points where the cars are fast.
    """

    distance, delta = comparison.first.distance, comparison.delta
    speed, reach = comparison.first.speed, 15
    peaks = [
        index
        for index in range(reach, len(speed) - reach)
        if speed[index] == max(speed[index - reach : index + reach + 1])
        and speed[index] > speed[index - 1]
    ]
    edges = [0, *peaks, len(speed) - 1]
    parts = [(a, b) for a, b in zip(edges, edges[1:], strict=False) if b - a >= 10]
    if len(parts) < 2:
        return []
    changes = [(delta[b] - delta[a], (a, b)) for a, b in parts]
    result = []
    for (change, (a, b)), trace, sign in (
        (max(changes), comparison.first, 1),
        (min(changes), comparison.second, -1),
    ):
        if change * sign >= LAP_GAIN_DOUBT_SECONDS:
            result.append(
                (f"{trace.driver}'s best part", distance[a], distance[b])
            )
    return result


def _with_breaks(points: list[tuple[int, float]]) -> list[tuple[float, float | None]]:
    """Break the line where laps were left out."""

    result: list[tuple[float, float | None]] = []
    for number, value in points:
        if result and number - result[-1][0] > 1:
            result.append((result[-1][0] + 1, None))
        result.append((number, round(value, 3)))
    return result


def _draw_answer(figure: Any, answer: Answer, style: Style) -> None:
    panels = answer.panels
    grid = figure.subplots(
        len(panels), 1, sharex=True, squeeze=False,
        gridspec_kw={"height_ratios": [3, 1.6, 1.4, 1.4][: len(panels)]},
    )
    low, high = answer.x_range
    start, end = answer.view.start, answer.view.end
    part = (start, end) != (low, high)
    if part:
        # Show the chosen part large, with some of what comes before and after.
        margin = max((end - start) * RANGE_MARGIN, (high - low) * 0.03)
        low, high = max(low, start - margin), min(high, end + margin)
    for row, panel in enumerate(panels):
        axes = grid[row][0]
        draw.style_axes(axes, style)
        if row == 0:
            periods = [
                (label, max(a, low), min(b, high))
                for label, a, b in answer.periods
                if b >= low and a <= high
            ]
            draw.shade_periods(axes, periods, style)
        for label, x in answer.marks:
            if not low <= x <= high:
                continue
            axes.axvline(x, color=style.theme.grid, linewidth=0.8, zorder=0)
            if row == 0:
                axes.annotate(
                    label, (x, 1.0), xycoords=("data", "axes fraction"), xytext=(0, 3),
                    textcoords="offset points", ha="center", color=style.theme.muted, fontsize=9,
                )
        if part:
            axes.axvspan(start, end, color=style.theme.accent, alpha=0.16, lw=0)
        shown = [
            y for series in panel.series for x, y in series.points
            if y is not None and low <= x <= high
        ]
        if part and shown:
            pad = (max(shown) - min(shown) or 1) * 0.08
            axes.set_ylim(min(shown) - pad, max(shown) + pad)
        if panel.unit == "seconds" and (not part or min(shown, default=0) <= 0 <= max(shown, default=0)):
            axes.axhline(0, color=style.theme.faint, linewidth=1)
        used: set[str] = set()
        for series in panel.series:
            color = style.color(series.driver)
            if color in used or len(panel.series) == 1:
                color = style.theme.ink
            used.add(color)
            xs = [x for x, _ in series.points]
            ys = [float("nan") if y is None else y for _, y in series.points]
            axes.plot(
                xs, ys, color=color, linewidth=2, label=series.driver,
                linestyle=style.dash(series.driver) if len(panel.series) > 1 else "-",
                marker="o" if panel.unit == "lap" else None, markersize=4,
            )
        if row == 0 and len(panel.series) > 1:
            axes.legend(
                loc="lower right", bbox_to_anchor=(1, 1.03), ncols=4, frameon=False,
                labelcolor=style.theme.ink,
            )
        if panel.unit == "lap":
            draw.lap_axis(axes.yaxis)
        elif panel.unit == "gear":
            axes.yaxis.get_major_locator().set_params(integer=True)
        axes.set_ylabel(panel.label)
    axes.set_xlim(low, high)
    axes.xaxis.get_major_locator().set_params(integer=True)
    axes.set_xlabel(answer.x_label)
