"""Charts shared by qualifying and practice, where the best lap is what counts."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from f1_telemetry_charts.data.models import LapRecord, SessionDataset
from f1_telemetry_charts.session_report import draw
from f1_telemetry_charts.session_report.metrics import (
    Trace,
    lap_trace,
    sectors,
)
from f1_telemetry_charts.session_report.models import Chart
from f1_telemetry_charts.session_report.style import Style

FIELD_SIZE = (11.0, 7.2)
PUSH_LAP_FACTOR = 1.05
FULL_THROTTLE = 98.0


@dataclass(frozen=True)
class CarSpeed:
    driver: str
    top: float
    corners: float


def best_sector_chart(laps: list[LapRecord], style: Style) -> list[Chart]:
    rows = [(lap.driver, list(sectors(lap))) for lap in laps if None not in sectors(lap)]
    if len(rows) < 2:
        return []
    return [
        draw.sector_gap_chart(
            "sector-gaps",
            "Best laps by sector",
            "Sectors of each driver's best lap. Seconds behind the best of them in each sector.",
            rows,
            style,
        )
    ]


def ideal_chart(times: list[tuple[str, float, float]], style: Style, where: str) -> list[Chart]:
    """``times`` holds (driver, best lap, ideal lap)."""

    rows = [(driver, max(best - ideal, 0.0)) for driver, best, ideal in times]
    if len(rows) < 2 or not any(lost > 0.0005 for _, lost in rows):
        return []
    return [
        Chart(
            "ideal-lap",
            "Time left on track",
            f"Best lap against the sum of the driver's best sectors{where}. Zero means the best lap had all three.",
            lambda figure, _: draw.ranked_bars(
                draw.field_axes(figure, [driver for driver, _ in rows], style),
                rows, style, label="Seconds lost against the ideal lap",
                write=lambda value: f"{value:.3f}",
            ),
            FIELD_SIZE,
        )
    ]


def attempts_chart(
    laps: list[LapRecord], style: Style, segments: list[tuple[str, float, float]]
) -> list[Chart]:
    """Quick laps over session time, with the laps that took the top spot named."""

    timed = sorted(
        (
            lap for lap in laps
            if lap.lap_time_seconds and lap.lap_end_time_seconds is not None and not lap.is_deleted
        ),
        key=lambda lap: lap.lap_end_time_seconds,
    )
    if len(timed) < 5:
        return []
    limit = min(lap.lap_time_seconds for lap in timed) * PUSH_LAP_FACTOR
    quick = [lap for lap in timed if lap.lap_time_seconds <= limit]
    zero = min(lap.lap_start_time_seconds or lap.lap_end_time_seconds for lap in timed)
    records: list[LapRecord] = []
    for lap in quick:
        if not records or lap.lap_time_seconds < records[-1].lap_time_seconds:
            records.append(lap)

    def paint(figure: Any, _: Any) -> None:
        axes = figure.add_subplot()
        draw.style_axes(axes, style)

        def minute(value: float) -> float:
            return (value - zero) / 60

        for name, start, end in segments:
            axes.axvspan(minute(start), minute(end), color=style.theme.muted, alpha=0.1, lw=0)
            axes.annotate(
                name, (minute((start + end) / 2), 1.0), xycoords=("data", "axes fraction"),
                xytext=(0, 3), textcoords="offset points", ha="center", color=style.theme.muted, fontsize=10,
            )
        last = minute(quick[-1].lap_end_time_seconds)
        axes.step(
            [*(minute(lap.lap_end_time_seconds) for lap in records), last],
            [*(lap.lap_time_seconds for lap in records), records[-1].lap_time_seconds],
            where="post", color=style.theme.accent, linewidth=1.8,
        )
        for compound in dict.fromkeys(lap.compound for lap in quick):
            points = [lap for lap in quick if lap.compound == compound]
            axes.scatter(
                [minute(lap.lap_end_time_seconds) for lap in points],
                [lap.lap_time_seconds for lap in points],
                s=34, color=draw.compound_color(compound), edgecolor=style.theme.faint, linewidth=0.6, zorder=3,
            )
        axes.margins(x=0.05, y=0.08)
        draw.point_labels(
            axes,
            [(minute(lap.lap_end_time_seconds), lap.lap_time_seconds, lap.driver) for lap in records[-6:]],
            style,
        )
        draw.lap_axis(axes.yaxis)
        axes.set_xlabel("Minutes since the first lap")
        draw.compound_legend(axes, dict.fromkeys(lap.compound for lap in quick), style, above=0.05 if segments else 0.0)

    return [
        Chart(
            "attempts",
            "Every quick lap",
            f"Valid laps within {PUSH_LAP_FACTOR - 1:.0%} of the best, by tyre. The line is the time to beat; the last six laps to beat it are named.",
            paint,
            (11.0, 6.6),
        )
    ]


def teammate_chart(gaps: list[tuple[str, str, float, str]], style: Style) -> list[Chart]:
    """``gaps`` holds (quicker, slower, seconds, segment)."""

    rows = sorted(gaps, key=lambda item: item[2])
    if not rows:
        return []

    def paint(figure: Any, _: Any) -> None:
        names = [f"{first} – {second}" for first, second, _, _ in rows]
        axes = draw.field_axes(figure, names, style)
        for row, (first, _, gap, segment) in enumerate(rows):
            axes.barh(row, gap, height=0.6, color=style.color(first))
            axes.annotate(
                f"{gap:.3f}  {segment}", (gap, row), xytext=(6, 0), textcoords="offset points",
                va="center", color=style.theme.ink, fontsize=10.5,
            )
        axes.set_xlim(0, max(gap for _, _, gap, _ in rows) * 1.25 or 1)
        axes.set_xlabel("Seconds between teammates")

    return [
        Chart(
            "teammates",
            "Teammates",
            "Quicker driver first. Compared in the last segment both drivers ran.",
            paint,
            (11.0, 5.6),
        )
    ]


def speed_chart(dataset: SessionDataset, laps: list[LapRecord], style: Style) -> list[Chart]:
    cars = car_speeds(dataset, laps)
    if len(cars) < 4:
        return []

    def paint(figure: Any, _: Any) -> None:
        axes = figure.add_subplot()
        draw.style_axes(axes, style, grid="both")
        axes.axvline(sorted(car.top for car in cars)[len(cars) // 2], color=style.theme.faint, linewidth=1)
        axes.axhline(sorted(car.corners for car in cars)[len(cars) // 2], color=style.theme.faint, linewidth=1)
        for car in cars:
            axes.plot(car.top, car.corners, "o", markersize=10, color=style.color(car.driver), markeredgecolor=style.theme.surface)
        axes.margins(0.1)
        draw.point_labels(axes, [(car.top, car.corners, car.driver) for car in cars], style)
        axes.set_xlabel("Top speed (km/h)")
        axes.set_ylabel("Average speed in corners (km/h)")

    return [
        Chart(
            "speed-balance",
            "Straights against corners",
            "Best lap of each driver. Corners are the parts where the quickest car is off full throttle. Top right is quick everywhere; the lines are the middle of the field.",
            paint,
            (11.0, 7.0),
        )
    ]


def car_speeds(dataset: SessionDataset, laps: list[LapRecord]) -> list[CarSpeed]:
    wanted = {(lap.driver, lap.lap_number) for lap in laps}
    small = dataset.model_copy(
        update={
            "telemetry": [
                sample for sample in dataset.telemetry
                if (sample.driver, sample.lap_number) in wanted
            ]
        }
    )
    ordered = sorted(laps, key=lambda lap: lap.lap_time_seconds)
    reference: Trace | None = None
    cars: list[CarSpeed] = []
    for lap in ordered:
        trace = lap_trace(small, lap, reference)
        if trace is None:
            continue
        if reference is None:
            if not trace.throttle:
                return []
            reference = trace
        parts = [
            index for index in range(len(reference.distance) - 1)
            if reference.throttle[index] < FULL_THROTTLE
        ]
        metres = sum(reference.distance[index + 1] - reference.distance[index] for index in parts)
        seconds = sum(trace.elapsed[index + 1] - trace.elapsed[index] for index in parts)
        if seconds <= 0:
            return []
        cars.append(CarSpeed(lap.driver, max(trace.speed), metres / seconds * 3.6))
    return cars

