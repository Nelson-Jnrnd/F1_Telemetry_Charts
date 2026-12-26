"""Race charts that look at the whole field: start, stints, sectors, traffic and stops."""

from __future__ import annotations

from statistics import median
from typing import TYPE_CHECKING, Any

from f1_telemetry_charts.session_report import draw
from f1_telemetry_charts.session_report.metrics import (
    MIN_PACE_LAPS,
    sectors,
    split_stints,
)
from f1_telemetry_charts.session_report.models import Chart
from f1_telemetry_charts.session_report.style import Style

if TYPE_CHECKING:
    from f1_telemetry_charts.session_report.race import RaceData

FIELD_SIZE = (11.0, 7.2)
# A car needs this share of the laps of the busiest car to be ranked with it.
RANKED_SHARE = 0.4


def places_chart(race: RaceData, style: Style) -> list[Chart]:
    rows = []
    for item in race.finishers:
        first = next((lap for lap in race.laps.get(item.driver, []) if lap.lap_number == 1), None)
        if item.grid and first and first.position:
            rows.append((item, first.position))
    if len(rows) < 2:
        return []
    return [
        Chart(
            "places",
            "Grid, lap 1 and finish",
            "Hollow: grid. Diamond: end of lap 1. Filled: finish, for classified cars. Cars that started from the pit lane or did not finish lap 1 are left out.",
            lambda figure, _: _draw_places(figure, rows, style),
            FIELD_SIZE,
        )
    ]


def _draw_places(figure: Any, rows: list[tuple[Any, int]], style: Style) -> None:
    axes = draw.field_axes(figure, [item.driver for item, _ in rows], style)
    worst = 1
    for row, (item, first) in enumerate(rows):
        color = style.color(item.driver)
        places = [item.grid, first, *([item.position] if item.finished else [])]
        worst = max(worst, *places)
        axes.plot([min(places), max(places)], [row, row], color=color, linewidth=2, alpha=0.5)
        axes.plot(item.grid, row, "o", markersize=10, markerfacecolor=style.theme.surface, markeredgecolor=color, markeredgewidth=2)
        axes.plot(first, row, "D", markersize=5.5, color=style.theme.ink)
        if item.finished:
            axes.plot(item.position, row, "o", markersize=7, color=color)
    # First place on the right, so a gain moves right.
    axes.set_xlim(worst + 0.7, 0.3)
    axes.set_xticks([1, *range(5, worst + 1, 5)])
    axes.set_xlabel("Position")


def trace_chart(race: RaceData, style: Style) -> list[Chart]:
    """Each car against a car that always laps at the winner's average.

    On neutralised laps the reference takes the winner's own time. Otherwise a
    safety car would hide the pace of every other lap.
    """

    ends = {
        lap.lap_number: lap.lap_end_time_seconds
        for lap in race.laps.get(race.order[0], [])
        if lap.lap_end_time_seconds is not None
    }
    first = next((lap for lap in race.laps.get(race.order[0], []) if lap.lap_number == 1), None)
    if first is None or first.lap_start_time_seconds is None or len(ends) != race.total_laps:
        return []
    ends[0] = first.lap_start_time_seconds
    times = {number: ends[number] - ends[number - 1] for number in range(1, race.total_laps + 1)}
    slowed = {
        number for _, start, end in race.periods for number in range(start, end + 1)
    }
    free = [value for number, value in times.items() if number not in slowed]
    if len(free) < MIN_PACE_LAPS:
        return []
    average = sum(free) / len(free)
    reference = {0: ends[0]}
    for number, value in times.items():
        reference[number] = reference[number - 1] + (value if number in slowed else average)
    lines = {}
    for driver in race.order[:10]:
        points = [
            (lap.lap_number, reference[lap.lap_number] - lap.lap_end_time_seconds)
            for lap in race.laps.get(driver, [])
            if lap.lap_end_time_seconds is not None and lap.lap_number in reference
        ]
        if points:
            lines[driver] = points
    return [
        Chart(
            "race-trace",
            "Race against the winner's average",
            f"Top ten finishers against a car that laps in the winner's average time ({draw.format_lap(average)}). A rising line is quicker than that. Neutralised laps count at the winner's own time.",
            lambda figure, _: _draw_trace(figure, race, lines, style),
            (11.0, 7.0),
        )
    ]


