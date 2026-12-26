"""Build a complete session report and write it to a folder."""

from __future__ import annotations

import csv
import json
import re
import shutil
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from pathlib import Path
from tempfile import mkdtemp

from f1_telemetry_charts.data.events import normalize_session_type
from f1_telemetry_charts.data.models import SessionDataset
from f1_telemetry_charts.session_report import (
    draw,
    media,
    page,
    practice,
    qualifying,
    race,
)
from f1_telemetry_charts.session_report.explore import Explorer
from f1_telemetry_charts.session_report.models import (
    Chart,
    ReportError,
    SessionReport,
    Takeaway,
    TakeawayDraft,
)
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
PHONE_WIDTH = 5.4
PHONE_DPI = 200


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
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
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
    failure never leaves a half-written report behind. Takeaways written for an
    earlier version of the report are kept.
    """

    progress("Analysing laps")
    report, style = build_report(dataset, focus=focus, theme=theme)
    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)
    target = root / report_id(dataset)
    if target.exists() and not (target / REPORT_FILE).is_file():
        raise ReportError(f"{target} exists and is not a report. Nothing was overwritten.")
    if target.exists():
        kept = _saved_drafts(_read_summary(target))
        explorer = Explorer(dataset, report)
        report = replace(report, takeaways=[_kept_takeaway(explorer, item) for item in kept])
    charts = [chart for section in report.sections for chart in section.charts]
    draft = Path(mkdtemp(prefix=".report-", dir=root))
    try:
        images = _draw_charts(
            [*charts, *_takeaway_charts(report, charts)], report, style, draft / "charts", progress
        )
        _write_tables(report, draft / "data")
        report = _keep_media(report, draft / "media", target / "media")
        progress("Writing the report")
        summary = _summary(report, dataset, images, target.name, theme, focus or [])
        _write_pages(report, images, style, draft, summary)
        _swap(draft, target)
    except BaseException:
        shutil.rmtree(draft, ignore_errors=True)
        raise
    return WrittenReport(target, summary)


def save_takeaways(
    explorer: Explorer, folder: Path, drafts: list[TakeawayDraft]
) -> dict:
    """Replace the takeaways of a written report and return its new summary.

    Only the charts of new takeaways are drawn, so this takes about a second.
    """

    summary = _read_summary(folder)
    takeaways = [_takeaway(explorer, item) for item in drafts]
    report = replace(explorer.report, takeaways=takeaways)
    style = build_style(explorer.dataset, THEMES[summary["theme"]])
    draft = Path(mkdtemp(prefix=".report-", dir=folder.parent))
    try:
        shutil.copytree(folder, draft, dirs_exist_ok=True)
        media.collect(
            [item.media for item in takeaways if item.media],
            draft / "media",
            folder.parent / media.UPLOADS,
        )
        images = {item["id"]: draft / item["path"] for item in summary["charts"]}
        wanted = _takeaway_charts(report, [])
        ready = {path.stem: path for path in (draft / "charts").glob("takeaway-*.png")}
        names = {chart.chart_id for chart in wanted}
        for name, path in ready.items():
            if name not in names:
                path.unlink()
                page.phone_version(path).unlink(missing_ok=True)
        images |= {name: path for name, path in ready.items() if name in names}
        missing = [chart for chart in wanted if chart.chart_id not in images]
        images |= _draw_charts(missing, report, style, draft / "charts")
        summary = {
            **summary,
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "takeaways": _takeaway_summaries(report),
        }
        _write_pages(report, images, style, draft, summary)
        _swap(draft, folder)
    except BaseException:
        shutil.rmtree(draft, ignore_errors=True)
        raise
    return summary


def _takeaway(explorer: Explorer, draft: TakeawayDraft) -> Takeaway:
    text = draft.text.strip()
    if not text:
        raise ReportError("Write the takeaway first.")
    if draft.media:
        media.check_source(draft.media.source)
    answer = explorer.answer(draft.view)
    basis = answer.basis.rstrip(".")
    if answer.cautions:
        basis += f". Keep in mind: {'; '.join(answer.cautions)}"
    return Takeaway(
        text, answer.view, basis, answer.strength, explorer.chart_for(answer), draft.media
    )


def _kept_takeaway(explorer: Explorer, draft: TakeawayDraft) -> Takeaway:
    """The words belong to the analyst, so they stay even when the data changed."""

    try:
        return _takeaway(explorer, draft)
    except ReportError as exc:
        return Takeaway(draft.text, draft.view, f"No chart: {exc}", media=draft.media)


def _keep_media(report: SessionReport, directory: Path, earlier: Path) -> SessionReport:
    """Carry the media of the earlier report over. A lost file must not lose the words."""

    takeaways = [
        replace(item, media=None)
        if item.media and not (earlier / item.media.file).is_file()
        else item
        for item in report.takeaways
    ]
    media.collect([item.media for item in takeaways if item.media], directory, earlier)
    return replace(report, takeaways=takeaways)


def _saved_drafts(summary: dict) -> list[TakeawayDraft]:
    return [
        TakeawayDraft(text=item["text"], view=item["view"], media=item.get("media"))
        for item in summary.get("takeaways", [])
    ]


def _takeaway_charts(report: SessionReport, existing: list[Chart]) -> list[Chart]:
    known = {chart.chart_id for chart in existing}
    charts = {
        item.chart.chart_id: item.chart
        for item in report.takeaways
        if item.chart and item.view.kind != "chart"
    }
    return [chart for key, chart in charts.items() if key not in known]


def _takeaway_summaries(report: SessionReport) -> list[dict]:
    return [
        {
            "text": item.text,
            "view": item.view.model_dump(),
            "basis": item.basis,
            "strength": item.strength,
            "media": item.media.model_dump() if item.media else None,
        }
        for item in report.takeaways
    ]


def _read_summary(folder: Path) -> dict:
    try:
        return json.loads((folder / REPORT_FILE).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        # Going on would lose the takeaways, so stop and leave the folder alone.
        raise ReportError(f"{folder / REPORT_FILE} cannot be read: {exc}") from exc


def _write_pages(
    report: SessionReport, images: dict[str, Path], style: Style, folder: Path, summary: dict
) -> None:
    (folder / "report.html").write_text(
        page.render_html(report, images, style.theme, folder / "media"), encoding="utf-8"
    )
    (folder / "report.md").write_text(
        page.render_markdown(
            report, {key: f"charts/{path.name}" for key, path in images.items()}
        ),
        encoding="utf-8",
    )
    (folder / REPORT_FILE).write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )


def _swap(draft: Path, target: Path) -> None:
    draft.chmod(0o755)
    if target.exists():
        # Move the old report aside first, so its takeaways survive a failed swap.
        old = Path(mkdtemp(prefix=".old-", dir=target.parent))
        target.rename(old / target.name)
        try:
            draft.rename(target)
        except OSError:
            (old / target.name).rename(target)
            raise
        finally:
            shutil.rmtree(old, ignore_errors=True)
    else:
        draft.rename(target)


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
    charts: list[Chart],
    report: SessionReport,
    style: Style,
    directory: Path,
    progress: Callable[[str], None] = lambda message: None,
) -> dict[str, Path]:
    from matplotlib import rc_context

    (directory / "phone").mkdir(parents=True, exist_ok=True)
    images: dict[str, Path] = {}
    with rc_context(draw.rc_params()):
        for index, chart in enumerate(charts, start=1):
            progress(f"Drawing chart {index} of {len(charts)}")
            name = chart.chart_id
            if not name.startswith("takeaway-"):
                name = f"{index:02d}-{name}"
            path = directory / f"{name}.png"
            _draw_chart(chart, chart.size, CHART_DPI, report, style, path)
            # A wide chart shrinks to unreadable text on a phone, so draw it narrow too.
            narrow = (PHONE_WIDTH, chart.size[1] * 0.85)
            _draw_chart(chart, narrow, PHONE_DPI, report, style, page.phone_version(path))
            images[chart.chart_id] = path
    return images


def _draw_chart(
    chart: Chart,
    size: tuple[float, float],
    dpi: int,
    report: SessionReport,
    style: Style,
    path: Path,
) -> None:
    figure = draw.new_figure(size, style)
    figure.suptitle(
        f"{chart.title}\n",
        x=0.012,
        ha="left",
        fontsize=16 if size == chart.size else 14,
        fontweight="semibold",
        color=style.theme.ink,
    )
    figure.text(
        0.012,
        1 - 0.52 / size[1],
        f"{report.title} · {report.subtitle}",
        va="center",
        fontsize=11,
        color=style.theme.muted,
    )
    chart.draw(figure, style)
    figure.savefig(path, dpi=dpi, facecolor=style.theme.surface)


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
        "takeaways": _takeaway_summaries(report),
        "leads": [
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
