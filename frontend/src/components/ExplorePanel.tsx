import { useEffect, useRef, useState } from "react";
import { ArrowDown, ArrowUp, Pencil, Plus, Trash2, TriangleAlert } from "lucide-react";
import * as api from "../api";
import { moveItem, toggleDriver } from "../lib/exploration.mjs";
import type { ReportAnswer, ReportExploration, ReportMedia, ReportStrength, ReportSummary, ReportTakeawayDraft, ReportView, ReportViewKind } from "../types";
import { MediaEditor } from "./MediaEditor";
import { RangeChart } from "./RangeChart";
import { Button } from "./ui/Button";
import { Choice } from "./ui/Choice";
import { Field, FieldShell, TextAreaField } from "./ui/Field";
import { IconButton } from "./ui/IconButton";

const strengthLabels: Record<ReportStrength, string | null> = { clear: null, close: "Too close to call", "few laps": "Few laps" };

type ExplorePanelProps = {
  report: ReportSummary;
  onSaved: (report: ReportSummary) => void;
};

export function ExplorePanel({ report, onSaved }: ExplorePanelProps) {
  const [options, setOptions] = useState<ReportExploration | null>(null);
  const [view, setView] = useState<ReportView | null>(null);
  const [answer, setAnswer] = useState<ReportAnswer | null>(null);
  const [draft, setDraft] = useState<string | null>(null); // null follows the suggestion
  const [media, setMedia] = useState<ReportMedia | null>(null);
  const [mediaOpen, setMediaOpen] = useState(false); // a file still needs a cut or a source
  const [form, setForm] = useState(0); // a new number gives an empty media form
  const [editing, setEditing] = useState<number | null>(null);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const latest = useRef(0);
  const top = useRef<HTMLDivElement>(null);

  const takeaways = report.takeaways ?? [];
  const current = options?.views.find((item) => item.kind === view?.kind);
  const known = view?.kind === "runs" ? current?.tyres[view.tyre ?? ""] : current?.drivers;
  const text = draft ?? answer?.text ?? "";

  useEffect(() => {
    let active = true;
    api
      .getReportExploration(report.report_id)
      .then((loaded) => {
        if (!active) return;
        setOptions(loaded);
        if (loaded.views[0]) show(blank(loaded.views[0].kind));
      })
      .catch((reason) => active && setError(errorText(reason)));
    return () => {
      active = false;
      latest.current += 1;
    };
  }, [report.report_id]);

  async function show(next: ReportView) {
    const request = ++latest.current;
    setView(next);
    try {
      const found = await api.askReport(report.report_id, next);
      if (request !== latest.current) return;
      setAnswer(found);
      setView(found.view);
      setError(null);
    } catch (reason) {
      if (request === latest.current) setError(errorText(reason));
    }
  }

  async function save(next: ReportTakeawayDraft[]) {
    setSaving(true);
    try {
      onSaved(await api.saveTakeaways(report.report_id, next));
      setError(null);
      return true;
    } catch (reason) {
      setError(errorText(reason));
      return false;
    } finally {
      setSaving(false);
    }
  }

  async function submit() {
    if (!answer) return;
    const item = { text: text.trim(), view: answer.view, media };
    const next = editing === null ? [...takeaways, item] : takeaways.map((old, index) => (index === editing ? item : old));
    if (await save(next)) clear();
  }

  function clear(kept: ReportMedia | null = null) {
    setDraft(null);
    setEditing(null);
    setMedia(kept);
    setMediaOpen(false);
    setForm((number) => number + 1);
  }

  function open(next: ReportView, words: string | null, index: number | null) {
    clear(index === null ? null : takeaways[index].media ?? null);
    setDraft(words);
    setEditing(index);
    show(next);
    top.current?.scrollIntoView({ block: "start", behavior: "smooth" });
  }

  if (!options || !view) {
    return (
      <p className="p-4 text-sm text-muted" role={error ? "alert" : "status"}>
        {error ?? "Loading the session…"}
      </p>
    );
  }

  const settled = answer?.view.kind === view.kind ? answer : null;
  const image = report.charts.find((chart) => chart.id === settled?.view.chart);

  return (
    <div ref={top} className="grid scroll-mt-4 gap-6 p-4 xl:grid-cols-[minmax(0,1fr)_22rem]">
      <div className="grid min-w-0 content-start gap-4">
        <div className="flex flex-wrap gap-2" role="radiogroup" aria-label="View">
          {options.views.map((item) => (
            <Choice key={item.kind} role="radio" active={item.kind === view.kind} onClick={() => show(blank(item.kind))}>
              {item.label}
            </Choice>
          ))}
        </div>

        {view.kind === "runs" && current && (
          <div className="flex flex-wrap gap-2" role="radiogroup" aria-label="Tyre">
            {Object.keys(current.tyres).map((tyre) => (
              <Choice key={tyre} role="radio" active={tyre === view.tyre} onClick={() => show({ ...blank("runs"), tyre })}>
                {tyre.charAt(0) + tyre.slice(1).toLowerCase()}
              </Choice>
            ))}
          </div>
        )}

        {view.kind === "chart" && current?.charts && (
          <FieldShell label="Chart">
            <select
              className="h-10 w-full min-w-0 rounded-md border border-line bg-panel px-3 text-sm text-ink outline-none focus:border-accent focus:ring-2 focus:ring-blue-100"
              value={view.chart ?? ""}
              onChange={(event) => show({ ...blank("chart"), chart: event.target.value })}
            >
              {current.charts.map((chart) => (
                <option key={chart.id} value={chart.id}>
                  {chart.title}
                </option>
              ))}
            </select>
          </FieldShell>
        )}

        {known && known.length > 0 && current && (
          <div className="flex flex-wrap gap-1.5" role="group" aria-label="Drivers">
            {known.map((code) => (
              <Choice
                key={code}
                active={view.drivers.includes(code)}
                title={options.drivers[code]?.name}
                className="min-h-9 border-b-4 px-2 tabular-nums"
                style={{ borderBottomColor: options.drivers[code]?.color }}
                onClick={() => show({ ...view, drivers: toggleDriver(view.drivers, code, current) })}
              >
                {code}
              </Choice>
            ))}
          </div>
        )}

        {settled && settled.panels.length > 0 && (
          <>
            <RangeChart answer={settled} drivers={options.drivers} onRange={(start, end) => show({ ...settled.view, start, end })} />
            <div className="flex flex-wrap items-end gap-2">
              <RangeField label={settled.panels[0].unit === "speed" ? "From (m)" : "From lap"} value={settled.view.start} onChange={(start) => show({ ...settled.view, start })} />
              <RangeField label={settled.panels[0].unit === "speed" ? "To (m)" : "To lap"} value={settled.view.end} onChange={(end) => show({ ...settled.view, end })} />
              <Choice
                active={settled.view.start === settled.x_range[0] && settled.view.end === settled.x_range[1]}
                onClick={() => show({ ...settled.view, start: null, end: null })}
              >
                All
              </Choice>
              {settled.ranges.map(([label, start, end]) => (
                <Choice
                  key={label}
                  active={Math.round(settled.view.start ?? 0) === Math.round(start) && Math.round(settled.view.end ?? 0) === Math.round(end)}
                  onClick={() => show({ ...settled.view, start, end })}
                >
                  {label}
                </Choice>
              ))}
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-sm tabular-nums text-ink">
                <thead>
                  <tr className="border-b border-line text-muted">
                    {settled.columns.map((name, index) => (
                      <th key={name} scope="col" className={cell(index)}>
                        {name}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {settled.rows.map((row) => (
                    <tr key={row[0]} className="border-b border-line">
                      {row.map((value, index) => (
                        <td key={index} className={cell(index)}>
                          {value}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}

        {image && settled && (
          <picture>
            <source
              media="(max-width: 640px)"
              srcSet={`/api/reports/${report.report_id}/files/${image.path.replace("charts/", "charts/phone/")}`}
            />
            <img
              src={`/api/reports/${report.report_id}/files/${image.path}`}
              alt={`${image.title}. ${settled.basis}`}
              className="w-full rounded-md"
            />
          </picture>
        )}

        {settled && settled.cautions.length > 0 && (
          <ul className="grid gap-1 text-sm text-amber-900" aria-label="Keep in mind">
            {settled.cautions.map((caution) => (
              <li key={caution} className="flex gap-2">
                <TriangleAlert className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                {caution.charAt(0).toUpperCase() + caution.slice(1)}
              </li>
            ))}
          </ul>
        )}

        <div className="grid gap-2">
          <TextAreaField label="Your takeaway" className="min-h-20 text-base" maxLength={1000} value={text} onChange={(event) => setDraft(event.target.value)} />
          <MediaEditor
            key={form}
            reportId={report.report_id}
            view={settled?.view ?? null}
            media={media}
            onChange={(next, open) => {
              setMedia(next);
              setMediaOpen(open);
            }}
          />
          <div className="flex flex-wrap items-center gap-2">
            <Button
              variant="primary"
              className="min-h-10"
              icon={<Plus className="h-4 w-4" />}
              loading={saving}
              disabled={!settled || !text.trim() || mediaOpen}
              onClick={submit}
            >
              {editing === null ? "Add to report" : "Save takeaway"}
            </Button>
            {editing !== null && (
              <Button
                variant="ghost"
                className="min-h-10"
                onClick={() => clear()}
              >
                Cancel
              </Button>
            )}
            {draft !== null && settled?.text && draft !== settled.text && (
              <Button variant="ghost" className="min-h-10" onClick={() => setDraft(null)}>
                Use suggestion
              </Button>
            )}
            {settled && strengthLabels[settled.strength] && <Tag>{strengthLabels[settled.strength]}</Tag>}
          </div>
          {error && (
            <p className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-800" role="alert">
              {error}
            </p>
          )}
        </div>
      </div>

      <div className="grid min-w-0 content-start gap-6">
        <section className="grid gap-2">
          <h2 className="text-sm font-semibold text-ink">Your takeaways</h2>
          {takeaways.length === 0 && <p className="text-sm text-muted">None yet</p>}
          <ol className="grid gap-2">
            {takeaways.map((item, index) => (
              <li key={`${index}-${item.text}`} className="grid gap-1 rounded-md border border-line p-3">
                <p className="whitespace-pre-line break-words text-sm text-ink">{item.text}</p>
                {item.media && (
                  <img
                    src={api.mediaAddress(report.report_id, item.media.file.replace(".mp4", ".jpg"))}
                    alt={item.media.file.endsWith(".mp4") ? "Added video" : "Added image"}
                    className="max-h-24 w-fit max-w-full rounded-md"
                  />
                )}
                {strengthLabels[item.strength] && <Tag>{strengthLabels[item.strength]}</Tag>}
                <div className="flex">
                  <IconButton label="Edit" disabled={saving} onClick={() => open(item.view, item.text, index)}>
                    <Pencil className="h-4 w-4" />
                  </IconButton>
                  <IconButton label="Move up" disabled={saving || index === 0} onClick={() => reorder(index, index - 1)}>
                    <ArrowUp className="h-4 w-4" />
                  </IconButton>
                  <IconButton label="Move down" disabled={saving || index === takeaways.length - 1} onClick={() => reorder(index, index + 1)}>
                    <ArrowDown className="h-4 w-4" />
                  </IconButton>
                  <IconButton label="Delete" disabled={saving} onClick={() => remove(index)}>
                    <Trash2 className="h-4 w-4" />
                  </IconButton>
                </div>
              </li>
            ))}
          </ol>
        </section>
        {options.leads.length > 0 && (
          <section className="grid gap-2">
            <h2 className="text-sm font-semibold text-ink">Worth a look</h2>
            <ul className="grid gap-1">
              {options.leads.map((lead) => (
                <li key={lead.text}>
                  <button
                    type="button"
                    className="w-full rounded-md px-3 py-2 text-left text-sm text-ink hover:bg-slate-100 focus-visible:outline focus-visible:outline-2 focus-visible:outline-accent"
                    onClick={() => open(lead.view, null, null)}
                  >
                    {lead.text}
                  </button>
                </li>
              ))}
            </ul>
          </section>
        )}
      </div>
    </div>
  );

  function reorder(from: number, to: number) {
    if (editing !== null) clear();
    save(moveItem(takeaways, from, to));
  }

  function remove(index: number) {
    if (editing !== null) clear();
    save(takeaways.filter((_, position) => position !== index));
  }
}

function RangeField({ label, value, onChange }: { label: string; value: number | null; onChange: (value: number) => void }) {
  const shown = value === null ? "" : String(Math.round(value));
  const [typed, setTyped] = useState(shown);
  useEffect(() => setTyped(shown), [shown]);
  function commit() {
    if (typed.trim() && Number.isFinite(Number(typed)) && typed !== shown) onChange(Number(typed));
    else setTyped(shown);
  }
  return (
    <div className="w-24">
      <Field
        label={label}
        inputMode="numeric"
        value={typed}
        onChange={(event) => setTyped(event.target.value)}
        onBlur={commit}
        onKeyDown={(event) => event.key === "Enter" && commit()}
      />
    </div>
  );
}

function Tag({ children }: { children: React.ReactNode }) {
  return <span className="w-fit rounded-md border border-line px-2 py-0.5 text-xs text-muted">{children}</span>;
}

function cell(index: number) {
  return `whitespace-nowrap px-2 py-2 font-normal ${index === 0 ? "text-left font-medium" : "text-right"}`;
}

function blank(kind: ReportViewKind): ReportView {
  return { kind, drivers: [], start: null, end: null, tyre: null, chart: null };
}

function errorText(reason: unknown) {
  return reason instanceof Error ? reason.message : String(reason);
}