def _draw_trace(
    figure: Any, race: RaceData, lines: dict[str, list[tuple[int, float]]], style: Style
) -> None:
    axes = figure.add_subplot()
    draw.style_axes(axes, style)
    draw.shade_periods(axes, race.periods, style)
    axes.axhline(0, color=style.theme.faint, linewidth=1)
    for driver, points in lines.items():
        axes.plot(*zip(*points, strict=True), color=style.color(driver), linestyle=style.dash(driver), linewidth=2)
    low, high = axes.get_ylim()
    draw.end_labels(
        axes,
        [
            (points[-1][1], driver, style.color(driver))
            for driver, points in lines.items()
            if points[-1][0] >= race.total_laps - 1
        ],
        x=race.total_laps,
        gap=(high - low) / 22,
        ink=style.theme.ink,
    )
    axes.set_ylim(low, high)
    axes.set_xlim(1, race.total_laps)
    axes.xaxis.get_major_locator().set_params(integer=True)
    axes.set_xlabel("Lap")
    axes.set_ylabel("Seconds ahead of the average")


def lap_map_chart(race: RaceData, style: Style) -> list[Chart]:
    """Every clean lap against the field on the same lap."""

    by_lap: dict[int, list[float]] = {}
    for laps in race.clean.values():
        for lap in laps:
            by_lap.setdefault(lap.lap_number, []).append(lap.lap_time_seconds)
    typical = {number: median(times) for number, times in by_lap.items() if len(times) >= 5}
    drivers = [driver for driver in race.order if race.clean.get(driver)]
    if len(typical) < MIN_PACE_LAPS or len(drivers) < 2:
        return []
    rows = []
    for driver in drivers:
        own = {lap.lap_number: lap.lap_time_seconds for lap in race.clean[driver]}
        rows.append(
            [
                own[number] - typical[number] if number in own and number in typical else None
                for number in range(1, race.total_laps + 1)
            ]
        )

    def paint(figure: Any, _: Any) -> None:
        axes = draw.field_axes(figure, drivers, style, grid="none")
        draw.shade_periods(axes, race.periods, style)
        image = draw.difference_cells(axes, rows, style, limit=1.5)
        for row, driver in enumerate(drivers):
            for stop in race.stops:
                if stop.driver == driver:
                    axes.plot(stop.lap, row, "|", color=style.theme.ink, markersize=9, markeredgewidth=1.6)
        axes.set_xlim(0.5, race.total_laps + 0.5)
        axes.xaxis.get_major_locator().set_params(integer=True)
        axes.set_xlabel("Lap")
        draw.color_scale(figure, axes, image, "Seconds slower than the field", style)

    return [
        Chart(
            "lap-map",
            "Every lap against the field",
            "Clean laps against the median of all cars on the same lap. Blue is quicker, red is slower, a bar is a pit stop. Empty cells are laps that do not show pace.",
            paint,
            FIELD_SIZE,
        )
    ]


def stint_chart(race: RaceData, style: Style) -> list[Chart]:
    stints: list[tuple[str, int, str | None, float, int]] = []
    for driver in race.order:
        clean = {lap.lap_number for lap in race.clean.get(driver, [])}
        for index, stint in enumerate(split_stints(race.laps.get(driver, [])), start=1):
            times = [race.corrected(lap) for lap in stint if lap.lap_number in clean]
            if len(times) >= MIN_PACE_LAPS:
                stints.append((driver, index, stint[0].compound, median(times), len(times)))
    if len(stints) < 2:
        return []
    best = min(item[3] for item in stints)
    drivers = list(dict.fromkeys(item[0] for item in stints))

    def paint(figure: Any, _: Any) -> None:
        axes = draw.field_axes(figure, drivers, style)
        for driver, index, compound, pace, _laps in stints:
            fill = draw.compound_color(compound)
            row = drivers.index(driver)
            axes.scatter(pace - best, row, s=190, color=fill, edgecolor=style.theme.faint, linewidth=0.8, zorder=3)
            axes.annotate(
                str(index), (pace - best, row), ha="center", va="center",
                fontsize=9.5, color=draw.text_on(fill), zorder=4,
            )
        axes.set_xlabel("Seconds per lap behind the best stint")
        used = dict.fromkeys(item[2] for item in stints)
        draw.compound_legend(axes, used, style)

    return [
        Chart(
            "stint-pace",
            "Pace of each stint",
            f"Median clean lap, corrected for fuel. The number is the stint, the colour is the tyre. At least {MIN_PACE_LAPS} clean laps.",
            paint,
            FIELD_SIZE,
        )
    ]


