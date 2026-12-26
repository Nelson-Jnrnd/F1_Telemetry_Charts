import { useEffect, useState } from "react";
import { Download, ExternalLink, FileText, Plus } from "lucide-react";
import * as api from "../api";
import { ExplorePanel } from "../components/ExplorePanel";
import { Button } from "../components/ui/Button";
import { Choice } from "../components/ui/Choice";
import { Field, FieldShell } from "../components/ui/Field";
import { cn } from "../lib/utils";
import { defaultEvent, defaultSession, pastSessions, seasons } from "../lib/reportSelection.mjs";
import type { EventCatalogEvent, ReportJob, ReportSummary, ReportTheme } from "../types";

const POLL_INTERVAL_MS = 700;
const selectClass =
  "h-10 w-full min-w-0 rounded-md border border-line bg-panel px-3 text-sm text-ink outline-none focus:border-accent focus:ring-2 focus:ring-blue-100 disabled:opacity-60";

export function ReportsPage() {
  const [season, setSeason] = useState(() => new Date().getFullYear());
  const [events, setEvents] = useState<EventCatalogEvent[]>([]);
  const [eventsState, setEventsState] = useState<"loading" | "ready" | "failed">("loading");
  const [eventName, setEventName] = useState("");
  const [sessionName, setSessionName] = useState("");
  const [drivers, setDrivers] = useState("");
  const [theme, setTheme] = useState<ReportTheme>("dark");
  const [job, setJob] = useState<ReportJob | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [reports, setReports] = useState<ReportSummary[]>([]);
  const [current, setCurrent] = useState<ReportSummary | null>(null);
  const [loaded, setLoaded] = useState(false);
  const [formOpen, setFormOpen] = useState(false);
  const [tab, setTab] = useState<"explore" | "report">("explore");

  const event = events.find((item) => item.event_name === eventName);
  const sessions = event ? pastSessions(event, new Date()) : [];
  const running = job?.status === "running";
  const showForm = loaded && (!current || formOpen || running || error !== null);

  useEffect(() => {
    api
      .getReports()
      .then((items) => {
        setReports(items);
        setCurrent((shown) => shown ?? items[0] ?? null);
      })
      .catch((reason) => setError(errorText(reason)))
      .finally(() => setLoaded(true));
  }, []);

  useEffect(() => {
    let active = true;
    setEventsState("loading");
    api
      .getAnalysisEvents(season)
      .then((payload) => {
        if (!active) return;
        const now = new Date();
        const items = payload.flatMap((schedule) => schedule.events).filter((item) => pastSessions(item, now).length > 0);
        setEvents(items);
        setEventsState("ready");
        // Early in the year the season has no sessions yet, so show the last one.
        if (items.length === 0 && season === now.getFullYear()) {
          setSeason(season - 1);
          return;
        }
        setEventName((chosen) => (items.some((item) => item.event_name === chosen) ? chosen : defaultEvent(items)));
      })
      .catch(() => {
        if (!active) return;
        setEvents([]);
        setEventsState("failed");
      });
    return () => {
      active = false;
    };
  }, [season]);

  useEffect(() => {
    if (!event) return;
    setSessionName((chosen) => (sessions.some((item) => item.name === chosen) ? chosen : defaultSession(sessions)));
  }, [event]);

  useEffect(() => {
    if (!job || job.status !== "running") return;
    const timer = window.setTimeout(async () => {
      try {
        const next = await api.getReportJob(job.job_id);
        setJob(next);
        if (next.status === "failed") setError(next.message);
        if (next.status === "done" && next.report) {
          setCurrent(next.report);
          setFormOpen(false);
          setReports(await api.getReports());
        }
      } catch (reason) {
        setJob(null);
        setError(errorText(reason));
      }
    }, POLL_INTERVAL_MS);
    return () => window.clearTimeout(timer);
  }, [job]);

  async function generate() {
    setError(null);
    try {
      setJob(
        await api.startReport({
          season,
          event: eventName.trim(),
          session: sessionName.trim(),
          drivers: drivers.split(/[\s,;]+/).filter(Boolean),
          theme
        })
      );
    } catch (reason) {
      setError(errorText(reason));
    }
  }

  function replaceReport(saved: ReportSummary) {
    setReports((items) => items.map((item) => (item.report_id === saved.report_id ? saved : item)));
    setCurrent((shown) => (shown?.report_id === saved.report_id ? saved : shown));
  }

  function openReport(report: ReportSummary) {
    setCurrent(report);
    setSeason(report.query.season);
    setEventName(report.query.event);
    setSessionName(report.query.session);
    setDrivers(report.focus.join(" "));
    setTheme(report.theme);
  }

  return (
    <div className="grid gap-4">
      {showForm && <form
        className="grid gap-4 rounded-lg border border-line bg-panel p-4"
        onSubmit={(submitted) => {
          submitted.preventDefault();
          generate();
        }}
      >
        <div className="grid gap-3 sm:grid-cols-[8rem_minmax(0,1fr)] xl:grid-cols-[8rem_minmax(0,1.4fr)_minmax(0,1fr)_8rem]">
          <FieldShell label="Season">
            <select className={selectClass} value={season} onChange={(changed) => setSeason(Number(changed.target.value))}>
              {seasons(new Date()).map((year) => (
                <option key={year}>{year}</option>
              ))}
            </select>
          </FieldShell>
          {eventsState === "failed" ? (
            <Field label="Grand Prix" value={eventName} onChange={(changed) => setEventName(changed.target.value)} />
          ) : (
            <FieldShell label="Grand Prix">
              <select
                className={selectClass}
                value={eventsState === "ready" ? eventName : ""}
                onChange={(changed) => setEventName(changed.target.value)}
                disabled={eventsState === "loading"}
              >
                {eventsState === "loading" && <option value="">Loading…</option>}
                {events.map((item) => (
                  <option key={item.event_name}>{item.event_name}</option>
                ))}
              </select>
            </FieldShell>
          )}
          <Field
            label="Drivers (optional)"
            placeholder="VER NOR"
            value={drivers}
            onChange={(changed) => setDrivers(changed.target.value.toUpperCase())}
          />
          <FieldShell label="Theme">
            <select className={selectClass} value={theme} onChange={(changed) => setTheme(changed.target.value as ReportTheme)}>
              <option value="dark">Dark</option>
              <option value="light">Light</option>
            </select>
          </FieldShell>
        </div>

        <div className="flex flex-wrap items-end justify-between gap-3">
          {eventsState === "failed" ? (
            <Field label="Session" value={sessionName} onChange={(changed) => setSessionName(changed.target.value)} />
          ) : (
            <div className="flex flex-wrap gap-2" role="radiogroup" aria-label="Session">
              {sessions.map((item) => (
                <Choice key={item.name} role="radio" active={item.name === sessionName} onClick={() => setSessionName(item.name)}>
                  {item.name}
                </Choice>
              ))}
            </div>
          )}
          <Button
            type="submit"
            variant="primary"
            className="min-h-10 w-full sm:w-auto"
            icon={<FileText className="h-4 w-4" />}
            loading={running}
            disabled={!eventName.trim() || !sessionName.trim()}
          >
            Generate report
          </Button>
        </div>
        {eventsState === "failed" && <p className="text-sm text-muted">The calendar could not be loaded.</p>}
        {running && (
          <p className="text-sm text-muted" role="status">
            {job.message}
          </p>
        )}
        {error && !running && (
          <p className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-800" role="alert">
            {error}
          </p>
        )}
      </form>}

      {reports.length > 0 && (
        <div className="flex gap-2 overflow-x-auto pb-1" aria-label="Reports">
          {!showForm && (
            <Button className="h-auto shrink-0" icon={<Plus className="h-4 w-4" />} onClick={() => setFormOpen(true)}>
              New report
            </Button>
          )}
          {reports.map((report) => (
            <button
              key={report.report_id}
              type="button"
              aria-pressed={report.report_id === current?.report_id}
              className={cn(
                "grid shrink-0 rounded-md border px-3 py-2 text-left text-sm transition focus-visible:outline focus-visible:outline-2 focus-visible:outline-accent",
                report.report_id === current?.report_id ? "border-brand bg-teal-50" : "border-line bg-panel hover:bg-slate-100"
              )}
              onClick={() => openReport(report)}
            >
              <span className="font-medium text-ink">{report.title}</span>
              <span className="text-xs text-muted">{report.session}</span>
            </button>
          ))}
        </div>
      )}

      {current && (
        <section className="overflow-hidden rounded-lg border border-line bg-panel" aria-label="Report">
          <header className="flex flex-wrap items-center justify-between gap-2 border-b border-line px-4 py-2">
            <h1 className="text-base font-semibold text-ink">
              {current.title} · {current.session}
            </h1>
            <div className="flex gap-1 text-sm font-medium">
              <a className={linkClass} href={reportUrl(current)} target="_blank" rel="noreferrer">
                <ExternalLink className="h-4 w-4" />
                Open
              </a>
              <a className={linkClass} href={`/api/reports/${current.report_id}/download`} download>
                <Download className="h-4 w-4" />
                Download
              </a>
            </div>
            <div className="flex w-full gap-2" role="tablist" aria-label="Report view">
              <Choice role="tab" active={tab === "explore"} onClick={() => setTab("explore")}>
                Explore
              </Choice>
              <Choice role="tab" active={tab === "report"} onClick={() => setTab("report")}>
                Report
              </Choice>
            </div>
          </header>
          {tab === "explore" ? (
            <ExplorePanel key={`${current.report_id}-${current.created_at}`} report={current} onSaved={replaceReport} />
          ) : (
            <iframe
              key={`${current.report_id}-${current.updated_at ?? current.created_at}`}
              title={`${current.title} ${current.session}`}
              src={reportUrl(current)}
              className="block h-[85vh] w-full border-0"
            />
          )}
        </section>
      )}
    </div>
  );
}

const linkClass =
  "inline-flex min-h-9 items-center gap-2 rounded-md px-3 text-ink hover:bg-slate-100 focus-visible:outline focus-visible:outline-2 focus-visible:outline-accent";

function reportUrl(report: ReportSummary) {
  return `/api/reports/${report.report_id}/files/report.html`;
}

function errorText(reason: unknown) {
  return reason instanceof Error ? reason.message : String(reason);
}
