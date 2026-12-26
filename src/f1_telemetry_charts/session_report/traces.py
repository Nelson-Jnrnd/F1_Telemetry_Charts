"""Two-lap telemetry comparison used by qualifying and practice reports."""

from __future__ import annotations

from math import cos, radians, sin
from typing import Any

from f1_telemetry_charts.data.models import LapRecord, SessionDataset
from f1_telemetry_charts.session_report import draw
from f1_telemetry_charts.session_report.metrics import Trace, lap_trace
from f1_telemetry_charts.session_report.models import Chart
from f1_telemetry_charts.session_report.style import Style

MINI_SECTORS = 24


class LapComparison:
    """The fastest of two laps against the other one."""

    def __init__(
        self,
        first: Trace,
        second: Trace,
        corners: list[tuple[str, float]],
        rotation: float = 0.0,
    ):
        self.first = first
        self.second = second
        self.corners = corners
        self.rotation = rotation
        # Positive when the second driver is behind at this point of the lap.
        self.delta = [
            other - own for own, other in zip(first.elapsed, second.elapsed, strict=True)
        ]

    def biggest_gain(self) -> tuple[float, str] | None:
        """Largest time gained by the first driver, and where it happened."""

        size = len(self.delta) // MINI_SECTORS
        if size < 2 or not self.corners:
            return None
        gains = [
            (self.delta[(index + 1) * size - 1] - self.delta[index * size], index)
            for index in range(MINI_SECTORS)
        ]
        gain, index = max(gains)
        middle = self.first.distance[index * size + size // 2]
        corner = min(self.corners, key=lambda item: abs(item[1] - middle))
        return gain, corner[0]

    def top_speeds(self) -> tuple[float, float]:
        return max(self.first.speed), max(self.second.speed)


def compare_laps(
    dataset: SessionDataset, first: LapRecord, second: LapRecord
) -> LapComparison | None:
    own = lap_trace(dataset, first)
    if own is None:
        return None
    other = lap_trace(dataset, second, own)
    if other is None:
        return None
    corners = [
        (corner.label, corner.distance_m)
        for corner in (dataset.circuit_info.corners if dataset.circuit_info else [])
        if corner.distance_m is not None
    ]
    rotation = dataset.circuit_info.rotation_degrees if dataset.circuit_info else None
    return LapComparison(own, other, corners, rotation or 0.0)


def comparison_charts(comparison: LapComparison, style: Style) -> list[Chart]:
    names = f"{comparison.first.driver} and {comparison.second.driver}"
    charts = [
        Chart(
            "speed-trace",
            f"Fastest laps: {names}",
            f"Top: speed. Bottom: time {comparison.second.driver} loses to {comparison.first.driver} along the lap; a rising line means {comparison.first.driver} is gaining.",
            lambda figure, _: _draw_traces(figure, comparison, style),
            (11.0, 6.8),
        )
    ]
    if all(trace.throttle and trace.gear for trace in (comparison.first, comparison.second)):
        charts.append(
            Chart(
                "pedals",
                f"Pedals and gears: {names}",
                "Throttle, brake and gear along the lap. The brake signal is only on or off.",
                lambda figure, _: _draw_pedals(figure, comparison, style),
                (11.0, 6.8),
            )
        )
    if comparison.first.x and comparison.first.y:
        charts.append(
            Chart(
                "track-map",
                f"Who is faster where: {names}",
                f"The lap is cut into {MINI_SECTORS} equal parts, coloured by the faster driver.",
                lambda figure, _: _draw_map(figure, comparison, style),
                (11.0, 6.8),
            )
        )
    return charts


def _pair_colors(comparison: LapComparison, style: Style) -> tuple[str, str]:
    first = style.color(comparison.first.driver)
    second = style.color(comparison.second.driver)
    # Teammates share a colour, so the second car switches to the text colour.
    return first, style.theme.ink if first == second else second


def _draw_traces(figure: Any, comparison: LapComparison, style: Style) -> None:
    top, bottom = figure.subplots(
        2, 1, sharex=True, gridspec_kw={"height_ratios": [3, 1.3]}
    )
    first, second = comparison.first, comparison.second
    colors = _pair_colors(comparison, style)
    for axes in (top, bottom):
        draw.style_axes(axes, style)
        for _, distance in comparison.corners:
            axes.axvline(distance, color=style.theme.grid, linewidth=0.8, zorder=0)
    for trace, color, dash in ((first, colors[0], "-"), (second, colors[1], (0, (4, 1.6)))):
        top.plot(trace.distance, trace.speed, color=color, linestyle=dash, linewidth=1.8, label=trace.driver)
    for label, distance in comparison.corners:
        top.annotate(
            label, (distance, 1.0), xycoords=("data", "axes fraction"), xytext=(0, 3),
            textcoords="offset points", ha="center", color=style.theme.muted, fontsize=9,
        )
    top.set_ylabel("Speed (km/h)")
    top.legend(
        loc="lower right", bbox_to_anchor=(1, 1.05), ncols=2, frameon=False,
        labelcolor=style.theme.ink,
    )
    bottom.axhline(0, color=style.theme.faint, linewidth=1)
    bottom.plot(first.distance, comparison.delta, color=style.theme.ink, linewidth=1.8)
    bottom.set_ylabel(f"{second.driver} gap (s)")
    bottom.set_xlabel("Distance (m)")
    bottom.set_xlim(0, first.distance[-1])


def _draw_pedals(figure: Any, comparison: LapComparison, style: Style) -> None:
    throttle, brake, gear = figure.subplots(
        3, 1, sharex=True, gridspec_kw={"height_ratios": [2, 0.8, 2]}
    )
    traces = (comparison.first, comparison.second)
    colors = _pair_colors(comparison, style)
    for axes in (throttle, brake, gear):
        draw.style_axes(axes, style, grid="none" if axes is brake else "y")
        for _, distance in comparison.corners:
            axes.axvline(distance, color=style.theme.grid, linewidth=0.8, zorder=0)
    for row, (trace, color, dash) in enumerate(zip(traces, colors, ("-", (0, (4, 1.6))), strict=True)):
        throttle.plot(trace.distance, trace.throttle, color=color, linestyle=dash, linewidth=1.6, label=trace.driver)
        gear.step(trace.distance, trace.gear, where="mid", color=color, linestyle=dash, linewidth=1.6)
        if trace.brake:
            brake.fill_between(
                trace.distance, row - 0.38, row + 0.38,
                where=[value > 0.5 for value in trace.brake], color=color, linewidth=0, step="mid",
            )
    for label, distance in comparison.corners:
        throttle.annotate(
            label, (distance, 1.0), xycoords=("data", "axes fraction"), xytext=(0, 3),
            textcoords="offset points", ha="center", color=style.theme.muted, fontsize=9,
        )
    throttle.set_ylabel("Throttle (%)")
    throttle.legend(
        loc="lower right", bbox_to_anchor=(1, 1.08), ncols=2, frameon=False,
        labelcolor=style.theme.ink,
    )
    brake.set_yticks([0, 1], [trace.driver for trace in traces])
    brake.set_ylim(1.6, -0.6)
    brake.set_ylabel("Brake")
    gear.set_ylabel("Gear")
    gear.yaxis.get_major_locator().set_params(integer=True)
    gear.set_xlabel("Distance (m)")
    gear.set_xlim(0, comparison.first.distance[-1])


def _rotate(
    x: list[float], y: list[float], degrees: float
) -> tuple[list[float], list[float]]:
    """Turn the circuit the way it is usually drawn."""

    angle = radians(degrees)
    return (
        [a * cos(angle) - b * sin(angle) for a, b in zip(x, y, strict=True)],
        [a * sin(angle) + b * cos(angle) for a, b in zip(x, y, strict=True)],
    )


def _draw_map(figure: Any, comparison: LapComparison, style: Style) -> None:
    from matplotlib.lines import Line2D

    axes = figure.add_subplot()
    axes.set_facecolor(style.theme.surface)
    axes.set_aspect("equal")
    axes.axis("off")
    first, second = comparison.first, comparison.second
    colors = _pair_colors(comparison, style)
    xs, ys = _rotate(first.x, first.y, comparison.rotation)
    points = len(first.distance)
    size = points / MINI_SECTORS
    wins = 0
    for index in range(MINI_SECTORS):
        start, stop = round(index * size), min(round((index + 1) * size), points - 1)
        gained = comparison.delta[stop] - comparison.delta[start]
        wins += gained >= 0
        axes.plot(
            xs[start : stop + 1],
            ys[start : stop + 1],
            color=colors[0] if gained >= 0 else colors[1],
            linewidth=7,
            solid_capstyle="butt",
        )
    for label, distance in comparison.corners:
        index = min(range(points), key=lambda item: abs(first.distance[item] - distance))
        axes.annotate(
            label, (xs[index], ys[index]), ha="center", va="center",
            fontsize=8.5, color=style.theme.ink,
            bbox={"boxstyle": "circle,pad=0.25", "fc": style.theme.panel, "ec": "none"},
        )
    axes.legend(
        handles=[
            Line2D([], [], color=color, linewidth=6, label=f"{trace.driver}: {count} of {MINI_SECTORS}")
            for color, trace, count in (
                (colors[0], first, wins),
                (colors[1], second, MINI_SECTORS - wins),
            )
        ],
        loc="best",
        frameon=False,
        labelcolor=style.theme.ink,
    )
