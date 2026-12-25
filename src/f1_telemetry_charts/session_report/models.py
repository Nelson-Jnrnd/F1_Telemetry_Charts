"""What a session report is made of, independent of how it is drawn."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Literal

# A takeaway is either clear, or it carries the reason why it is not.
Strength = Literal["clear", "close", "few laps"]


@dataclass(frozen=True)
class Insight:
    """One takeaway, with the numbers behind it written next to it."""

    text: str
    basis: str
    strength: Strength = "clear"


@dataclass(frozen=True)
class Table:
    table_id: str
    title: str
    columns: list[str]
    rows: list[list[Any]]
    note: str | None = None


@dataclass(frozen=True)
class Chart:
    """A chart and the function that draws it onto a Matplotlib figure."""

    chart_id: str
    title: str
    caption: str
    draw: Callable[[Any, Any], None]
    size: tuple[float, float] = (11.0, 6.2)


@dataclass(frozen=True)
class Section:
    section_id: str
    title: str
    charts: list[Chart] = field(default_factory=list)
    tables: list[Table] = field(default_factory=list)


@dataclass(frozen=True)
class SessionReport:
    title: str
    subtitle: str
    kind: Literal["race", "qualifying", "practice"]
    facts: list[tuple[str, str]]
    insights: list[Insight]
    sections: list[Section]
    notes: list[str]
