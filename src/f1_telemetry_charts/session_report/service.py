"""Build a complete session report and write it to a folder."""

from __future__ import annotations

import csv
import json
import re
import shutil
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from tempfile import mkdtemp

from f1_telemetry_charts.data.events import normalize_session_type
from f1_telemetry_charts.data.models import SessionDataset
from f1_telemetry_charts.session_report import draw, page, practice, qualifying, race
from f1_telemetry_charts.session_report.models import SessionReport
from f1_telemetry_charts.session_report.style import THEMES, Style, build_style

BUILDERS: dict[str, Callable[[SessionDataset, Style, list[str]], SessionReport]] = {
    "race": race.build,
    "sprint": race.build,
    "qualifying": qualifying.build,
    "sprint_qualifying": qualifying.build,
    "practice": practice.build,
}
REPORT_FILE = "report.json"
CHART_DPI = 160


class ReportError(ValueError):
    """The session cannot be turned into a report."""


@dataclass(frozen=True)
class WrittenReport:
    path: Path
    summary: dict

    @property
    def html(self) -> Path:
        return self.path / "report.html"


def report_id(dataset: SessionDataset) -> str:
    meta = dataset.metadata
    text = f"{meta.season}-{meta.event}-{meta.session}".lower()
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")


def build_report(
    dataset: SessionDataset, *, focus: list[str] | None = None, theme: str = "dark"
) -> tuple[SessionReport, Style]:
    if theme not in THEMES:
        raise ReportError(f"Unknown theme: {theme}. Use one of {', '.join(THEMES)}.")
    kind = normalize_session_type(dataset.metadata.session)
    builder = BUILDERS.get(kind)
    if builder is None:
        raise ReportError(f"No report exists for this session: {dataset.metadata.session}.")
    if not dataset.laps:
        raise ReportError("The timing source has no laps for this session yet.")
    requested = [code.strip().upper() for code in focus or [] if code.strip()]
    known = {lap.driver for lap in dataset.laps}
    unknown = [code for code in requested if code not in known]
    if unknown:
        raise ReportError(
            f"Not in this session: {', '.join(unknown)}. Drivers: {', '.join(sorted(known))}."
        )
    style = build_style(dataset, THEMES[theme])
    try:
        return builder(dataset, style, requested), style
    except ReportError:
        raise
    except ValueError as exc:
        raise ReportError(str(exc)) from exc


def write_report(
    dataset: SessionDataset,
    output_dir: Path | str,
    *,
    focus: list[str] | None = None,
    theme: str = "dark",
    progress: Callable[[str], None] = lambda message: None,
) -> WrittenReport:
    """Write ``report.html``, ``report.md``, PNG charts and CSV tables.

    The folder is built next to its final place and swapped in at the end, so a
    failure never leaves a half-written report behind.
    """

    progress("Analysing laps")
    report, style = build_report(dataset, focus=focus, theme=theme)
    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)
    target = root / report_id(dataset)
    if target.exists() and not (target / REPORT_FILE).is_file():
        raise ReportError(f"{target} exists and is not a report. Nothing was overwritten.")
    draft = Path(mkdtemp(prefix=".report-", dir=root))
    try:
        images = _draw_charts(report, style, draft / "charts", progress)
        _write_tables(report, draft / "data")
        progress("Writing the report")
        (draft / "report.html").write_text(
            page.render_html(report, images, style.theme), encoding="utf-8"
        )
        (draft / "report.md").write_text(
            page.render_markdown(
                report, {key: f"charts/{path.name}" for key, path in images.items()}
            ),
            encoding="utf-8",
        )
        summary = _summary(report, dataset, images, target.name, theme, focus or [])
        (draft / REPORT_FILE).write_text(
            json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        if target.exists():
            shutil.rmtree(target)
        draft.chmod(0o755)
        draft.rename(target)
    except BaseException:
        shutil.rmtree(draft, ignore_errors=True)
        raise
    return WrittenReport(target, summary)


def list_reports(output_dir: Path | str) -> list[dict]:
    """Summaries of the reports in a folder, newest first."""

    summaries = []
    for path in Path(output_dir).glob(f"[!.]*/{REPORT_FILE}"):
        try:
            summaries.append(json.loads(path.read_text(encoding="utf-8")))
        except (OSError, json.JSONDecodeError):
            continue
    return sorted(summaries, key=lambda item: item.get("created_at", ""), reverse=True)


def _draw_charts(
    report: SessionReport,
    style: Style,
    directory: Path,
    progress: Callable[[str], None],
) -> dict[str, Path]:
    from matplotlib import rc_context

    directory.mkdir(parents=True)
    charts = [chart for section in report.sections for chart in section.charts]
    images: dict[str, Path] = {}
    with rc_context(draw.rc_params()):
        for index, chart in enumerate(charts, start=1):
            progress(f"Drawing chart {index} of {len(charts)}")
            figure = draw.new_figure(chart.size, style)
            figure.suptitle(
                f"{chart.title}\n",
                x=0.012,
                ha="left",
                fontsize=16,
                fontweight="semibold",
                color=style.theme.ink,
            )
            figure.text(
                0.012,
                1 - 0.52 / chart.size[1],
                f"{report.title} · {report.subtitle}",
                va="center",
                fontsize=11,
                color=style.theme.muted,
            )
            chart.draw(figure, style)
            path = directory / f"{index:02d}-{chart.chart_id}.png"
            figure.savefig(path, dpi=CHART_DPI, facecolor=style.theme.surface)
            images[chart.chart_id] = path
    return images


def _write_tables(report: SessionReport, directory: Path) -> None:
    directory.mkdir(parents=True)
    for section in report.sections:
        for table in section.tables:
            with (directory / f"{table.table_id}.csv").open(
                "w", newline="", encoding="utf-8-sig"
            ) as stream:
                writer = csv.writer(stream)
                writer.writerow(table.columns)
                writer.writerows(table.rows)


def _summary(
    report: SessionReport,
    dataset: SessionDataset,
    images: dict[str, Path],
    name: str,
    theme: str,
    focus: list[str],
) -> dict:
    return {
        "report_id": name,
        "title": report.title,
        "session": report.subtitle,
        "kind": report.kind,
        "query": {
            "season": dataset.metadata.season,
            "event": dataset.metadata.event,
            "session": dataset.metadata.session,
        },
        "focus": focus,
        "theme": theme,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "facts": dict(report.facts),
        "insights": [
            {"text": item.text, "basis": item.basis, "strength": item.strength}
            for item in report.insights
        ],
        "charts": [
            {
                "id": chart.chart_id,
                "title": chart.title,
                "path": f"charts/{images[chart.chart_id].name}",
            }
            for section in report.sections
            for chart in section.charts
        ],
        "notes": report.notes,
    }
