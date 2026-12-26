"""Small Matplotlib helpers shared by the report charts."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from functools import lru_cache
from typing import Any

from f1_telemetry_charts.session_report.metrics import format_lap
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


def ranked_bars(
    axes: Any,
    rows: Sequence[tuple[str, float]],
    style: Style,
    *,
    label: str,
    digits: int = 3,
) -> None:
    """Horizontal bars of a gap to the best, with the value at each end."""

    values = [value for _, value in rows]
    for row, (driver, value) in enumerate(rows):
        axes.barh(row, value, height=0.66, color=style.color(driver))
        axes.annotate(
            f"+{value:.{digits}f}" if value else "best",
            (value, row),
            xytext=(6, 0),
            textcoords="offset points",
            va="center",
            color=style.theme.ink,
            fontsize=10.5,
        )
    axes.set_yticks(range(len(rows)), [driver for driver, _ in rows])
    axes.set_ylim(len(rows) - 0.4, -0.6)
    axes.set_xlim(0, max(values, default=0) * 1.12 or 1)
    axes.set_xlabel(label)
    axes.tick_params(axis="y", labelcolor=style.theme.ink)
