"""Write a report as one self-contained HTML page and as Markdown."""

from __future__ import annotations

import base64
import re
from html import escape
from pathlib import Path

from f1_telemetry_charts.session_report.models import (
    Media,
    SessionReport,
    Table,
    Takeaway,
)
from f1_telemetry_charts.session_report.style import Theme

STRENGTH_LABELS = {"close": "Too close to call", "few laps": "Few laps"}
LONG_TABLE_ROWS = 24  # more than one row per driver
TEXT_COLUMNS = {
    "Driver", "Team", "Tyre", "Tyres", "Status", "Quicker", "Slower", "Reading",
}


def render_html(
    report: SessionReport, charts: dict[str, Path], theme: Theme, media: Path | None = None
) -> str:
    title = escape(f"{report.title} – {report.subtitle}")
    navigation = "".join(
        f'<a href="#{section.section_id}">{escape(section.title)}</a>'
        for section in report.sections
    )
    facts = "".join(
        f"<div><dt>{escape(label)}</dt><dd>{escape(value)}</dd></div>"
        for label, value in report.facts
    )
    takeaways = "".join(_takeaway_html(item, charts, media) for item in report.takeaways)
    if takeaways:
        navigation = f'<a href="#takeaways">Takeaways</a>{navigation}'
        takeaways = f'<section id="takeaways"><h2>Takeaways</h2>{takeaways}</section>'
    sections = []
    for section in report.sections:
        figures = "".join(
            _figure_html(chart.chart_id, chart.title, chart.caption, charts[chart.chart_id])
            for chart in section.charts
            if chart.chart_id in charts
        )
        tables = "".join(_table_html(table) for table in section.tables)
        sections.append(
            f'<section id="{section.section_id}"><h2>{escape(section.title)}</h2>{figures}{tables}</section>'
        )
    notes = "".join(f"<li>{escape(note)}</li>" for note in report.notes)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>{_css(theme)}</style>
