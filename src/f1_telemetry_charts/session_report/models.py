"""What a session report is made of, independent of how it is drawn."""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

# A comparison is either clear, or it carries the reason why it is not.
Strength = Literal["clear", "close", "few laps"]


class ReportError(ValueError):
    """The request cannot be answered from this session."""


class View(BaseModel):
    """What the analyst looks at: a question, some drivers and a range."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    kind: Literal["pace", "gap", "runs", "lap", "chart"]
    drivers: list[str] = Field(default_factory=list, max_length=8)
    start: float | None = Field(default=None, allow_inf_nan=False)
    end: float | None = Field(default=None, allow_inf_nan=False)
    tyre: str | None = None
    chart: str | None = None

    def key(self) -> str:
        """Short name for the files that belong to this view."""

        return hashlib.sha256(self.model_dump_json().encode()).hexdigest()[:10]


class Source(BaseModel):
    """Where an added file comes from."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    own: bool = False
    author: str = Field(default="", max_length=200)
    link: str | None = Field(default=None, max_length=1000)


class Media(BaseModel):
    """An image or a video under a takeaway. The files live in ``media/``."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    file: str = Field(pattern=r"^[0-9a-f]{12}\.(mp4|jpg)$")
    source: Source
    # The part of the original video that was kept, in seconds.
    start: float | None = Field(default=None, allow_inf_nan=False)
    end: float | None = Field(default=None, allow_inf_nan=False)

    @property
    def is_video(self) -> bool:
        return self.file.endswith(".mp4")


class TakeawayDraft(BaseModel):
    """A conclusion written by the analyst about a view."""

    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=1000)
    view: View
    media: Media | None = None


@dataclass(frozen=True)
class Takeaway:
    text: str
    view: View
    basis: str
    strength: Strength = "clear"
    chart: Chart | None = None
    media: Media | None = None


@dataclass(frozen=True)
class Insight:
    """An automatic observation. It suggests where to look, nothing more."""

    text: str
    basis: str
    strength: Strength = "clear"
    view: View | None = None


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
    takeaways: list[Takeaway] = field(default_factory=list)
