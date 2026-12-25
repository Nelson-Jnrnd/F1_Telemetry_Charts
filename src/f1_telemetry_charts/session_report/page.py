"""Write a report as one self-contained HTML page and as Markdown."""

from __future__ import annotations

import base64
from html import escape
from pathlib import Path

from f1_telemetry_charts.session_report.models import (
    Insight,
    SessionReport,
    Table,
)
from f1_telemetry_charts.session_report.style import Theme

STRENGTH_LABELS = {"close": "Too close to call", "few laps": "Few laps"}
TEXT_COLUMNS = {
    "Driver", "Team", "Tyre", "Tyres", "Status", "Quicker", "Slower", "Reading",
}


def render_html(report: SessionReport, charts: dict[str, Path], theme: Theme) -> str:
    title = escape(f"{report.title} – {report.subtitle}")
    navigation = "".join(
        f'<a href="#{section.section_id}">{escape(section.title)}</a>'
        for section in report.sections
    )
    facts = "".join(
        f"<div><dt>{escape(label)}</dt><dd>{escape(value)}</dd></div>"
        for label, value in report.facts
    )
    insights = "".join(_insight_html(item) for item in report.insights)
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
<nav aria-label="Sections"><a href="#takeaways">Takeaways</a>{navigation}<a href="#method">Method</a></nav>
<main>
<section id="takeaways"><h2>Takeaways</h2><ul class="insights">{insights}</ul></section>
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
zoom.addEventListener("click", (event) => {{ if (event.target.tagName !== "IMG") zoom.close(); }});
</script>
</body>
</html>
"""


def render_markdown(report: SessionReport, charts: dict[str, str]) -> str:
    lines = [f"# {report.title} – {report.subtitle}", ""]
    lines += [f"- **{label}:** {value}" for label, value in report.facts]
    lines += ["", "## Takeaways", ""]
    for item in report.insights:
        label = STRENGTH_LABELS.get(item.strength)
        reading = f" **{label}.**" if label else ""
        lines.append(f"- {item.text}{reading} _{item.basis}._")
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


def _insight_html(item: Insight) -> str:
    label = STRENGTH_LABELS.get(item.strength)
    tag = f' <span class="tag">{label}</span>' if label else ""
    return f"<li><p>{escape(item.text)}{tag}</p><small>{escape(item.basis)}</small></li>"


def _figure_html(chart_id: str, title: str, caption: str, path: Path) -> str:
    data = base64.b64encode(path.read_bytes()).decode("ascii")
    return (
        f'<figure id="chart-{chart_id}"><h3 class="sr">{escape(title)}</h3>'
        f'<button type="button" aria-label="Enlarge {escape(title)}">'
        f'<img src="data:image/png;base64,{data}" alt="{escape(title)}. {escape(caption)}"></button><p>{escape(caption)}</p></figure>'
    )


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
    return (
        f'<div class="table"><h3>{escape(table.title)}</h3>{note}'
        f'<div class="scroll" tabindex="0" role="region" aria-label="{escape(table.title)}">'
        f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div></div>"
    )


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
.insights {{ list-style: none; margin: 0; padding: 0; max-width: 80ch; }}
.insights li {{ padding: 12px 0; border-top: 1px solid {theme.grid}; }}
.insights li:first-child {{ border-top: 0; padding-top: 0; }}
.insights p {{ margin: 0; font-size: 17px; }}
.sr {{ position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }}
small, .notes {{ color: {theme.muted}; font-size: 14px; }}
.tag {{ display: inline-block; padding: 0 8px; border: 1px solid {theme.faint}; border-radius: 6px; color: {theme.muted}; font-size: 13px; white-space: nowrap; }}
figure {{ margin: 0 0 36px; }}
figure p {{ margin: 6px 0 0; }}
figure p, .table p {{ color: {theme.muted}; font-size: 14px; max-width: 80ch; }}
figure button {{ display: block; width: 100%; padding: 0; border: 0; background: none; cursor: zoom-in; }}
figure img {{ display: block; width: 100%; height: auto; }}
.table {{ margin: 0 0 32px; }}
.table p {{ margin: 2px 0 10px; }}
.table h3 + .scroll {{ margin-top: 10px; }}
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
@media print {{ nav, dialog {{ display: none; }} figure, .table {{ break-inside: avoid; }} }}
@media (prefers-reduced-motion: reduce) {{ html {{ scroll-behavior: auto; }} }}
"""