</head>
<body>
<header>
<p class="session">{escape(report.subtitle)}</p>
<h1>{escape(report.title)}</h1>
<dl class="facts">{facts}</dl>
</header>
<nav aria-label="Sections">{navigation}<a href="#method">Method</a></nav>
<main>
{takeaways}
{"".join(sections)}
<section id="method"><h2>Method</h2><ul class="notes">{notes}</ul></section>
</main>
<dialog id="zoom" aria-label="Enlarged chart"><button type="button" autofocus>Close</button><div><img alt=""></div></dialog>
<script>
const zoom = document.getElementById("zoom");
document.querySelectorAll("figure button").forEach((button) => {{
  button.addEventListener("click", () => {{
    const source = button.querySelector("img");
    const image = zoom.querySelector("img");
    image.src = source.src;
    image.alt = source.alt;
    zoom.showModal();
  }});
}});
window.addEventListener("beforeprint", () => {{
  document.querySelectorAll("details").forEach((table) => {{ table.open = true; }});
}});
zoom.addEventListener("click", (event) => {{ if (event.target.tagName !== "IMG") zoom.close(); }});
</script>
</body>
</html>
"""


def render_markdown(report: SessionReport, charts: dict[str, str]) -> str:
    lines = [f"# {report.title} – {report.subtitle}", ""]
    lines += [f"- **{label}:** {value}" for label, value in report.facts]
    if report.takeaways:
        lines += ["", "## Takeaways"]
    for item in report.takeaways:
        label = STRENGTH_LABELS.get(item.strength)
        reading = f" **{label}.**" if label else ""
        lines += ["", f"{item.text}{reading}", "", f"_{item.basis.rstrip('.')}._"]
        if item.media:
            lines += ["", *_media_markdown(item.media)]
        if item.chart and item.chart.chart_id in charts:
            lines += ["", f"![{item.chart.title}]({charts[item.chart.chart_id]})"]
    for section in report.sections:
        lines += ["", f"## {section.title}"]
        for chart in section.charts:
            if chart.chart_id in charts:
                lines += [
                    "",
                    f"![{chart.title}]({charts[chart.chart_id]})",
                    "",
                    f"_{chart.title}. {chart.caption}_",
                ]
        for table in section.tables:
            lines += ["", f"### {table.title}", "", _markdown_row(table.columns)]
            lines.append(_markdown_row(["---"] * len(table.columns)))
            lines += [_markdown_row(row) for row in table.rows]
            if table.note:
                lines += ["", f"_{table.note}_"]
    lines += ["", "## Method", ""]
    lines += [f"- {note}" for note in report.notes]
    return "\n".join(lines) + "\n"


def _markdown_row(cells: list) -> str:
    return "| " + " | ".join(str(cell).replace("|", "\\|") for cell in cells) + " |"


def _media_markdown(item: Media) -> list[str]:
    name, link = _source_text(item)
    # Text from elsewhere must not become markup.
    name = re.sub(r"([\\`*_\[\]<>()#!|])", r"\\\1", name)
    lines = [f"![Added media](media/{Path(item.file).stem}.jpg)", ""]
    if item.is_video:
        lines += [f"[Play the video](media/{item.file})", ""]
    return [*lines, f"Source: {name}{f' (<{link}>)' if link else ''}"]


def _source_text(item: Media) -> tuple[str, str | None]:
    source = item.source
    return ("My own", None) if source.own else (source.author.strip(), source.link)


def _media_html(item: Media, text: str, directory: Path) -> str:
    picture = _data_uri(directory / f"{Path(item.file).stem}.jpg", "image/jpeg")
    if item.is_video:
        video = _data_uri(directory / item.file, "video/mp4")
        shown = (
            f'<video controls playsinline preload="metadata" poster="{picture}" src="{video}" '
            f'aria-label="Video: {escape(text)}"></video>'
        )
    else:
        shown = (
            '<button type="button" aria-label="Enlarge the image">'
            f'<img src="{picture}" alt="Image: {escape(text)}"></button>'
        )
    name, link = _source_text(item)
    name = escape(name)
    if link:
        name = f'<a href="{escape(link)}" rel="noopener noreferrer">{name}</a>'
    return f'<figure class="media">{shown}<p>Source: {name}</p></figure>'


def _takeaway_html(item: Takeaway, charts: dict[str, Path], media: Path | None) -> str:
    label = STRENGTH_LABELS.get(item.strength)
    tag = f' <span class="tag">{label}</span>' if label else ""
    path = charts.get(item.chart.chart_id) if item.chart else None
    figure = _figure_html(None, item.chart.title, item.basis, path) if path else ""
    added = _media_html(item.media, item.text, media) if item.media and media else ""
    note = "" if path else f"<small>{escape(item.basis)}</small>"
    return f'<article><p class="takeaway">{escape(item.text)}{tag}</p>{added}{note}{figure}</article>'


def _figure_html(chart_id: str | None, title: str, caption: str, path: Path) -> str:
    phone = phone_version(path)
    source = (
        f'<source media="(max-width: 640px)" srcset="{_data_uri(phone)}">'
        if phone.is_file()
        else ""
    )
    # A chart can also illustrate a takeaway, and an id may appear only once.
    anchor = f' id="chart-{chart_id}"' if chart_id else ""
    return (
        f'<figure{anchor}><h3 class="sr">{escape(title)}</h3>'
        f'<button type="button" aria-label="Enlarge {escape(title)}">'
        f'<picture>{source}<img src="{_data_uri(path)}" alt="{escape(title)}. {escape(caption)}"></picture></button><p>{escape(caption)}</p></figure>'
    )


def phone_version(path: Path) -> Path:
    return path.parent / "phone" / path.name


def _data_uri(path: Path, kind: str = "image/png") -> str:
    return f"data:{kind};base64,{base64.b64encode(path.read_bytes()).decode('ascii')}"


def _table_html(table: Table) -> str:
    kinds = ["" if name in TEXT_COLUMNS else ' class="n"' for name in table.columns]
    head = "".join(
        f'<th scope="col"{kind}>{escape(name)}</th>'
        for name, kind in zip(table.columns, kinds, strict=True)
    )
    body = "".join(
        "<tr>"
        + "".join(
            f'<td{" class=" + chr(34) + "n best" + chr(34) if cell == "best" else kind}>{escape(str(cell))}</td>'
            for cell, kind in zip(row, kinds, strict=True)
        )
        + "</tr>"
        for row in table.rows
    )
    note = f"<p>{escape(table.note)}</p>" if table.note else ""
    content = (
        f'{note}<div class="scroll" tabindex="0" role="region" aria-label="{escape(table.title)}">'
        f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>"
    )
    if len(table.rows) > LONG_TABLE_ROWS:
        return (
            f'<details class="table"><summary><h3>{escape(table.title)}</h3> '
            f'<span class="tag">{len(table.rows)}</span></summary>{content}</details>'
        )
    return f'<div class="table"><h3>{escape(table.title)}</h3>{content}</div>'


def _css(theme: Theme) -> str:
    return f"""
