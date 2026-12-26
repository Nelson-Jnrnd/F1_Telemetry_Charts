"""Qualifying and sprint qualifying report."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Any

from f1_telemetry_charts.data.models import DriverMetadata, LapRecord, SessionDataset
from f1_telemetry_charts.session_report import draw, field_charts
from f1_telemetry_charts.session_report.metrics import (
    best_lap,
    format_lap,
    ideal_lap,
    join_names,
    laps_by_driver,
    plural,
    rain_share,
    sectors,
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

SEGMENTS = ("Q1", "Q2", "Q3")


@dataclass(frozen=True)
class Qualifier:
    driver: str
    name: str
    team: str
    position: int
    times: dict[str, float]
    lap: LapRecord | None
    ideal: float | None

    @property
    def segment(self) -> str:
        """Last segment with a lap time."""

        return next((name for name in reversed(SEGMENTS) if name in self.times), "Q1")

    @property
    def time(self) -> float | None:
        return self.times.get(self.segment)


class QualifyingData:
    def __init__(self, dataset: SessionDataset):
        self.dataset = dataset
        self.laps = laps_by_driver(dataset)
        self.prefix = "SQ" if "sprint" in dataset.metadata.session.lower() else "Q"
        self.entries = self._entries()
        self.by_driver = {item.driver: item for item in self.entries}

    def name(self, segment: str) -> str:
        return segment.replace("Q", self.prefix)

    def in_segment(self, segment: str) -> list[Qualifier]:
        """Drivers with a time in a segment, fastest first."""

        return sorted(
            (item for item in self.entries if segment in item.times),
            key=lambda item: item.times[segment],
        )

    def _entries(self) -> list[Qualifier]:
        times: dict[str, dict[str, float]] = defaultdict(dict)
        for segment in self.dataset.qualifying_segments:
            for entry in segment.entries:
                if entry.time_seconds is not None:
                    times[entry.driver][segment.segment] = entry.time_seconds
        if not times:
            for driver, laps in self.laps.items():
                for lap in laps:
                    if not lap.lap_time_seconds or lap.is_deleted:
                        continue
                    segment = lap.qualifying_segment or "Q1"
                    current = times[driver].get(segment)
                    if current is None or lap.lap_time_seconds < current:
                        times[driver][segment] = lap.lap_time_seconds
        known = {driver.abbreviation: driver for driver in self.dataset.drivers}
        codes = dict.fromkeys([*known, *times])

        def sort_key(code: str) -> tuple[float, int, float]:
            driver = known.get(code)
            own = times.get(code, {})
            reached = max((SEGMENTS.index(name) for name in own), default=-1)
            return (
                (driver.classification_position if driver else None) or 99,
                -reached,
                own.get(SEGMENTS[reached], 9999.0) if own else 9999.0,
            )

        entries = []
        for index, code in enumerate(sorted(codes, key=sort_key), start=1):
            driver = known.get(code, DriverMetadata(abbreviation=code))
            own = times.get(code, {})
            segment = next((name for name in reversed(SEGMENTS) if name in own), None)
            laps = self.laps.get(code, [])
            in_segment = [
                lap for lap in laps if lap.qualifying_segment in {segment, None}
            ]
            entries.append(
                Qualifier(
                    driver=code,
                    name=driver.full_name or code,
                    team=driver.team_name or "",
                    position=driver.classification_position or index,
                    times=own,
                    lap=best_lap(in_segment),
                    ideal=ideal_lap(in_segment),
                )
            )
        return entries


def build(dataset: SessionDataset, style: Style, focus: list[str]) -> SessionReport:
    data = QualifyingData(dataset)
    chosen = [data.by_driver[code] for code in focus if code in data.by_driver]
    pair = (chosen + [item for item in data.entries if item not in chosen])[:2]
    comparison = _compare(data, pair)
    best_laps = [item.lap for item in data.entries if item.lap]
    pole = data.entries[0]
    facts = [
        ("Pole", pole.name),
        ("Time", format_lap(pole.time)),
        *weather_facts(dataset),
    ]
    sections = [
        Section(
            "result",
            "Result",
            charts=[
                *_result_charts(data, style),
                *field_charts.attempts_chart(dataset.laps, style, _segment_times(data)),
            ],
            tables=[_result_table(data)],
        ),
        Section(
            "lap",
            "Where the time is",
            charts=[
                *(comparison_charts(comparison, style) if comparison else []),
                *field_charts.best_sector_chart(best_laps, style),
                *field_charts.ideal_chart(
                    [(item.driver, item.time, item.ideal) for item in data.entries if item.time and item.ideal],
                    style,
                    " in the last segment they ran",
                ),
                *field_charts.speed_chart(dataset, best_laps, style),
            ],
            tables=[_sector_table(data)],
        ),
        Section(
            "teams",
            "Teammates",
            charts=field_charts.teammate_chart(
                [
                    (faster.driver, slower.driver, gap, data.name(segment))
                    for gap, segment, faster, slower in _teammate_gaps(data)
                ],
                style,
            ),
            tables=_teammate_tables(data),
        ),
    ]
    return SessionReport(
        title=f"{dataset.metadata.event} {dataset.metadata.season}",
        subtitle="Sprint qualifying" if data.prefix == "SQ" else "Qualifying",
        kind="qualifying",
        facts=facts,
        insights=_insights(data, comparison),
        sections=[section for section in sections if section.charts or section.tables],
        notes=_notes(data, comparison is not None),
    )


def _segment_times(data: QualifyingData) -> list[tuple[str, float, float]]:
    """When each segment ran, from the first lap start to the last lap end."""

    result = []
    for segment in SEGMENTS:
        laps = [
            lap for lap in data.dataset.laps
            if lap.qualifying_segment == segment
            and lap.lap_start_time_seconds is not None
            and lap.lap_end_time_seconds is not None
            and lap.lap_time_seconds
        ]
        if laps:
            result.append(
                (
                    data.name(segment),
                    min(lap.lap_start_time_seconds for lap in laps),
                    max(lap.lap_end_time_seconds for lap in laps),
                )
            )
    return result


def _compare(data: QualifyingData, pair: list[Qualifier]) -> LapComparison | None:
    laps = [item.lap for item in pair if item.lap]
    if len(laps) < 2:
        return None
    laps.sort(key=lambda lap: lap.lap_time_seconds)
    return compare_laps(data.dataset, *laps)


def _insights(data: QualifyingData, comparison: LapComparison | None) -> list[Insight]:
    insights: list[Insight] = []
    pole = data.entries[0]
    if pole.time is None:
        return [Insight("No qualifying lap time was recorded.", "Timing data")]
    second = data.entries[1] if len(data.entries) > 1 else None
    if second and second.segment == pole.segment and second.time:
        text = f"{pole.name} took pole in {format_lap(pole.time)}, {second.time - pole.time:.3f} s ahead of {second.name}."
        basis = f"Best laps in {data.name(pole.segment)}"
        if pole.lap and second.lap:
            gains = [
                (theirs - own, f"sector {index}")
                for index, (own, theirs) in enumerate(
                    zip(sectors(pole.lap), sectors(second.lap), strict=True), start=1
                )
                if own is not None and theirs is not None
            ]
            if len(gains) == 3 and max(gains)[0] > 0:
                gain, where = max(gains)
                text += f" {pole.driver} gained the most in {where} ({gain:.3f} s)."
                basis += " and their sector times"
        insights.append(
            Insight(text, basis, view=View(kind="lap", drivers=[pole.driver, second.driver]))
        )
    else:
        insights.append(
            Insight(f"{pole.name} took pole in {format_lap(pole.time)}.", "Classification")
        )

    if comparison:
        gain = comparison.biggest_gain()
        first, other = comparison.first.driver, comparison.second.driver
        if gain and gain[0] >= 0.02:
            speeds = comparison.top_speeds()
            insights.append(
                Insight(
                    f"{first}'s biggest gain over {other} was {gain[0]:.2f} s around turn {gain[1]}. Top speed was {speeds[0]:.0f} against {speeds[1]:.0f} km/h.",
                    "Telemetry of both fastest laps on a shared distance scale, about four samples per second",
                    view=View(kind="lap", drivers=[first, other]),
                )
            )

    ideal = sorted(
        (item for item in data.entries if item.ideal and item.segment == pole.segment),
        key=lambda item: item.ideal,
    )
    if len(ideal) >= 2:
        best = ideal[0]
        if best.driver != pole.driver and best.time:
            insights.append(
                Insight(
                    f"{best.driver} had the pace for pole: best sectors add up to {format_lap(best.ideal)}, {pole.time - best.ideal:.3f} s under the pole time."
                    if best.ideal < pole.time
                    else f"{best.driver} had the best ideal lap ({format_lap(best.ideal)}) but did not put it together.",
                    f"Sum of best sectors in {data.name(best.segment)}",
                    view=View(kind="chart", chart="gap-to-pole"),
                )
            )
        lost = max(ideal, key=lambda item: item.time - item.ideal)
        if lost.time - lost.ideal >= 0.05 and lost.driver != best.driver:
            insights.append(
                Insight(
                    f"{lost.driver} left the most time on track in {data.name(lost.segment)}: {lost.time - lost.ideal:.3f} s off the ideal lap.",
                    "Best lap against the sum of best sectors",
                    view=View(kind="chart", chart="gap-to-pole"),
                )
            )

    for segment, following in (("Q1", "Q2"), ("Q2", "Q3")):
        cut = _cut(data, segment, following)
        if cut:
            safe, out = cut
            insights.append(
                Insight(
                    f"{out.driver} missed {data.name(following)} by {out.times[segment] - safe.times[segment]:.3f} s to {safe.driver}.",
                    f"Last car through and first car out in {data.name(segment)}",
                    view=View(kind="chart", chart="gap-to-pole"),
                )
            )

    gaps = _teammate_gaps(data)
    if gaps:
        gap, segment, faster, slower = gaps[0]
        insights.append(
            Insight(
                f"The largest teammate gap was at {faster.team}: {faster.driver} beat {slower.driver} by {gap:.3f} s.",
                f"Best laps in {data.name(segment)}, the last segment both drivers ran",
                view=(
                    View(kind="lap", drivers=[faster.driver, slower.driver])
                    if faster.segment == slower.segment
                    else View(kind="chart", chart="gap-to-pole")
                ),
            )
        )
    deleted = _costly_deletions(data)
    if deleted:
        insights.append(
            Insight(
                f"Deleted laps mattered for {join_names(deleted)}: the lost lap was quicker than the one that counted.",
                "Laps deleted by race control",
                view=View(kind="chart", chart="gap-to-pole"),
            )
        )
    return insights


def _cut(
    data: QualifyingData, segment: str, following: str
) -> tuple[Qualifier, Qualifier] | None:
    """Slowest driver to advance and fastest driver eliminated on time."""

    official = next(
        (item for item in data.dataset.qualifying_segments if item.segment == segment),
        None,
    )
    ranked = data.in_segment(segment)
    if official and any(entry.advanced is not None for entry in official.entries):
        through = {entry.driver for entry in official.entries if entry.advanced}
    else:
        through = {item.driver for item in data.in_segment(following)}
    advanced = [item for item in ranked if item.driver in through]
    eliminated = [item for item in ranked if item.driver not in through]
    if not advanced or not eliminated:
        return None
    safe, out = advanced[-1], eliminated[0]
    return (safe, out) if out.times[segment] >= safe.times[segment] else None


def _teammate_gaps(
    data: QualifyingData,
) -> list[tuple[float, str, Qualifier, Qualifier]]:
    teams: dict[str, list[Qualifier]] = defaultdict(list)
    for item in data.entries:
        if item.team:
            teams[item.team].append(item)
    gaps = []
    for pair in teams.values():
        if len(pair) != 2:
            continue
        shared = [name for name in SEGMENTS if all(name in item.times for item in pair)]
        if not shared:
            continue
        segment = shared[-1]
        faster, slower = sorted(pair, key=lambda item: item.times[segment])
        gaps.append(
            (slower.times[segment] - faster.times[segment], segment, faster, slower)
        )
    return sorted(gaps, key=lambda item: -item[0])


def _costly_deletions(data: QualifyingData) -> list[str]:
    return [
        item.driver
        for item in data.entries
        if item.time
        and any(
            lap.is_deleted
            and lap.lap_time_seconds
            and lap.qualifying_segment in {item.segment, None}
            and lap.lap_time_seconds < item.time
            for lap in data.laps.get(item.driver, [])
        )
    ]


def _result_table(data: QualifyingData) -> Table:
    pole = data.entries[0].time
    rows = []
    for item in data.entries:
        gap = item.time - pole if item.time and pole else None
        rows.append(
            [
                item.position,
                item.driver,
                item.team,
                *(format_lap(item.times.get(name)) for name in SEGMENTS),
                "–" if not gap else f"{gap:+.3f}",
                format_lap(item.ideal),
                (item.lap.compound or "–").title() if item.lap else "–",
            ]
        )
    return Table(
        "result",
        "Classification",
        [
            "Pos", "Driver", "Team",
            *(data.name(name) for name in SEGMENTS),
            "To pole", "Ideal lap", "Tyre",
        ],
        rows,
        note="The gap to pole uses each driver's last segment, so track conditions differ between segments. Ideal lap adds the best sectors of that segment.",
    )


def _sector_table(data: QualifyingData) -> Table:
    laps = [(item, sectors(item.lap)) for item in data.entries if item.lap]
    best = [
        min((values[index] for _, values in laps if values[index]), default=None)
        for index in range(3)
    ]
    rows = []
    for item, values in laps:
        cells = [
            "–" if value is None or low is None else ("best" if value == low else f"+{value - low:.3f}")
            for value, low in zip(values, best, strict=True)
        ]
        trap = item.lap.speed_trap_kph
        rows.append([item.driver, *cells, f"{trap:.0f}" if trap else "–"])
    return Table(
        "sectors",
        "Sectors of the best lap",
        ["Driver", "Sector 1", "Sector 2", "Sector 3", "Speed trap"],
        rows,
        note="Gap to the best sector in seconds; speed trap in km/h.",
    )


def _teammate_tables(data: QualifyingData) -> list[Table]:
    gaps = _teammate_gaps(data)
    if not gaps:
        return []
    return [
        Table(
            "teammates",
            "Teammates",
            ["Team", "Quicker", "Slower", "Gap", "In"],
            [
                [faster.team, faster.driver, slower.driver, f"{gap:.3f}", data.name(segment)]
                for gap, segment, faster, slower in gaps
            ],
            note="Compared in the last segment both drivers ran.",
        )
    ]


def _notes(data: QualifyingData, has_traces: bool) -> list[str]:
    deleted = sum(1 for lap in data.dataset.laps if lap.is_deleted)
    notes = [f"{plural(deleted, 'deleted lap')} excluded."] if deleted else []
    if has_traces:
        notes.append(
            "Telemetry distance is integrated from speed. The gap between two laps is exact at the sector lines; between them, a few hundredths are within its error."
        )
    else:
        notes.append("No detailed telemetry was available for the two fastest laps.")
    if rain_share(data.dataset) > 0:
        notes.append("Rain was recorded, so laps set at different times are not directly comparable.")
    return notes


def _result_charts(data: QualifyingData, style: Style) -> list[Chart]:
    pole = data.entries[0]
    charts: list[Chart] = []
    if pole.time:
        charts.append(
            Chart(
                "gap-to-pole",
                "Gap to the fastest lap of each segment",
                "Each driver appears in the last segment they reached, against the best lap of that segment.",
                lambda figure, _: _draw_gaps(figure, data, style),
                (11.0, 7.2),
            )
        )
    return charts


def _draw_gaps(figure: Any, data: QualifyingData, style: Style) -> None:
    axes = figure.add_subplot()
    draw.style_axes(axes, style, grid="x")
    rows = []
    for item in data.entries:
        if item.time is None:
            continue
        fastest = data.in_segment(item.segment)[0].times[item.segment]
        rows.append((item, item.time - fastest))
    draw.ranked_bars(
        axes,
        [(item.driver, gap) for item, gap in rows],
        style,
        label="Seconds behind the best lap of the segment",
    )
    for row in range(1, len(rows)):
        above, below = rows[row - 1][0].segment, rows[row][0].segment
        if above != below:
            axes.axhline(row - 0.5, color=style.theme.faint, linewidth=1, linestyle=(0, (3, 3)))
            axes.annotate(
                f"out in {data.name(below)}", (1, row - 0.5), xycoords=("axes fraction", "data"),
                xytext=(0, -4), textcoords="offset points", ha="right", va="top",
                color=style.theme.muted, fontsize=10,
            )