def sector_chart(race: RaceData, style: Style) -> list[Chart]:
    """Median sector times on clean laps, with the fuel effect shared by length."""

    most = max((len(laps) for laps in race.clean.values()), default=0)
    paces: list[tuple[str, list[float]]] = []
    for item in race.pace:
        driver = item.overall.driver
        laps = [lap for lap in race.clean[driver] if None not in sectors(lap)]
        if len(laps) < max(MIN_PACE_LAPS, RANKED_SHARE * most):
            continue
        paces.append(
            (
                driver,
                [
                    median(
                        sectors(lap)[index] * race.corrected(lap) / lap.lap_time_seconds
                        for lap in laps
                    )
                    for index in range(3)
                ],
            )
        )
    if len(paces) < 2:
        return []
    return [
        draw.sector_gap_chart(
            "sector-pace",
            "Race pace by sector",
            "Median clean lap, corrected for fuel. Seconds behind the best car in each sector.",
            paces,
            style,
        )
    ]


def traffic_chart(race: RaceData, style: Style) -> list[Chart]:
    rows = sorted(
        ((item.overall.driver, item.traffic_share * 100) for item in race.pace),
        key=lambda item: -item[1],
    )
    if len(rows) < 2:
        return []
    return [
        Chart(
            "traffic",
            "Laps in traffic",
            "Share of clean laps that started less than 2 s behind another car.",
            lambda figure, _: draw.ranked_bars(
                draw.field_axes(figure, [driver for driver, _ in rows], style),
                rows, style, label="% of clean laps", write=lambda value: f"{value:.0f}%",
            ),
            FIELD_SIZE,
        )
    ]


def stop_chart(race: RaceData, style: Style) -> list[Chart]:
    timed = [stop for stop in race.stops if stop.lane_seconds]
    if len(timed) < 2:
        return []
    fastest = {
        driver: min(stop.lane_seconds for stop in timed if stop.driver == driver)
        for driver in dict.fromkeys(stop.driver for stop in timed)
    }
    drivers = sorted(fastest, key=fastest.get)
    green = [stop.lane_seconds for stop in timed if not stop.under]

    def paint(figure: Any, _: Any) -> None:
        from matplotlib.lines import Line2D

        axes = draw.field_axes(figure, drivers, style)
        if green:
            axes.axvline(median(green), color=style.theme.faint, linewidth=1.2, linestyle=(0, (4, 3)))
        for stop in timed:
            color = style.color(stop.driver)
            axes.plot(
                stop.lane_seconds, drivers.index(stop.driver), "o", markersize=8.5,
                markerfacecolor=style.theme.surface if stop.under else color,
                markeredgecolor=color, markeredgewidth=1.8,
            )
        axes.set_xlabel("Seconds in the pit lane")
        if any(stop.under for stop in timed):
            axes.legend(
                handles=[
                    Line2D([], [], linestyle="", marker="o", markersize=8, markeredgecolor=style.theme.muted, markerfacecolor=fill, label=label)
                    for label, fill in (("Green flag", style.theme.muted), ("SC or VSC", style.theme.surface))
                ],
                loc="lower right", bbox_to_anchor=(1, 1.0), ncols=2, frameon=False, labelcolor=style.theme.ink,
            )

    return [
        Chart(
            "pit-lane",
            "Time in the pit lane",
            "Entry to exit for every stop, not the time standing still. The dashed line is the median under green.",
            paint,
            FIELD_SIZE,
        )
    ]


def speed_chart(race: RaceData, style: Style) -> list[Chart]:
    speeds = {
        driver: [lap.speed_trap_kph for lap in laps if lap.speed_trap_kph]
        for driver, laps in race.clean.items()
    }
    rows = sorted(
        ((driver, median(values), max(values)) for driver, values in speeds.items() if len(values) >= MIN_PACE_LAPS),
        key=lambda item: -item[1],
    )
    if len(rows) < 2:
        return []

    def paint(figure: Any, _: Any) -> None:
        axes = draw.field_axes(figure, [driver for driver, _, _ in rows], style)
        for row, (driver, typical, top) in enumerate(rows):
            color = style.color(driver)
            axes.plot([typical, top], [row, row], color=color, linewidth=2, alpha=0.5)
            axes.plot(typical, row, "o", color=color, markersize=8)
            axes.plot(top, row, "|", color=color, markersize=12, markeredgewidth=2.4)
        axes.set_xlabel("Speed trap (km/h)")

    return [
        Chart(
            "top-speed",
            "Top speed",
            "Speed trap on clean laps. Dot: typical lap. Bar: highest, often with a slipstream.",
            paint,
            FIELD_SIZE,
        )
    ]