:root {{ color-scheme: {theme.name}; }}
* {{ box-sizing: border-box; }}
html {{ scroll-behavior: smooth; scroll-padding-top: 56px; }}
body {{ margin: 0; background: {theme.surface}; color: {theme.ink}; font: 16px/1.5 Inter, "Segoe UI", system-ui, sans-serif; }}
header, main {{ max-width: 1120px; margin: 0 auto; padding: 0 20px; }}
header {{ padding-top: 32px; }}
h1 {{ margin: 0; font-size: clamp(26px, 5vw, 40px); line-height: 1.15; text-wrap: balance; }}
.session {{ margin: 0 0 4px; color: {theme.muted}; font-weight: 600; }}
.facts {{ display: flex; flex-wrap: wrap; gap: 12px 32px; margin: 20px 0 24px; }}
.facts dt {{ color: {theme.muted}; font-size: 13px; }}
.facts dd {{ margin: 0; font-weight: 600; font-variant-numeric: tabular-nums; }}
nav {{ position: sticky; top: 0; z-index: 1; display: flex; gap: 4px; overflow-x: auto; padding: 6px max(12px, calc(50% - 552px)); background: {theme.panel}; border-block: 1px solid {theme.grid}; }}
nav a {{ flex: none; padding: 8px 10px; border-radius: 6px; color: {theme.ink}; font-size: 14px; text-decoration: none; }}
nav a:hover {{ background: {theme.grid}; }}
:focus-visible {{ outline: 2px solid {theme.accent}; outline-offset: 2px; }}
section {{ padding: 32px 0 8px; }}
h2 {{ margin: 0 0 16px; font-size: 24px; line-height: 1.2; }}
h3 {{ margin: 0; font-size: 17px; line-height: 1.3; }}
article {{ margin-bottom: 40px; }}
article figure {{ margin: 12px 0 0; }}
.takeaway {{ margin: 0; max-width: 60ch; font-size: 20px; font-weight: 600; line-height: 1.4; white-space: pre-line; }}
.takeaway .tag {{ font-weight: 400; }}
.sr {{ position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }}
small, .notes {{ color: {theme.muted}; font-size: 14px; }}
.tag {{ display: inline-block; padding: 0 8px; border: 1px solid {theme.faint}; border-radius: 6px; color: {theme.muted}; font-size: 13px; white-space: nowrap; }}
figure {{ margin: 0 0 36px; }}
figure p {{ margin: 6px 0 0; }}
figure p, .table p {{ color: {theme.muted}; font-size: 14px; max-width: 80ch; }}
figure button {{ display: block; width: 100%; padding: 0; border: 0; background: none; cursor: zoom-in; }}
figure.media {{ max-width: 720px; }}
figure.media :is(video, img) {{ display: block; width: auto; max-width: 100%; height: auto; max-height: 80vh; border-radius: 6px; }}
figure.media p {{ overflow-wrap: anywhere; }}
figure.media a {{ color: {theme.accent}; }}
figure img {{ display: block; width: 100%; height: auto; }}
.table {{ margin: 0 0 32px; }}
.table p {{ margin: 2px 0 10px; }}
.table h3 + .scroll {{ margin-top: 10px; }}
details.table {{ margin: 0 0 12px; }}
summary {{ padding: 10px 0; cursor: pointer; }}
summary h3 {{ display: inline; }}
.scroll {{ overflow-x: auto; }}
table {{ border-collapse: collapse; min-width: 100%; font-size: 14px; font-variant-numeric: tabular-nums; }}
th, td {{ padding: 7px 12px; text-align: left; white-space: nowrap; border-bottom: 1px solid {theme.grid}; }}
th {{ color: {theme.muted}; font-weight: 600; }}
.n {{ text-align: right; }}
.best {{ font-weight: 700; color: {theme.accent}; }}
.notes {{ margin: 0 0 48px; padding-left: 18px; max-width: 80ch; }}
dialog {{ width: 100vw; height: 100dvh; max-width: none; max-height: none; padding: 0; border: 0; background: {theme.surface}; }}
dialog div {{ width: 100%; height: 100%; overflow: auto; display: grid; }}
dialog img {{ margin: auto; min-width: min(100%, 1100px); max-width: none; width: max(100%, 900px); }}
dialog button {{ position: fixed; top: 12px; right: 12px; min-height: 44px; padding: 0 16px; border: 1px solid {theme.faint}; border-radius: 6px; background: {theme.panel}; color: {theme.ink}; font: inherit; }}
@media (max-width: 640px) {{ th, td {{ padding: 6px; }} table {{ font-size: 13px; }} }}
@media print {{ nav, dialog {{ display: none; }} figure, .table {{ break-inside: avoid; }} }}
@media (prefers-reduced-motion: reduce) {{ html {{ scroll-behavior: auto; }} }}
"""
