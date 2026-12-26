"""Practice report: one-lap pace, long runs and run plans."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Any

from f1_telemetry_charts.data.models import DriverMetadata, LapRecord, SessionDataset
from f1_telemetry_charts.session_report import draw, field_charts
from f1_telemetry_charts.session_report.metrics import (
    Pace,
    best_lap,
    clean_laps,
    compare,
    format_lap,
    fuel_seconds_per_lap,
    ideal_lap,
    laps_by_driver,
    measure_pace,
    paired_differences,
    plural,
    rain_share,
    sectors,
    slope,
    split_stints,
    tyre_age,
    weather_facts,
)
from f1_telemetry_charts.session_report.models import (
    Chart,
    Insight,
    Section,
    SessionReport,
    Table,
    View,
)
from f1_telemetry_charts.session_report.style import Style
from f1_telemetry_charts.session_report.traces import (
    LapComparison,
    compare_laps,
    comparison_charts,
)

LONG_RUN_LAPS = 5
LONG_RUN_SPREAD = 1.03
# Ten kilograms of fuel are worth this much per lap, so a smaller gap between
# two long runs says nothing about the cars.
FUEL_DOUBT_SECONDS = 0.3


@dataclass(frozen=True)
class Runner:
    driver: str
    name: str
    team: str
    laps: int
    best: LapRecord
    ideal: float | None


@dataclass(frozen=True)
class LongRun:
    driver: str
    compound: str
    first_lap: int
    start_age: float
    pace: Pace
    slope: float | None
    points: list[tuple[int, float]]


class PracticeData:
    def __init__(self, dataset: SessionDataset):
        self.dataset = dataset
        self.laps = laps_by_driver(dataset)
        known = {driver.abbreviation: driver for driver in dataset.drivers}
        runners = []
        for code, laps in self.laps.items():
            best = best_lap(laps)
            if best is None:
                continue
            driver = known.get(code, DriverMetadata(abbreviation=code))
            runners.append(
                Runner(
                    code,
                    driver.full_name or code,
                    driver.team_name or "",
                    len(laps),
                    best,
                    ideal_lap(laps),
                )
            )
        self.runners = sorted(runners, key=lambda item: item.best.lap_time_seconds)
        total = max((lap.lap_number for lap in dataset.laps), default=0)
        # Fuel load is not published, but a run still gets lighter every lap.
        # Practice lap counts say nothing about race distance, so 57 laps is the
        # fallback when the circuit length is unknown.
        self.fuel = fuel_seconds_per_lap(dataset, max(total, 57))
        self.long_runs = sorted(
            (run for laps in self.laps.values() for run in self._long_runs(laps)),
            key=lambda run: (run.compound, run.pace.seconds),
        )

    def _long_runs(self, laps: list[LapRecord]) -> list[LongRun]:
        """Runs of at least five clean laps in a row at a steady pace."""

        clean = {lap.lap_number for lap in clean_laps(laps)}
        result: list[LongRun] = []
        for stint in split_stints(laps):
            groups: list[list[LapRecord]] = [[]]
            for lap in stint:
                current = groups[-1]
                if lap.lap_number not in clean:
                    if current:
                        groups.append([])
                    continue
                fastest = min(
                    (item.lap_time_seconds for item in current),
                    default=lap.lap_time_seconds,
                )
                slowest = max(
                    (item.lap_time_seconds for item in current),
                    default=lap.lap_time_seconds,
                )
                if (
                    lap.lap_time_seconds > fastest * LONG_RUN_SPREAD
                    or slowest > lap.lap_time_seconds * LONG_RUN_SPREAD
                ):
                    groups.append([])
                groups[-1].append(lap)
            for run in groups:
                if len(run) < LONG_RUN_LAPS:
                    continue
                pace = measure_pace(run[0].driver, [lap.lap_time_seconds for lap in run])
                result.append(
                    LongRun(
                        driver=run[0].driver,
                        compound=run[0].compound or "UNKNOWN",
                        first_lap=run[0].lap_number,
                        start_age=tyre_age(run[0], stint),
                        pace=pace,
                        slope=slope(
                            [
                                (index, lap.lap_time_seconds + self.fuel * index)
                                for index, lap in enumerate(run)
                            ]
                        ),
                        points=[
                            (index, lap.lap_time_seconds)
                            for index, lap in enumerate(run, start=1)
                        ],
                    )
                )
        return result

    def runs_by_compound(self) -> dict[str, list[LongRun]]:
        """One run per driver and compound: the longest one."""

        chosen: dict[tuple[str, str], LongRun] = {}
        for run in self.long_runs:
            key = (run.compound, run.driver)
            if key not in chosen or run.pace.laps > chosen[key].pace.laps:
                chosen[key] = run
        grouped: dict[str, list[LongRun]] = defaultdict(list)
        for run in chosen.values():
            grouped[run.compound].append(run)
        return {
            compound: sorted(runs, key=lambda run: run.pace.seconds)
            for compound, runs in sorted(
                grouped.items(), key=lambda item: -len(item[1])
            )
        }


def build(dataset: SessionDataset, style: Style, focus: list[str]) -> SessionReport:
    data = PracticeData(dataset)
    if not data.runners:
        raise ValueError("This session has no timed lap, so there is nothing to report.")
    chosen = [item for code in focus for item in data.runners if item.driver == code]
    pair = (chosen + [item for item in data.runners if item not in chosen])[:2]
    pair.sort(key=lambda item: item.best.lap_time_seconds)
    comparison = (
        compare_laps(dataset, pair[0].best, pair[1].best) if len(pair) == 2 else None
    )
    fastest = data.runners[0]
    return SessionReport(
        title=f"{dataset.metadata.event} {dataset.metadata.season}",
        subtitle=_session_name(dataset.metadata.session),
        kind="practice",
        facts=[
            ("Fastest", fastest.name),
            ("Time", format_lap(fastest.best.lap_time_seconds)),
            ("Laps run", str(sum(item.laps for item in data.runners))),
            *weather_facts(dataset),
        ],
        insights=_insights(data),
        sections=[
            section
            for section in (
                Section(
                    "one-lap",
                    "One-lap pace",
                    charts=[
                        Chart(
                            "gap-to-fastest",
                            "Gap to the fastest lap",
                            "Best lap of each driver, on any tyre.",
                            lambda figure, _: _draw_gaps(figure, data, style),
                            (11.0, 7.2),
                        ),
                        *(comparison_charts(comparison, style) if comparison else []),
                        *field_charts.best_sector_chart([item.best for item in data.runners], style),
                        *field_charts.ideal_chart(
                            [
                                (item.driver, item.best.lap_time_seconds, item.ideal)
                                for item in data.runners
                                if item.ideal
                            ],
                            style,
                            " of the session",
                        ),
                        *field_charts.speed_chart(dataset, [item.best for item in data.runners], style),
                        *field_charts.attempts_chart(dataset.laps, style, []),
                    ],
                    tables=[_classification(data)],
                ),
                Section(
                    "long-runs",
                    "Long runs",
                    charts=_long_run_charts(data, style),
                    tables=_long_run_tables(data),
                ),
                Section("runs", "Run plans", charts=_run_charts(data, style)),
            )
            if section.charts or section.tables
        ],
        notes=_notes(data, comparison),
    )


def _session_name(name: str) -> str:
    short = {"fp1": "Practice 1", "fp2": "Practice 2", "fp3": "Practice 3"}
    return short.get(name.strip().lower(), name)


def _insights(data: PracticeData) -> list[Insight]:
    fastest = data.runners[0]
    text = f"{fastest.name} was fastest in {format_lap(fastest.best.lap_time_seconds)}"
    if fastest.best.compound:
        text += f" on {fastest.best.compound.lower()} tyres"
    if len(data.runners) > 1:
        second = data.runners[1]
        gap = second.best.lap_time_seconds - fastest.best.lap_time_seconds
        text += f", {gap:.3f} s ahead of {second.name}"
        if second.best.compound and second.best.compound != fastest.best.compound:
            text += f" on {second.best.compound.lower()}s"
    pair = [item.driver for item in data.runners[:2]]
    insights = [
        Insight(
            text + ".",
            "Best valid lap; fuel loads and engine modes are unknown",
            view=View(kind="lap", drivers=pair) if len(pair) == 2 else None,
        )
    ]

    ideal = sorted((item for item in data.runners if item.ideal), key=lambda item: item.ideal)
    if len(ideal) > 1 and ideal[0].driver != fastest.driver:
        insights.append(
            Insight(
                f"{ideal[0].driver} had the best ideal lap ({format_lap(ideal[0].ideal)}) without putting it together.",
                "Sum of best sectors",
                view=View(kind="chart", chart="gap-to-fastest"),
            )
        )
    for compound, runs in list(data.runs_by_compound().items())[:2]:
        if len(runs) < 2:
            continue
        first, second = runs[0], runs[1]
        gap = second.pace.seconds - first.pace.seconds
        strength = compare(
            first.pace,
            second.pace,
            minimum=LONG_RUN_LAPS,
            paired=paired_differences(dict(first.points), dict(second.points)),
        )
        if strength == "clear" and gap < FUEL_DOUBT_SECONDS:
            strength = "close"
        insights.append(
            Insight(
                f"Best {compound.lower()} long run: {first.driver}, {gap:.2f} s per lap quicker than {second.driver}.",
                f"Median of {first.pace.laps} and {second.pace.laps} consecutive laps; fuel loads are unknown",
                strength,
                View(kind="runs", drivers=[first.driver, second.driver], tyre=compound),
            )
        )
    if not data.long_runs:
        insights.append(
            Insight(
                "Nobody completed a long run.",
                f"No driver strung together {LONG_RUN_LAPS} steady laps",
            )
        )
    most = max(data.runners, key=lambda item: item.laps)
    least = min(data.runners, key=lambda item: item.laps)
    if most.laps > least.laps:
        insights.append(
            Insight(
                f"{most.driver} ran the most laps ({most.laps}), {least.driver} the fewest ({least.laps}).",
                "All laps, including in and out laps",
                view=View(kind="chart", chart="run-plan"),
            )
        )
    return insights


def _classification(data: PracticeData) -> Table:
    fastest = data.runners[0].best.lap_time_seconds
    best_sectors = [
        min(
            (value for item in data.runners if (value := sectors(item.best)[index])),
            default=None,
        )
        for index in range(3)
    ]
    rows = []
    for position, item in enumerate(data.runners, start=1):
        gap = item.best.lap_time_seconds - fastest
        rows.append(
            [
                position,
                item.driver,
                item.team,
                format_lap(item.best.lap_time_seconds),
                f"+{gap:.3f}" if gap else "–",
                (item.best.compound or "–").title(),
                *(
                    "–"
                    if value is None or low is None
                    else ("best" if value == low else f"+{value - low:.3f}")
                    for value, low in zip(sectors(item.best), best_sectors, strict=True)
                ),
                format_lap(item.ideal),
                item.laps,
            ]
        )
    return Table(
        "classification",
        "Best laps",
        ["Pos", "Driver", "Team", "Best lap", "Gap", "Tyre", "S1", "S2", "S3", "Ideal lap", "Laps"],
        rows,
        note="Sector columns show the gap to the best sector among these laps.",
    )


def _long_run_tables(data: PracticeData) -> list[Table]:
    if not data.long_runs:
        return []
    return [
        Table(
            "long-runs",
            "Long runs",
            ["Tyre", "Driver", "Median lap", "Laps", "From lap", "Tyre age", "Wear per lap"],
            [
                [
                    run.compound.title(),
                    run.driver,
                    format_lap(run.pace.seconds),
                    run.pace.laps,
                    run.first_lap,
                    f"{run.start_age:.0f}",
                    f"{run.slope:+.3f}" if run.slope is not None else "–",
                ]
                for runs in data.runs_by_compound().values()
                for run in runs
            ],
            note="Longest run of each driver on each tyre. Wear is corrected for fuel burn within the run.",
        )
    ]


def _notes(data: PracticeData, comparison: LapComparison | None) -> list[str]:
    notes = [
        f"A long run is at least {LONG_RUN_LAPS} clean laps in a row within {LONG_RUN_SPREAD - 1:.0%} of each other.",
        "Fuel loads are not published. A gap between two teams' long runs can come from fuel alone: 10 kg is worth about 0.3 s per lap.",
    ]
    deleted = sum(1 for lap in data.dataset.laps if lap.is_deleted)
    if deleted:
        notes.append(f"{plural(deleted, 'deleted lap')} excluded.")
    if comparison is None:
        notes.append("No detailed telemetry was available for the two fastest laps.")
    if rain_share(data.dataset) > 0:
        notes.append("Rain was recorded, so laps set at different times are not directly comparable.")
    return notes


def _draw_gaps(figure: Any, data: PracticeData, style: Style) -> None:
    axes = figure.add_subplot()
    draw.style_axes(axes, style, grid="x")
    fastest = data.runners[0].best.lap_time_seconds
    draw.ranked_bars(
        axes,
        [
            (item.driver, item.best.lap_time_seconds - fastest)
            for item in data.runners
        ],
        style,
        label="Seconds behind the fastest lap",
    )
    axes.set_yticks(
        range(len(data.runners)),
        [
            f"{item.driver}  {draw.compound_letter(item.best.compound)}"
            for item in data.runners
        ],
    )


def _long_run_charts(data: PracticeData, style: Style) -> list[Chart]:
    grouped = {
        compound: runs for compound, runs in data.runs_by_compound().items() if len(runs) > 1
    }
    if not grouped:
        return []
    return [
        Chart(
            f"long-runs-{compound.lower()}",
            f"Long runs on {compound.lower()} tyres",
            "Lap times as driven. The six quickest runs are named; the rest are grey.",
            lambda figure, _, runs=runs: _draw_long_runs(figure, runs, style),
            (11.0, 5.8),
        )
        for compound, runs in list(grouped.items())[:2]
    ]


def _draw_long_runs(figure: Any, runs: list[LongRun], style: Style) -> None:
    axes = figure.add_subplot()
    draw.style_axes(axes, style)
    labels = []
    longest = max(len(run.points) for run in runs)
    for index, run in reversed(list(enumerate(runs))):
        named = index < 6
        color = style.color(run.driver) if named else style.theme.faint
        axes.plot(
            *zip(*run.points, strict=True),
            color=color,
            linestyle=style.dash(run.driver) if named else "-",
            linewidth=2.2 if named else 1.0,
            alpha=1.0 if named else 0.6,
            marker="o",
            markersize=5 if named else 3,
        )
        if named:
            axes.plot(
                [run.points[-1][0], longest],
                [run.points[-1][1]] * 2,
                color=style.theme.grid,
                linewidth=0.8,
                linestyle=":",
            )
            labels.append((run.points[-1][1], f"{run.driver} {format_lap(run.pace.seconds, 2)}", color))
    low, high = axes.get_ylim()
    draw.end_labels(axes, labels, x=longest, gap=(high - low) / 17, ink=style.theme.ink)
    draw.lap_axis(axes.yaxis)
    axes.set_xlim(0.7, longest)
    axes.xaxis.get_major_locator().set_params(integer=True)
    axes.set_xlabel("Lap of the run")


def _run_charts(data: PracticeData, style: Style) -> list[Chart]:
    if not any(lap.compound for lap in data.dataset.laps):
        return []
    return [
        Chart(
            "run-plan",
            "Run plans",
            "Every stint, in order of best lap. Letter is the compound, number is the laps run.",
            lambda figure, _: _draw_runs(figure, data, style),
            (11.0, 7.0),
        )
    ]


def _draw_runs(figure: Any, data: PracticeData, style: Style) -> None:
    axes = figure.add_subplot()
    draw.style_axes(axes, style, grid="none")
    draw.stint_bars(
        axes,
        [
            (
                item.driver,
                [
                    (
                        stint[0].lap_number - 0.5,
                        stint[-1].lap_number - stint[0].lap_number + 1,
                        stint[0].compound,
                    )
                    for stint in split_stints(data.laps[item.driver])
                ],
            )
            for item in data.runners
        ],
        style,
    )
    axes.set_xlim(0.5, max(item.laps for item in data.runners) + 0.5)
    axes.xaxis.get_major_locator().set_params(integer=True)
    axes.set_xlabel("Lap")
