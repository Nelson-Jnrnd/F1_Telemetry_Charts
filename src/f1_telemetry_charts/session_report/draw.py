"""Small Matplotlib helpers shared by the report charts."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from functools import lru_cache
from typing import Any

from f1_telemetry_charts.session_report.metrics import format_lap
from f1_telemetry_charts.session_report.models import Chart
from f1_telemetry_charts.session_report.style import (
    COMPOUNDS,
    UNKNOWN_COMPOUND,
    Style,
    text_on,
)


def new_figure(size: tuple[float, float], style: Style) -> Any:
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure

    figure = Figure(figsize=size, facecolor=style.theme.surface, layout="constrained")
    FigureCanvasAgg(figure)
    return figure


def rc_params() -> dict[str, Any]:
    return {"font.family": _font_family(), "font.size": 11.5}


@lru_cache(maxsize=1)
def _font_family() -> str:
    from matplotlib import font_manager

    installed = {font.name for font in font_manager.fontManager.ttflist}
    return next(
        (name for name in ("Inter", "Segoe UI", "Helvetica Neue") if name in installed),
        "DejaVu Sans",
    )


def style_axes(axes: Any, style: Style, *, grid: str = "y") -> None:
    theme = style.theme
    axes.set_facecolor(theme.surface)
    for side in ("top", "right", "left"):
        axes.spines[side].set_visible(False)
    axes.spines["bottom"].set_color(theme.grid)
    axes.tick_params(colors=theme.muted, length=0, labelsize=11)
    axes.xaxis.label.set_color(theme.muted)
    axes.yaxis.label.set_color(theme.muted)
    axes.set_axisbelow(True)
    if grid in ("x", "y", "both"):
        axes.grid(axis=grid, color=theme.grid, linewidth=0.8)


def lap_axis(axis: Any, digits: int = 1) -> None:
    from matplotlib.ticker import FuncFormatter

    axis.set_major_formatter(FuncFormatter(lambda value, _: format_lap(value, digits)))


def end_labels(
    axes: Any,
    labels: Sequence[tuple[float, str, str]],
    *,
    x: float,
    gap: float,
    align: str = "left",
    size: float = 10.5,
    ink: str,
) -> None:
    """Place labels beside line ends and move them apart when they collide.

    ``labels`` holds (y, text, colour). A coloured tick next to neutral text
    keeps the name readable whatever the team colour is.
    """

    ordered = sorted(labels, key=lambda item: item[0])
    if not ordered:
        return
    positions = [item[0] for item in ordered]
    for _ in range(200):
        moved = False
        for index in range(1, len(positions)):
            overlap = gap - (positions[index] - positions[index - 1])
            if overlap > gap * 1e-3:
                positions[index - 1] -= overlap / 2
                positions[index] += overlap / 2
                moved = True
        if not moved:
            break
    sign = 1 if align == "left" else -1
    for position, (_, text, color) in zip(positions, ordered, strict=True):
        axes.annotate(
            "■",
            (x, position),
            xytext=(6 * sign, 0),
            textcoords="offset points",
            color=color,
            ha=align,
            va="center",
            fontsize=size * 0.8,
            annotation_clip=False,
        )
        axes.annotate(
            text,
            (x, position),
            xytext=(17 * sign, 0),
            textcoords="offset points",
            color=ink,
            ha=align,
            va="center",
            fontsize=size,
            annotation_clip=False,
        )


def shade_periods(
    axes: Any, periods: Iterable[tuple[str, int, int]], style: Style
) -> None:
    labels: list[tuple[list[str], int, int]] = []
    for label, start, end in periods:
        axes.axvspan(start - 0.5, end + 0.5, color=style.theme.muted, alpha=0.16, lw=0)
        if labels and start - labels[-1][2] <= 3:
            # Periods that touch share one label, such as VSC/SC.
            names, first, _ = labels[-1]
            labels[-1] = (names if label in names else [*names, label], first, end)
        else:
            labels.append(([label], start, end))
    for names, start, end in labels:
        axes.annotate(
            "/".join(names),
            ((start + end) / 2, 1.0),
            xycoords=("data", "axes fraction"),
            xytext=(0, 3),
            textcoords="offset points",
            ha="center",
            va="bottom",
            color=style.theme.muted,
            fontsize=10,
        )


def compound_color(compound: str | None) -> str:
    return COMPOUNDS.get((compound or "").upper(), UNKNOWN_COMPOUND)


def compound_letter(compound: str | None) -> str:
    name = (compound or "").upper()
    return name[0] if name in COMPOUNDS else "?"


def stint_bars(
    axes: Any,
    rows: Sequence[tuple[str, Sequence[tuple[float, float, str | None]]]],
    style: Style,
) -> None:
    """Draw one row of tyre stints per driver, first driver on top."""

    longest = max((start + length for _, bars in rows for start, length, _ in bars), default=1)
    # About 0.35 inch of bar is needed for its text.
    shortest = 0.35 * longest / (axes.figure.get_figwidth() * 0.85)
    for row, (_, bars) in enumerate(rows):
        for start, length, compound in bars:
            fill = compound_color(compound)
            axes.barh(
                row,
                length,
                left=start,
                height=0.68,
                color=fill,
                edgecolor=style.theme.surface,
                linewidth=2,
            )
            if style.theme.name == "light" and compound == "HARD":
                axes.barh(
                    row,
                    length,
                    left=start,
                    height=0.62,
                    fill=False,
                    edgecolor=style.theme.faint,
                    linewidth=0.8,
                )
            if length >= shortest:
                axes.text(
                    start + length / 2,
                    row,
                    f"{compound_letter(compound)} {length:.0f}",
                    ha="center",
                    va="center",
                    fontsize=9.5,
                    color=text_on(fill),
                )
    axes.set_yticks(range(len(rows)), [driver for driver, _ in rows])
    axes.set_ylim(len(rows) - 0.4, -0.6)
    axes.tick_params(axis="y", labelcolor=style.theme.ink)


def field_axes(figure: Any, names: Sequence[str], style: Style, *, grid: str = "x") -> Any:
    """Axes with one named row per driver, first name on top."""

    axes = figure.add_subplot()
    style_axes(axes, style, grid=grid)
    axes.set_yticks(range(len(names)), names)
    axes.set_ylim(len(names) - 0.4, -0.6)
    axes.tick_params(axis="y", labelcolor=style.theme.ink)
    return axes


def ranked_bars(
    axes: Any,
    rows: Sequence[tuple[str, float]],
    style: Style,
    *,
    label: str,
    write: Callable[[float], str] = lambda value: f"+{value:.3f}" if value else "best",
) -> None:
    """Horizontal bars with the value at each end."""

    for row, (driver, value) in enumerate(rows):
        axes.barh(row, value, height=0.66, color=style.color(driver))
        axes.annotate(
            write(value),
            (value, row),
            xytext=(6, 0),
            textcoords="offset points",
            va="center",
            color=style.theme.ink,
            fontsize=10.5,
        )
    axes.set_yticks(range(len(rows)), [driver for driver, _ in rows])
    axes.set_ylim(len(rows) - 0.4, -0.6)
    axes.set_xlim(0, max((value for _, value in rows), default=0) * 1.12 or 1)
    axes.set_xlabel(label)
    axes.tick_params(axis="y", labelcolor=style.theme.ink)


def difference_cells(
    axes: Any, rows: Sequence[Sequence[float | None]], style: Style, *, limit: float
) -> Any:
    """A grid of differences: blue below zero, red above, grey at zero."""

    from matplotlib.colors import LinearSegmentedColormap
    from numpy import array, ma

    ends = (
        ("#3987E5", "#383B42", "#E66767") if style.theme.name == "dark" else ("#2A78D6", "#ECEDEF", "#E34948")
    )
    values = array([[float("nan") if value is None else value for value in row] for row in rows])
    return axes.pcolormesh(
        [index + 0.5 for index in range(values.shape[1] + 1)],
        [index - 0.42 for index in range(values.shape[0] + 1)],
        ma.masked_invalid(values),
        cmap=LinearSegmentedColormap.from_list("difference", ends),
        vmin=-limit,
        vmax=limit,
    )


def color_scale(figure: Any, axes: Any, image: Any, label: str, style: Style) -> None:
    bar = figure.colorbar(image, ax=axes, orientation="horizontal", aspect=45, pad=0.02, extend="both")
    bar.outline.set_visible(False)
    bar.ax.tick_params(colors=style.theme.muted, length=0, labelsize=10)
    bar.set_label(label, color=style.theme.muted)


def sector_gap_chart(
    chart_id: str,
    title: str,
    caption: str,
    rows: Sequence[tuple[str, Sequence[float]]],
    style: Style,
) -> Chart:
    """Three columns of gaps to the best sector; a stronger colour is a larger gap."""

    best = [min(times[index] for _, times in rows) for index in range(3)]
    gaps = [[times[index] - best[index] for index in range(3)] for _, times in rows]

    def paint(figure: Any, _: Any) -> None:
        from matplotlib.colors import LinearSegmentedColormap, to_hex

        axes = field_axes(figure, [driver for driver, _ in rows], style, grid="none")
        scale = LinearSegmentedColormap.from_list("gap", (style.theme.panel, "#E07B39"))
        # One slow lap must not flatten the colours of everyone else.
        ranked = sorted(value for row in gaps for value in row)
        limit = ranked[int(0.9 * (len(ranked) - 1))] or 1.0
        for row, values in enumerate(gaps):
            for column, value in enumerate(values):
                fill = to_hex(scale(min(value / limit, 1.0)))
                axes.barh(row, 0.96, left=column + 0.02, height=0.9, color=fill)
                first = value < 0.0005
                axes.annotate(
                    "best" if first else f"+{value:.3f}",
                    (column + 0.5, row), ha="center", va="center", fontsize=10.5,
                    fontweight="bold" if first else "normal",
                    color=style.theme.accent if first else (
                        text_on(fill) if value > 0.35 * limit else style.theme.ink
                    ),
                )
        axes.set_xlim(0, 3)
        axes.set_xticks([0.5, 1.5, 2.5], ["Sector 1", "Sector 2", "Sector 3"])
        axes.spines["bottom"].set_visible(False)

    return Chart(chart_id, title, caption, paint, (11.0, 7.2))


def compound_legend(axes: Any, compounds: Iterable[str | None], style: Style, *, above: float = 0.0) -> None:
    from matplotlib.lines import Line2D

    axes.legend(
        handles=[
            Line2D(
                [], [], linestyle="", marker="o", markersize=8, color=compound_color(name),
                markeredgecolor=style.theme.faint, label=(name or "Unknown").title(),
            )
            for name in compounds
        ],
        loc="lower right", bbox_to_anchor=(1, 1.0 + above), ncols=5, frameon=False,
        labelcolor=style.theme.ink, columnspacing=1.0, handletextpad=0.2,
    )


def point_labels(axes: Any, points: Sequence[tuple[float, float, str]], style: Style) -> None:
    """Name points, each on the side where it covers the least."""

    width, height = axes.figure.get_size_inches() * 0.8
    (left, right), (low, high) = axes.get_xlim(), axes.get_ylim()

    def inches(x: float, y: float) -> tuple[float, float]:
        return (x - left) / (right - left) * width, (y - low) / (high - low) * height

    spots = [inches(x, y) for x, y, _ in points]
    # Boxes already used, as (centre x, centre y, half width, half height).
    used = [(x, y, 0.08, 0.08) for x, y in spots]
    choices = [(0.28, 0), (-0.28, 0), (0, 0.17), (0, -0.17), (0.25, 0.14), (-0.25, 0.14), (0.25, -0.14), (-0.25, -0.14)]
    for (x, y, name), (px, py) in zip(points, spots, strict=True):

        def cover(offset: tuple[float, float], px: float = px, py: float = py) -> float:
            cx, cy = px + offset[0], py + offset[1]
            total = 0.0
            for ux, uy, uw, uh in used:
                overlap_x = 0.17 + uw - abs(cx - ux)
                overlap_y = 0.08 + uh - abs(cy - uy)
                if overlap_x > 0 and overlap_y > 0:
                    total += overlap_x * overlap_y
            outside = cx < 0.17 or cx > width - 0.17 or cy < 0.08 or cy > height - 0.08
            return total + outside

        best = min(choices, key=cover)
        used.append((px + best[0], py + best[1], 0.17, 0.08))
        axes.annotate(
            name, (x, y), xytext=(best[0] * 72, best[1] * 72), textcoords="offset points",
            ha="center", va="center", fontsize=10, color=style.theme.ink, zorder=5,
        )
