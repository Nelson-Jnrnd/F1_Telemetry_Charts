import { useEffect, useMemo, useRef, useState, type CSSProperties, type MouseEvent, type PointerEvent, type ReactNode, type WheelEvent } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { Activity, BarChart3, CalendarClock, CalendarDays, CheckCircle2, ChevronDown, ChevronLeft, ChevronRight, CircleDot, ClipboardCheck, Clock3, Download, Edit3, Ellipsis, FilePlus2, Flag, FolderOpen, Gauge, GitCompareArrows, Image, Layers3, LineChart, ListOrdered, Loader2, Map as MapIcon, MapPin, Maximize2, Pause, Play, Plus, Repeat2, Search, Settings2, Split, RefreshCw, RotateCcw, RotateCw, Save, Timer, Trash2, TrendingUp, Users, XCircle, ZoomIn, ZoomOut } from "lucide-react";
import * as api from "../api";
import type { AnalysisSession, AnalysisView, Artifact, ChartInstance, EventCatalogEvent, Observation, PackageView, ParameterDiagnostics, ParameterField, ParameterPreset, PlaybackMarker, PlaybackMode, PlaybackPayload, PublicationEditorial, PublicationPlan, ReportClaim, ReportEvidence, ReportPlan, ReportReviewEntry, ReviewStatus, TrackMapCorner, TrackMapPayload, TrackMapPoint } from "../types";
import { driverPortraitUrl } from "../lib/driverPortraits";
import { compactPath, cn } from "../lib/utils";
import { PLAYBACK_SPEEDS, TIME_PLAYBACK_INTERVAL_MS, lapPlaybackDelayMs, nextLapCursor, nextTimeCursor, playbackAtEnd, playbackCanAdvance, restartPlaybackCursor } from "../lib/playbackClock.mjs";
import type { SidebarRenderer } from "../components/AppShell";
import { Button } from "../components/ui/Button";
import { CheckboxField } from "../components/ui/CheckboxField";
import { Dialog } from "../components/ui/Dialog";
import { Field, TextAreaField } from "../components/ui/Field";
import { Panel } from "../components/ui/Panel";
import { SelectField } from "../components/ui/SelectField";
import { StatusBadge } from "../components/ui/StatusBadge";
import { TabContent, Tabs } from "../components/ui/Tabs";
import type { AppToast } from "../components/ui/Toast";

type AnalysisSelection =
  | { kind: "overview" }
  | { kind: "new-session" }
  | { kind: "session"; id: string }
  | { kind: "new-chart" }
  | { kind: "chart"; id: string }
  | { kind: "playback" }
  | { kind: "scope" }
  | { kind: "story" }
  | { kind: "evidence" }
  | { kind: "preview" }
  | { kind: "export" };

type AnalysisWorkbenchPageProps = {
  notify: (title: string, description?: string, tone?: AppToast["tone"]) => void;
  openArtifact: (artifact: Artifact, assetBase: string) => void;
  refreshHistory: () => Promise<void>;
  setSidebarContent?: (renderer: SidebarRenderer | null) => void;
};

const defaultSession = {
  season: 2023,
  event: "",
  session: "",
  drivers: "ALL",
  dataSource: "fastf1" as "fastf1" | "local",
  localDatasetPath: "tests/fixtures/2023_bahrain_race_dataset.json",
  cacheDirectory: ".cache/fastf1",
  cacheMode: "cache-or-fetch" as "cache-or-fetch" | "cache-only"
};

type ChartPendingAction = "saving" | "generating" | "removing";
type AnalysisPendingAction = "creating" | "opening" | "saving";
type SessionPendingAction = "loading" | "removing";
type PresetPendingAction = "saving" | "replacing" | "renaming" | "deleting";
type ObservationPendingAction = "accepting" | "rejecting" | "saving" | "clearing";
type SessionSnapshot = NonNullable<AnalysisSession["snapshot"]>;
type SessionResult = NonNullable<SessionSnapshot["session_result"]>;
type SessionResultRow = NonNullable<SessionResult["rows"]>[number];

const noPresetValue = "__none__";
const inspectorMinWidth = 300;
const inspectorMaxWidth = 560;
const inspectorDefaultWidth = 360;

export function AnalysisWorkbenchPage({ notify, openArtifact, refreshHistory, setSidebarContent }: AnalysisWorkbenchPageProps) {
  const [view, setView] = useState<AnalysisView | null>(null);
  const [exportedPackage, setExportedPackage] = useState<PackageView | null>(null);
  const [selection, setSelection] = useState<AnalysisSelection>({ kind: "overview" });
  const [sessionsOpen, setSessionsOpen] = useState(true);
  const [chartsOpen, setChartsOpen] = useState(true);
  const [newAnalysisOpen, setNewAnalysisOpen] = useState(false);
  const [openAnalysisOpen, setOpenAnalysisOpen] = useState(false);
  const [analysisPath, setAnalysisPath] = useState("analyses/race-analysis");
  const [analysisName, setAnalysisName] = useState("Race Analysis");
  const [sessionDraft, setSessionDraft] = useState(defaultSession);
  const [chartDraft, setChartDraft] = useState({
    recipeId: "",
    sessionId: "",
    name: "",
    title: "",
    parameters: {} as Record<string, unknown>,
    presetId: noPresetValue,
    presetName: "Lap time delta",
    saveGlobal: false
  });
  const [initialLoading, setInitialLoading] = useState(true);
  const [packageLoading, setPackageLoading] = useState(false);
  const [analysisPending, setAnalysisPending] = useState<AnalysisPendingAction | null>(null);
  const [sessionDraftPending, setSessionDraftPending] = useState(false);
  const [pendingSessionActions, setPendingSessionActions] = useState<Record<string, SessionPendingAction>>({});
  const [chartDraftPending, setChartDraftPending] = useState(false);
  const [pendingChartActions, setPendingChartActions] = useState<Record<string, ChartPendingAction>>({});
  const [pendingPresetActions, setPendingPresetActions] = useState<Record<string, PresetPendingAction>>({});
  const [pendingObservationActions, setPendingObservationActions] = useState<Record<string, ObservationPendingAction>>({});
  const [reviewPending, setReviewPending] = useState(false);
  const [exportPending, setExportPending] = useState(false);

  useEffect(() => {
    setInitialLoading(true);
    api
      .getAnalysis()
      .then((payload) => {
        setView(payload);
        setAnalysisPath(payload.analysis.root_path);
        setAnalysisName(payload.analysis.name);
        if (payload.analysis.report_package_path || payload.analysis.exported_package_path) {
          loadExportedPackage(payload.analysis.exported_package_path ?? payload.analysis.report_package_path);
        }
      })
      .catch(() => undefined)
      .finally(() => setInitialLoading(false));
  }, []);

  const analysis = view?.analysis ?? null;
  const selectedSession = selection.kind === "session" ? analysis?.sessions.find((item) => item.session_id === selection.id) ?? null : null;
  const selectedChart = selection.kind === "chart" ? analysis?.charts.find((item) => item.chart_instance_id === selection.id) ?? null : null;
  const generatedCharts = analysis?.charts.filter((chart) => chart.generation_state === "generated") ?? [];
  const staleCharts = analysis?.charts.filter((chart) => chart.stale || chart.observations_stale) ?? [];
  const selectedRecipe = view?.recipes.find((recipe) => recipe.recipe_id === chartDraft.recipeId) ?? view?.recipes[0] ?? null;
  const selectedSchema = selectedChart ? view?.recipe_schemas.find((schema) => schema.recipe_id === selectedChart.recipe_id) : selectedRecipe?.parameter_schema;
  const presets = useMemo(
    () => [...(analysis?.presets ?? []), ...(view?.global_presets ?? [])],
    [analysis?.presets, view?.global_presets]
  );

  function setChartPending(chartId: string, action: ChartPendingAction | null) {
    setPendingChartActions((current) => {
      const next = { ...current };
      if (action) {
        next[chartId] = action;
      } else {
        delete next[chartId];
      }
      return next;
    });
  }

  function setSessionPending(sessionId: string, action: SessionPendingAction | null) {
    setPendingSessionActions((current) => {
      const next = { ...current };
      if (action) {
        next[sessionId] = action;
      } else {
        delete next[sessionId];
      }
      return next;
    });
  }

  function setPresetPending(chartId: string, action: PresetPendingAction | null) {
    setPendingPresetActions((current) => {
      const next = { ...current };
      if (action) {
        next[chartId] = action;
      } else {
        delete next[chartId];
      }
      return next;
    });
  }

  function setObservationPending(observationId: string, action: ObservationPendingAction | null) {
    setPendingObservationActions((current) => {
      const next = { ...current };
      if (action) {
        next[observationId] = action;
      } else {
        delete next[observationId];
      }
      return next;
    });
  }

  useEffect(() => {
    if (!setSidebarContent) return;
    setSidebarContent((collapsed) => (
      <AnalysisSidebar
        analysis={analysis}
        selection={selection}
        setSelection={setSelection}
        sessionsOpen={sessionsOpen}
        setSessionsOpen={setSessionsOpen}
        chartsOpen={chartsOpen}
        setChartsOpen={setChartsOpen}
        collapsed={collapsed}
      />
    ));
    return () => setSidebarContent(null);
  }, [analysis, selection, sessionsOpen, chartsOpen, setSidebarContent]);

  async function createAnalysis() {
    setAnalysisPending("creating");
    try {
      const payload = await api.createAnalysis(analysisPath, analysisName);
      setView(payload);
      setAnalysisPath(payload.analysis.root_path);
      setAnalysisName(payload.analysis.name);
      setSelection({ kind: "overview" });
      setNewAnalysisOpen(false);
      notify("Analysis created", compactPath(payload.analysis.root_path), "success");
    } catch (error) {
      notify("Create failed", message(error), "error");
    } finally {
      setAnalysisPending(null);
    }
  }

  async function openAnalysis(path = analysisPath) {
    setAnalysisPending("opening");
    try {
      const payload = await api.openAnalysis(path);
      setView(payload);
      setAnalysisPath(payload.analysis.root_path);
      setAnalysisName(payload.analysis.name);
      if (payload.analysis.exported_package_path) {
        await loadExportedPackage(payload.analysis.exported_package_path);
      } else {
        setExportedPackage(null);
      }
      setSelection({ kind: "overview" });
      setOpenAnalysisOpen(false);
      notify("Analysis opened", compactPath(payload.analysis.root_path), "success");
    } catch (error) {
      notify("Open failed", message(error), "error");
    } finally {
      setAnalysisPending(null);
    }
  }

  async function openAnalysisFromPicker() {
    setAnalysisPending("opening");
    try {
      const response = await api.pickAnalysisDirectory(analysisPath);
      if (response.status === "cancelled") return;
      if (response.status === "unavailable" || !response.path) {
        setOpenAnalysisOpen(true);
        return;
      }
      await openAnalysis(response.path);
    } catch {
      setOpenAnalysisOpen(true);
    } finally {
      setAnalysisPending(null);
    }
  }

  async function saveAnalysis() {
    setAnalysisPending("saving");
    try {
      const payload = await api.saveAnalysis();
      setView(payload);
      notify("Analysis saved", compactPath(payload.analysis.root_path), "success");
    } catch (error) {
      notify("Save failed", message(error), "error");
    } finally {
      setAnalysisPending(null);
    }
  }

  async function addSession() {
    setSessionDraftPending(true);
    try {
      const payload = await api.addAnalysisSession({
        session: {
          season: Number(sessionDraft.season),
          event: sessionDraft.event,
          session: sessionDraft.session
        },
        drivers: splitDrivers(sessionDraft.drivers),
        data_cache: {
          directory: sessionDraft.cacheDirectory,
          mode: sessionDraft.cacheMode,
          fixture_path: sessionDraft.dataSource === "local" ? sessionDraft.localDatasetPath || null : null
        },
        load: true
      });
      setView(payload);
      const latest = payload.analysis.sessions[payload.analysis.sessions.length - 1];
      if (latest) setSelection({ kind: "session", id: latest.session_id });
      notify("Session added", latest?.name, latest?.load_state === "loaded" ? "success" : "warning");
    } catch (error) {
      notify("Session failed", message(error), "error");
    } finally {
      setSessionDraftPending(false);
    }
  }

  async function removeSession(session: AnalysisSession) {
    const dependents = analysis?.charts.filter((chart) => chart.target_session_ids.includes(session.session_id)) ?? [];
    const confirmed = dependents.length === 0 || window.confirm(`Remove ${session.name} and ${dependents.length} dependent chart(s)?`);
    if (!confirmed) return;
    setSessionPending(session.session_id, "removing");
    try {
      const payload = await api.removeAnalysisSession(session.session_id, dependents.length > 0);
      setView(payload);
      setSelection({ kind: "overview" });
      notify("Session removed", session.name, "success");
    } catch (error) {
      notify("Remove failed", message(error), "error");
    } finally {
      setSessionPending(session.session_id, null);
    }
  }

  async function loadSession(session: AnalysisSession) {
    setSessionPending(session.session_id, "loading");
    try {
      const payload = await api.loadAnalysisSession(session.session_id);
      setView(payload);
      notify("Session loaded", session.name, "success");
    } catch (error) {
      notify("Load failed", message(error), "error");
    } finally {
      setSessionPending(session.session_id, null);
    }
  }

  function startChartForSession(sessionId: string) {
    setChartDraft({ ...chartDraftSeed, sessionId });
    setSelection({ kind: "new-chart" });
  }

  async function addChart() {
    const sessionId = chartDraft.sessionId || analysis?.sessions[0]?.session_id || "";
    if (!sessionId) {
      notify("Chart blocked", "Select a session", "warning");
      return;
    }
    const preset = presets.find((item) => item.preset_id === chartDraft.presetId && item.recipe_id === chartDraft.recipeId) ?? null;
    const parameters = preset?.parameters ?? { ...chartDraft.parameters, title: chartDraft.title || chartDraft.name };
    setChartDraftPending(true);
    try {
      const diagnostics = await api.resolveAnalysisChartDiagnostics({
        template_id: chartDraft.recipeId,
        target_session_ids: [sessionId],
        parameters
      });
      if (diagnostics.status === "invalid") {
        notify("Chart blocked", diagnostics.errors.map((item) => item.message).join("; "), "warning");
        return;
      }
      const payload = await api.addAnalysisChart({
        template_id: chartDraft.recipeId,
        target_session_ids: [sessionId],
        name: chartDraft.name,
        parameters,
        preset_id: preset?.preset_id ?? null
      });
      setView(payload);
      const latest = payload.analysis.charts[payload.analysis.charts.length - 1];
      if (latest) setSelection({ kind: "chart", id: latest.chart_instance_id });
      notify("Chart added", latest?.name, "success");
    } catch (error) {
      notify("Chart failed", message(error), "error");
    } finally {
      setChartDraftPending(false);
    }
  }

  async function updateChart(chart: ChartInstance, parameters: Record<string, unknown>, presetId?: string | null) {
    setChartPending(chart.chart_instance_id, "saving");
    try {
      const payload = await api.updateAnalysisChart(chart.chart_instance_id, {
        name: String(parameters.title || chart.name),
        parameters,
        preset_id: presetId === undefined ? undefined : presetId
      });
      setView(payload);
      notify("Chart saved", chart.name, "success");
    } catch (error) {
      notify("Save failed", message(error), "error");
    } finally {
      setChartPending(chart.chart_instance_id, null);
    }
  }

  async function generateChart(chart: ChartInstance, parameters?: Record<string, unknown>, presetId?: string | null) {
    setChartPending(chart.chart_instance_id, "generating");
    try {
      let targetChart = chart;
      if (parameters) {
        const saved = await api.updateAnalysisChart(chart.chart_instance_id, {
          name: String(parameterValue(parameters, "title", chart.name) || chart.name),
          parameters,
          preset_id: presetId === undefined ? undefined : presetId
        });
        targetChart = saved.analysis.charts.find((item) => item.chart_instance_id === chart.chart_instance_id) ?? chart;
        setView(saved);
      }
      const payload = await api.generateAnalysisCharts([targetChart.chart_instance_id]);
      setView(payload);
      notify("Chart generated", chart.name, "success");
    } catch (error) {
      notify("Generate failed", message(error), "error");
    } finally {
      setChartPending(chart.chart_instance_id, null);
    }
  }

  async function removeChart(chart: ChartInstance) {
    if (!window.confirm("Remove chart?")) return;
    setChartPending(chart.chart_instance_id, "removing");
    const previousView = view;
    if (previousView) {
      setView({
        ...previousView,
        analysis: {
          ...previousView.analysis,
          charts: previousView.analysis.charts.filter((item) => item.chart_instance_id !== chart.chart_instance_id),
          review_stale: true
        }
      });
    }
    setSelection({ kind: "overview" });
    try {
      const payload = await api.removeAnalysisChart(chart.chart_instance_id);
      setView(payload);
    } catch (error) {
      if (previousView) setView(previousView);
      setSelection({ kind: "chart", id: chart.chart_instance_id });
      notify("Remove failed", message(error), "error");
    } finally {
      setChartPending(chart.chart_instance_id, null);
    }
  }

  async function savePreset(chart: ChartInstance, parameters: Record<string, unknown>, global: boolean, replaceExisting = false) {
    setPresetPending(chart.chart_instance_id, replaceExisting ? "replacing" : "saving");
    try {
      const payload = await api.saveAnalysisPreset({
        template_id: chart.recipe_id,
        display_name: chartDraft.presetName || chart.name,
        parameters,
        scope: global ? "global" : "analysis",
        replace_existing: replaceExisting
      });
      setView(payload);
      notify("Preset saved", global ? "Global" : "Analysis", "success");
    } catch (error) {
      notify("Preset failed", message(error), "error");
    } finally {
      setPresetPending(chart.chart_instance_id, null);
    }
  }

  async function updatePreset(presetId: string, displayName: string, parameters?: Record<string, unknown>, replaceExisting = false) {
    const chart = analysis?.charts.find((item) => item.preset_id === presetId);
    if (chart) setPresetPending(chart.chart_instance_id, "renaming");
    try {
      const payload = await api.updateAnalysisPreset(presetId, {
        display_name: displayName,
        parameters,
        replace_existing: replaceExisting
      });
      setView(payload);
      notify("Preset updated", displayName, "success");
    } catch (error) {
      notify("Preset failed", message(error), "error");
    } finally {
      if (chart) setPresetPending(chart.chart_instance_id, null);
    }
  }

  async function deletePreset(preset: ParameterPreset) {
    if (!window.confirm(`Delete ${preset.display_name}?`)) return;
    const affectedCharts = analysis?.charts.filter((chart) => chart.preset_id === preset.preset_id) ?? [];
    for (const chart of affectedCharts) setPresetPending(chart.chart_instance_id, "deleting");
    try {
      const payload = await api.deleteAnalysisPreset(preset.preset_id);
      setView(payload);
      notify("Preset deleted", preset.display_name, "success");
    } catch (error) {
      notify("Delete failed", message(error), "error");
    } finally {
      for (const chart of affectedCharts) setPresetPending(chart.chart_instance_id, null);
    }
  }

  async function refreshReview() {
    setReviewPending(true);
    try {
      const payload = await api.refreshAnalysisReview();
      setView(payload);
      await loadExportedPackage(payload.analysis.report_package_path);
      notify("Report evidence refreshed", payload.analysis.report_package_path ?? undefined, "success");
    } catch (error) {
      notify("Refresh failed", message(error), "error");
    } finally {
      setReviewPending(false);
    }
  }

  async function exportAnalysis() {
    setExportPending(true);
    try {
      const payload = await api.exportAnalysis();
      setView(payload);
      await refreshHistory();
      await loadExportedPackage(payload.analysis.exported_package_path);
      notify("Package exported", payload.analysis.exported_package_path ?? undefined, "success");
    } catch (error) {
      notify("Export failed", message(error), "error");
    } finally {
      setExportPending(false);
    }
  }

  async function exportWeekend() {
    setExportPending(true);
    try {
      const payload = await api.exportAnalysisWeekend();
      setView(payload);
      notify("Weekend package exported", payload.analysis.weekend_package_path ?? undefined, "success");
    } catch (error) {
      notify("Weekend export failed", message(error), "error");
    } finally {
      setExportPending(false);
    }
  }

  async function loadExportedPackage(path?: string | null) {
    if (!path) {
      setExportedPackage(null);
      return;
    }
    setPackageLoading(true);
    try {
      setExportedPackage(await api.openPackage(path));
    } catch {
      setExportedPackage(null);
    } finally {
      setPackageLoading(false);
    }
  }

  async function updateObservation(observationId: string, reviewStatus: ReviewStatus, editedText?: string | null) {
    const action: ObservationPendingAction =
      reviewStatus === "accepted" ? "accepting" : reviewStatus === "rejected" ? "rejecting" : reviewStatus === "unreviewed" ? "clearing" : "saving";
    setObservationPending(observationId, action);
    try {
      await api.updateObservationReview(observationId, reviewStatus, editedText);
      const packageView = await api.regenerateDraft();
      setExportedPackage(packageView);
      notify("Observation saved", reviewStatus, "success");
    } catch (error) {
      notify("Review failed", message(error), "error");
    } finally {
      setObservationPending(observationId, null);
    }
  }

  async function updateReportClaim(
    claim: ReportClaim,
    reviewStatus: "pending" | "accepted" | "edited" | "rejected",
    editedText?: string | null
  ) {
    const action: ObservationPendingAction =
      reviewStatus === "accepted" ? "accepting" : reviewStatus === "rejected" ? "rejecting" : reviewStatus === "pending" ? "clearing" : "saving";
    setObservationPending(claim.finding_id, action);
    try {
      let payload = await api.reviewAnalysisReportItem(claim.finding_id, {
        review_status: reviewStatus,
        evidence_fingerprint: claim.evidence_fingerprint,
        edited_text: reviewStatus === "edited" ? editedText : null
      });
      if (payload.analysis.report_freshness.review.status === "current") {
        payload = await api.regenerateAnalysisReportDraft();
      }
      setView(payload);
      await loadExportedPackage(payload.analysis.report_package_path);
      notify("Report claim saved", reviewStatus, "success");
    } catch (error) {
      notify("Review failed", message(error), "error");
    } finally {
      setObservationPending(claim.finding_id, null);
    }
  }

  async function updateReportPlan(plan: ReportPlan) {
    const evidenceFingerprint = analysis?.report_content?.evidence_fingerprint;
    if (!evidenceFingerprint) return;
    setReviewPending(true);
    try {
      let payload = await api.updateAnalysisReportPlan(plan, evidenceFingerprint);
      if (payload.analysis.report_freshness.review.status === "current") {
        payload = await api.regenerateAnalysisReportDraft();
      }
      setView(payload);
      await loadExportedPackage(payload.analysis.report_package_path);
      notify("Report order saved", undefined, "success");
    } catch (error) {
      notify("Report update failed", message(error), "error");
    } finally {
      setReviewPending(false);
    }
  }

  async function updatePublication(plan: PublicationPlan, editorial: PublicationEditorial) {
    const evidenceFingerprint = analysis?.report_content?.evidence_fingerprint;
    if (!evidenceFingerprint) return;
    setReviewPending(true);
    try {
      let payload = await api.updateAnalysisPublication(plan, editorial, evidenceFingerprint);
      if (payload.analysis.report_freshness.review.status === "current") {
        payload = await api.regenerateAnalysisReportDraft();
      }
      setView(payload);
      await loadExportedPackage(payload.analysis.report_package_path);
      notify("Publication story saved", undefined, "success");
    } catch (error) {
      notify("Publication update failed", message(error), "error");
    } finally {
      setReviewPending(false);
    }
  }

  return (
    <div className="grid gap-4">
      <AnalysisHeader
        analysis={analysis}
        pendingAction={analysisPending}
        onNew={() => setNewAnalysisOpen(true)}
        onOpen={openAnalysisFromPicker}
        onSave={saveAnalysis}
      />

      <div className="grid gap-4">
        {initialLoading && <LoadingBlock label="Loading Analysis" />}
        {!initialLoading && selection.kind === "overview" && (
          <Overview
            analysis={analysis}
            recipes={view?.recipes ?? []}
            staleCharts={staleCharts.length}
            selectSession={(id) => setSelection({ kind: "session", id })}
            selectChart={(id) => setSelection({ kind: "chart", id })}
            addSession={() => setSelection({ kind: "new-session" })}
            addChart={() => setSelection({ kind: "new-chart" })}
          />
        )}
        {selection.kind === "new-session" && (
          <SessionDraftEditor draft={sessionDraft} setDraft={setSessionDraft} addSession={addSession} disabled={!analysis} pending={sessionDraftPending} />
        )}
        {selectedSession && (
          <SessionEditor
            session={selectedSession}
            charts={analysis?.charts ?? []}
            recipes={view?.recipes ?? []}
            loadSession={loadSession}
            removeSession={removeSession}
            selectChart={(id) => setSelection({ kind: "chart", id })}
            addChart={() => startChartForSession(selectedSession.session_id)}
            pendingAction={pendingSessionActions[selectedSession.session_id] ?? null}
          />
        )}
        {selection.kind === "new-chart" && analysis && view && (
          <ChartDraftEditor
            draft={chartDraft}
            setDraft={setChartDraft}
            sessions={analysis.sessions}
            recipes={view.recipes}
            presets={presets.filter((preset) => preset.recipe_id === chartDraft.recipeId)}
            schemaFields={selectedRecipe?.parameter_schema.fields ?? []}
            addChart={addChart}
            pending={chartDraftPending}
          />
        )}
        {selectedChart && (
          <ChartEditor
            chart={selectedChart}
            sessions={analysis?.sessions ?? []}
            schemaFields={selectedSchema?.fields ?? []}
            presets={presets.filter((preset) => preset.recipe_id === selectedChart.recipe_id)}
            updateChart={updateChart}
            generateChart={generateChart}
            removeChart={removeChart}
            savePreset={savePreset}
            updatePreset={updatePreset}
            deletePreset={deletePreset}
            presetName={chartDraft.presetName}
            setPresetName={(presetName) => setChartDraft((current) => ({ ...current, presetName }))}
            saveGlobal={chartDraft.saveGlobal}
            setSaveGlobal={(saveGlobal) => setChartDraft((current) => ({ ...current, saveGlobal }))}
            openArtifact={openArtifact}
            pendingAction={pendingChartActions[selectedChart.chart_instance_id] ?? null}
            presetPendingAction={pendingPresetActions[selectedChart.chart_instance_id] ?? null}
          />
        )}
        {selection.kind === "playback" && analysis && (
          <PlaybackExplorer
            sessions={analysis.sessions}
          />
        )}
        {selection.kind === "scope" && analysis && <ReportScope analysis={analysis} />}
        {selection.kind === "story" && (analysis?.weekend_synthesis ? <WeekendRecordPanel analysis={analysis} view="story" /> : <StoryEditor analysis={analysis} savePublication={updatePublication} pending={reviewPending} />)}
        {selection.kind === "evidence" && (analysis?.weekend_synthesis ? <WeekendRecordPanel analysis={analysis} view="evidence" /> : <ReviewEditor analysis={analysis} packageView={exportedPackage} refreshReview={refreshReview} updateObservation={updateObservation} updateReportClaim={updateReportClaim} updateReportPlan={updateReportPlan} pending={reviewPending} observationPendingActions={pendingObservationActions} />)}
        {selection.kind === "preview" && (analysis?.weekend_synthesis ? <WeekendRecordPanel analysis={analysis} view="preview" /> : <PublicationPreview analysis={analysis} packageView={exportedPackage} packageLoading={packageLoading} />)}
        {selection.kind === "export" && (analysis?.weekend_synthesis ? <WeekendRecordPanel analysis={analysis} view="export" exportWeekend={exportWeekend} pending={exportPending} /> : <ExportEditor analysis={analysis} packageView={exportedPackage} exportAnalysis={exportAnalysis} openArtifact={openArtifact} pending={exportPending} packageLoading={packageLoading} />)}
      </div>
      <Dialog open={newAnalysisOpen} onOpenChange={setNewAnalysisOpen} title="New Analysis">
        <div className="grid gap-3">
          <Field label="Name" value={analysisName} onChange={(event) => setAnalysisName(event.target.value)} />
          <Field label="Directory path" value={analysisPath} onChange={(event) => setAnalysisPath(event.target.value)} />
        </div>
        <div className="flex flex-wrap justify-end gap-2">
          <Button onClick={() => setNewAnalysisOpen(false)}>Cancel</Button>
          <Button variant="primary" icon={<FilePlus2 className="h-4 w-4" />} onClick={createAnalysis} loading={analysisPending === "creating"}>
            Create
          </Button>
        </div>
      </Dialog>
      <Dialog open={openAnalysisOpen} onOpenChange={setOpenAnalysisOpen} title="Open Analysis">
        <div className="grid gap-3">
          <Field label="Directory path" value={analysisPath} onChange={(event) => setAnalysisPath(event.target.value)} />
        </div>
        <div className="flex flex-wrap justify-end gap-2">
          <Button onClick={() => setOpenAnalysisOpen(false)}>Cancel</Button>
          <Button variant="primary" icon={<FolderOpen className="h-4 w-4" />} onClick={() => openAnalysis()} loading={analysisPending === "opening"}>
            Open
          </Button>
        </div>
      </Dialog>
    </div>
  );
}

function AnalysisHeader({
  analysis,
  pendingAction,
  onNew,
  onOpen,
  onSave
}: {
  analysis: AnalysisView["analysis"] | null;
  pendingAction: AnalysisPendingAction | null;
  onNew: () => void;
  onOpen: () => void;
  onSave: () => void;
}) {
  const pendingLabel =
    pendingAction === "creating" ? "Creating"
      : pendingAction === "opening" ? "Opening"
        : pendingAction === "saving" ? "Saving"
          : null;

  return (
    <header className="flex min-w-0 flex-wrap items-center justify-between gap-3 border-b border-line pb-3">
      <div className="grid min-w-0 gap-1">
        <div className="flex min-w-0 flex-wrap items-center gap-2">
          <h1 className="min-w-0 break-words text-lg font-semibold text-ink">{analysis?.name ?? "No analysis open"}</h1>
          {pendingLabel && (
            <span className="inline-flex h-7 items-center gap-2 rounded-full border border-line bg-slate-50 px-2.5 text-xs font-semibold text-muted">
              <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
              {pendingLabel}
            </span>
          )}
        </div>
        <p className="min-w-0 truncate text-sm text-muted">
          {analysis ? `${analysis.sessions.length} sessions · ${analysis.charts.length} charts` : "Create or open an analysis"}
        </p>
      </div>
      <div className="flex flex-wrap justify-end gap-2">
        <Button icon={<FilePlus2 className="h-4 w-4" />} onClick={onNew} disabled={pendingAction !== null}>
          New
        </Button>
        <Button icon={<FolderOpen className="h-4 w-4" />} onClick={onOpen} disabled={pendingAction !== null} loading={pendingAction === "opening"}>
          Open
        </Button>
        <Button icon={<Save className="h-4 w-4" />} onClick={onSave} disabled={!analysis || pendingAction !== null} loading={pendingAction === "saving"}>
          Save
        </Button>
      </div>
    </header>
  );
}

function AnalysisSidebar({
  analysis,
  selection,
  setSelection,
  sessionsOpen,
  setSessionsOpen,
  chartsOpen,
  setChartsOpen,
  collapsed
}: {
  analysis: AnalysisView["analysis"] | null;
  selection: AnalysisSelection;
  setSelection: (selection: AnalysisSelection) => void;
  sessionsOpen: boolean;
  setSessionsOpen: (open: boolean) => void;
  chartsOpen: boolean;
  setChartsOpen: (open: boolean) => void;
  collapsed: boolean;
}) {
  return (
    <nav className="grid gap-2">
      <div className="hidden gap-2 lg:grid">
        <OutlineButton
          active={selection.kind === "overview"}
          label={analysis?.name ?? "Overview"}
          icon={<BarChart3 className="h-4 w-4" />}
          onClick={() => setSelection({ kind: "overview" })}
          collapsed={collapsed}
        />

        <div className="mt-2 grid gap-1">
          <GroupLabel
            label="Sessions"
            count={analysis?.sessions.length ?? 0}
            open={sessionsOpen}
            onToggle={() => setSessionsOpen(!sessionsOpen)}
            collapsed={collapsed}
          />
          {sessionsOpen && (
            <>
              {analysis?.sessions.map((session) => (
                <OutlineButton
                  key={session.session_id}
                  active={selection.kind === "session" && selection.id === session.session_id}
                  label={session.name}
                  status={session.load_state}
                  icon={<BarChart3 className="h-4 w-4" />}
                  onClick={() => setSelection({ kind: "session", id: session.session_id })}
                  collapsed={collapsed}
                />
              ))}
              <OutlineButton
                active={selection.kind === "new-session"}
                label="Add Session"
                icon={<Plus className="h-4 w-4" />}
                onClick={() => setSelection({ kind: "new-session" })}
                collapsed={collapsed}
              />
            </>
          )}
        </div>

        <div className="mt-2 grid gap-1">
          <GroupLabel
            label="Charts"
            count={analysis?.charts.length ?? 0}
            open={chartsOpen}
            onToggle={() => setChartsOpen(!chartsOpen)}
            collapsed={collapsed}
          />
          {chartsOpen && (
            <>
              {analysis?.charts.map((chart) => (
                <OutlineButton
                  key={chart.chart_instance_id}
                  active={selection.kind === "chart" && selection.id === chart.chart_instance_id}
                  label={chart.name}
                  status={chart.generation_state}
                  icon={<LineChart className="h-4 w-4" />}
                  onClick={() => setSelection({ kind: "chart", id: chart.chart_instance_id })}
                  collapsed={collapsed}
                />
              ))}
              <OutlineButton
                active={selection.kind === "new-chart"}
                label="Add Chart"
                icon={<Plus className="h-4 w-4" />}
                onClick={() => setSelection({ kind: "new-chart" })}
                disabled={!analysis || analysis.sessions.length === 0}
                collapsed={collapsed}
              />
            </>
          )}
        </div>
      </div>

      <div className="grid gap-1 lg:hidden" aria-label="Analysis workspace navigation">
        <div className="flex gap-1 overflow-x-auto pb-1">
          <div className="min-w-32">
            <OutlineButton active={selection.kind === "overview"} label="Overview" icon={<BarChart3 className="h-4 w-4" />} onClick={() => setSelection({ kind: "overview" })} collapsed={false} />
          </div>
          {analysis?.sessions.map((session) => (
            <div key={session.session_id} className="min-w-44">
              <OutlineButton active={selection.kind === "session" && selection.id === session.session_id} label={session.name} status={session.load_state} icon={<BarChart3 className="h-4 w-4" />} onClick={() => setSelection({ kind: "session", id: session.session_id })} collapsed={false} />
            </div>
          ))}
          <div className="min-w-32">
            <OutlineButton active={selection.kind === "new-session"} label="Add Session" icon={<Plus className="h-4 w-4" />} onClick={() => setSelection({ kind: "new-session" })} collapsed={false} />
          </div>
        </div>
        <div className="flex gap-1 overflow-x-auto pb-1">
          {analysis?.charts.map((chart) => (
            <div key={chart.chart_instance_id} className="min-w-40">
              <OutlineButton active={selection.kind === "chart" && selection.id === chart.chart_instance_id} label={chart.name} status={chart.generation_state} icon={<LineChart className="h-4 w-4" />} onClick={() => setSelection({ kind: "chart", id: chart.chart_instance_id })} collapsed={false} />
            </div>
          ))}
          <div className="min-w-32">
            <OutlineButton active={selection.kind === "new-chart"} label="Add Chart" icon={<Plus className="h-4 w-4" />} onClick={() => setSelection({ kind: "new-chart" })} disabled={!analysis || analysis.sessions.length === 0} collapsed={false} />
          </div>
          {analysis?.sessions.some((session) => session.load_state === "loaded" && ["race", "r"].includes(session.session.session.toLowerCase())) && (
            <div className="min-w-36">
              <OutlineButton active={selection.kind === "playback"} label="Race Playback" icon={<MapIcon className="h-4 w-4" />} onClick={() => setSelection({ kind: "playback" })} collapsed={false} />
            </div>
          )}
        </div>
      </div>

      <div className="grid grid-cols-5 gap-1 lg:mt-2 lg:grid-cols-1">
        {analysis?.sessions.some((session) => session.load_state === "loaded" && ["race", "r"].includes(session.session.session.toLowerCase())) && <div className="hidden lg:block">
          <OutlineButton
            active={selection.kind === "playback"}
            label="Race Playback"
            icon={<MapIcon className="h-4 w-4" />}
            onClick={() => setSelection({ kind: "playback" })}
            disabled={!analysis || !analysis.sessions.some((session) => session.load_state === "loaded")}
            collapsed={collapsed}
          />
        </div>}
        <OutlineButton active={selection.kind === "scope"} label="Scope" status={analysis?.report_freshness?.evidence?.status} icon={<BarChart3 className="h-4 w-4" />} onClick={() => setSelection({ kind: "scope" })} disabled={!analysis} collapsed={collapsed} />
        <OutlineButton
          active={selection.kind === "evidence"}
          label="Findings"
          status={analysis?.weekend_synthesis ? "current" : analysis?.review_stale ? "stale" : undefined}
          icon={<ClipboardCheck className="h-4 w-4" />}
          onClick={() => setSelection({ kind: "evidence" })}
          disabled={!analysis}
          collapsed={collapsed}
        />
        <OutlineButton
          active={selection.kind === "story"}
          label="Story"
          status={analysis?.weekend_synthesis ? (analysis.weekend_synthesis.readiness.ready ? "ready" : "blocked") : analysis?.report_content?.publication_readiness.state}
          icon={<Edit3 className="h-4 w-4" />}
          onClick={() => setSelection({ kind: "story" })}
          disabled={!analysis}
          collapsed={collapsed}
        />
        <OutlineButton
          active={selection.kind === "preview"}
          label="Preview"
          status={analysis?.weekend_synthesis ? (analysis.weekend_synthesis.readiness.ready ? "ready" : "blocked") : analysis?.report_freshness?.publication?.status}
          icon={<Image className="h-4 w-4" />}
          onClick={() => setSelection({ kind: "preview" })}
          disabled={!analysis}
          collapsed={collapsed}
        />
        <OutlineButton
          active={selection.kind === "export"}
          label="Export"
          icon={<Download className="h-4 w-4" />}
          onClick={() => setSelection({ kind: "export" })}
          disabled={!analysis}
          collapsed={collapsed}
        />
      </div>
    </nav>
  );
}

function Overview({ analysis, recipes, staleCharts, selectSession, selectChart, addSession, addChart }: { analysis: AnalysisView["analysis"] | null; recipes: AnalysisView["recipes"]; staleCharts: number; selectSession: (id: string) => void; selectChart: (id: string) => void; addSession: () => void; addChart: () => void }) {
  const sessions = analysis?.sessions ?? [];
  const charts = analysis?.charts ?? [];
  const eventMetadata = useSessionEventMetadata(sessions);
  const generated = charts.filter((chart) => chart.generation_state === "generated").length;
  return <div className="grid gap-4">
    <section className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-line bg-panel px-4 py-3">
      <div className="flex flex-wrap items-center gap-x-5 gap-y-2 text-sm text-muted">
        <span><strong className="font-semibold text-ink">{sessions.length}</strong> sessions</span>
        <span><strong className="font-semibold text-ink">{charts.length}</strong> charts</span>
        <span><strong className="font-semibold text-ink">{generated}</strong> generated</span>
        {staleCharts > 0 && <span className="font-semibold text-amber-700">{staleCharts} stale</span>}
      </div>
      {analysis?.updated_at && <span className="text-xs text-muted">Saved {formatCompactDateTime(analysis.updated_at)}</span>}
    </section>

    <OverviewSection title="Sessions" count={sessions.length} action={<Button icon={<Plus className="h-4 w-4" />} onClick={addSession}>Add session</Button>}>
      {sessions.length > 0 ? <div className="grid gap-3 lg:grid-cols-2 2xl:grid-cols-3">{sessions.map((session) => <SessionSummaryCard key={session.session_id} session={session} event={eventMetadata[sessionEventKey(session)]} onClick={() => selectSession(session.session_id)} />)}</div> : <EmptyOverviewCard icon={<CalendarDays className="h-6 w-6" />} label="No sessions" action="Add a session to begin" onClick={addSession} />}
    </OverviewSection>

    <OverviewSection title="Charts" count={charts.length} action={<Button icon={<Plus className="h-4 w-4" />} onClick={addChart} disabled={sessions.length === 0}>Add chart</Button>}>
      {charts.length > 0 ? <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">{charts.map((chart) => <AnalysisChartCard key={chart.chart_instance_id} chart={chart} recipe={recipes.find((recipe) => recipe.recipe_id === chart.recipe_id)} session={sessions.find((session) => chart.target_session_ids.includes(session.session_id))} onClick={() => selectChart(chart.chart_instance_id)} />)}</div> : <EmptyOverviewCard icon={<LineChart className="h-6 w-6" />} label="No charts" action={sessions.length > 0 ? "Add the first chart" : "Add a session first"} onClick={sessions.length > 0 ? addChart : addSession} />}
    </OverviewSection>

    {analysis && <details className="rounded-lg border border-line bg-panel px-4 py-3"><summary className="cursor-pointer text-sm font-semibold text-ink">Analysis details</summary><dl className="mt-3 grid gap-3 sm:grid-cols-2"><Metric label="Analysis directory" value={compactPath(analysis.root_path)} /><Metric label="Export package" value={analysis.exported_package_path ? compactPath(analysis.exported_package_path) : "Not exported"} /></dl></details>}
  </div>;
}

function SessionDraftEditor({ draft, setDraft, addSession, disabled, pending }: { draft: typeof defaultSession; setDraft: (draft: typeof defaultSession) => void; addSession: () => void; disabled: boolean; pending: boolean }) {
  const [events, setEvents] = useState<EventCatalogEvent[]>([]);
  const [catalogLoading, setCatalogLoading] = useState(false);
  const [catalogUnavailable, setCatalogUnavailable] = useState(false);
  const [advancedOpen, setAdvancedOpen] = useState(false);
  const [eventFilter, setEventFilter] = useState("");

  useEffect(() => {
    let active = true;
    setCatalogLoading(true);
    setCatalogUnavailable(false);
    api.getAnalysisEvents(draft.season)
      .then((payload) => {
        if (!active) return;
        const values = payload.flatMap((schedule) => schedule.events.map((event) => ({ ...event, season: event.season ?? schedule.season })));
        setEvents(values);
        setCatalogUnavailable(values.length === 0);
      })
      .catch(() => {
        if (!active) return;
        setEvents([]);
        setCatalogUnavailable(true);
      })
      .finally(() => active && setCatalogLoading(false));
    return () => { active = false; };
  }, [draft.season]);

  const selectedEvent = events.find((item) => (item.event_name ?? item.event) === draft.event || item.event === draft.event) ?? null;
  const availableSessions = (selectedEvent?.sessions ?? []).map((item) => typeof item === "string" ? { name: item, session_type: sessionCategory(item), starts_at: null } : item);
  const years = Array.from({ length: 10 }, (_, index) => new Date().getFullYear() - index);
  const visibleEvents = events.filter((event) => `${event.event_name ?? event.event ?? ""} ${event.location ?? ""} ${event.country ?? ""}`.toLowerCase().includes(eventFilter.trim().toLowerCase()));
  const groupedEvents = groupEventsByMonth(visibleEvents);
  return (
    <Panel title="Add Session">
      <div className="grid gap-5">
        <section className="grid gap-3">
          <StepHeading number="1" title="Choose a season" />
          <div className="flex gap-2 overflow-x-auto pb-1">
            {years.map((year) => <button key={year} type="button" aria-pressed={year === draft.season} className={choiceButton(year === draft.season)} onClick={() => { setEventFilter(""); setDraft({ ...draft, season: year, event: "", session: "" }); }}>{year}</button>)}
          </div>
        </section>

        <div className="grid gap-4 lg:grid-cols-[minmax(21rem,0.9fr)_minmax(28rem,1.1fr)] lg:items-start">
          <section className="overflow-hidden rounded-xl border border-line bg-slate-50/60">
            <div className="grid gap-3 border-b border-line bg-panel p-4">
              <StepHeading number="2" title="Choose a Grand Prix" />
              <div className="relative">
                <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" />
                <input className="w-full rounded-md border border-line bg-panel py-2 pl-9 pr-3 text-sm outline-none focus:border-brand focus:ring-2 focus:ring-teal-100" value={eventFilter} onChange={(event) => setEventFilter(event.target.value)} placeholder="Search events, cities or countries" disabled={catalogLoading} />
              </div>
            </div>
            {catalogLoading ? <div className="p-4"><LoadingProgress label={`Loading ${draft.season} calendar`} detail="Fetching events and available sessions" /></div> : groupedEvents.length > 0 ? (
              <div className="max-h-[34rem] overflow-y-auto p-3">
                {groupedEvents.map(([month, monthEvents]) => <section key={month} className="mb-4 last:mb-0">
                  <h3 className="sticky top-0 z-10 mb-2 bg-slate-50/95 px-1 py-1 text-xs font-semibold uppercase tracking-wide text-muted backdrop-blur">{month}</h3>
                  <div className="grid gap-2">
                    {monthEvents.map((event) => {
                      const name = event.event_name ?? event.event ?? "Unnamed event";
                      const active = selectedEvent === event;
                      const code = event.country_code ?? countryCode(event.country);
                      return <button key={`${event.season}-${event.round_number ?? name}`} type="button" aria-pressed={active} className={cn("grid min-h-24 grid-cols-[auto_minmax(0,1fr)_auto] items-center gap-3 rounded-lg border p-3 text-left transition hover:border-brand/50 hover:bg-panel hover:shadow-sm", active ? "border-brand bg-teal-50 ring-1 ring-brand/20" : "border-line bg-panel/80")} onClick={() => setDraft({ ...draft, event: name, session: "" })}>
                        <CountryFlag code={code} country={event.country} />
                        <span className="grid min-w-0 gap-1">
                          <span className="truncate font-semibold text-ink">{name}</span>
                          <span className="truncate text-xs text-muted">{event.round_number ? `Round ${event.round_number} · ` : ""}{eventLocation(event)}</span>
                          <span className="flex items-center gap-1.5 text-xs font-medium text-slate-600"><CalendarDays className="h-3.5 w-3.5" />{formatWeekendRange(event)}</span>
                        </span>
                        <span className="grid justify-items-end gap-2">
                          {isSprintWeekend(event.event_format) && <span className="text-[0.7rem] font-semibold uppercase tracking-wide text-amber-700">Sprint</span>}
                          <ChevronRight className={cn("h-4 w-4", active ? "text-brand" : "text-slate-400")} />
                        </span>
                      </button>;
                    })}
                  </div>
                </section>)}
              </div>
            ) : <div className="p-4 text-sm text-muted">{catalogUnavailable ? "Calendar unavailable. Use manual event details in Advanced settings." : eventFilter ? "No events match this search." : "No events found for this season."}</div>}
          </section>

          <section className="min-h-[34rem] rounded-xl border border-line bg-panel p-5">
            {selectedEvent ? <div className="grid gap-5">
              <header className="grid grid-cols-[auto_minmax(0,1fr)] gap-4 border-b border-line pb-5">
                <CountryFlag code={selectedEvent.country_code ?? countryCode(selectedEvent.country)} country={selectedEvent.country} large />
                <div className="grid min-w-0 gap-1">
                  <span className="text-xs font-semibold uppercase tracking-wide text-brand">{selectedEvent.round_number ? `Round ${selectedEvent.round_number}` : `${draft.season} season`}</span>
                  <h2 className="text-xl font-semibold text-ink">{selectedEvent.event_name ?? selectedEvent.event}</h2>
                  <span className="flex items-center gap-1.5 text-sm text-muted"><MapPin className="h-4 w-4" />{eventLocation(selectedEvent)}</span>
                  <span className="flex items-center gap-1.5 text-sm text-muted"><CalendarDays className="h-4 w-4" />{formatWeekendRange(selectedEvent)} · {formatEventFormat(selectedEvent.event_format)}</span>
                </div>
              </header>
              <div className="grid gap-3">
                <StepHeading number="3" title="Choose a session" />
                {availableSessions.length > 0 ? <div className="grid gap-2">{availableSessions.map((session) => <button key={session.name} type="button" aria-pressed={draft.session === session.name} className={cn("grid min-h-16 grid-cols-[auto_minmax(0,1fr)_auto] items-center gap-3 rounded-lg border px-4 py-3 text-left transition hover:border-brand/50", draft.session === session.name ? "border-brand bg-teal-50 text-brand ring-1 ring-brand/20" : "border-line bg-panel text-ink")} onClick={() => setDraft({ ...draft, session: session.name })}><SessionIcon session={session.name} /><span className="grid min-w-0"><span className="font-semibold">{session.name}</span><span className="text-xs capitalize text-muted">{session.session_type?.replaceAll("_", " ") ?? sessionCategory(session.name)}</span></span><span className="flex items-center gap-1.5 text-right text-xs text-muted"><Clock3 className="h-3.5 w-3.5" />{formatSessionStart(session.starts_at)}</span></button>)}</div> : <p className="text-sm text-muted">No sessions are listed for this event.</p>}
              </div>
            </div> : <div className="grid min-h-[30rem] place-items-center text-center"><div className="grid max-w-xs justify-items-center gap-3"><span className="grid h-14 w-14 place-items-center rounded-full bg-slate-100 text-slate-500"><CalendarDays className="h-6 w-6" /></span><h2 className="font-semibold text-ink">Select a Grand Prix</h2><p className="text-sm text-muted">Choose an event from the calendar to inspect its weekend and available sessions.</p></div></div>}
          </section>
        </div>

        <button type="button" className="flex items-center gap-2 justify-self-start text-sm font-medium text-muted hover:text-ink" onClick={() => setAdvancedOpen((value) => !value)}><Settings2 className="h-4 w-4" />Advanced settings<ChevronDown className={cn("h-4 w-4 transition", advancedOpen && "rotate-180")} /></button>
        {advancedOpen && <div className="grid gap-3 rounded-lg border border-line bg-slate-50/70 p-4 md:grid-cols-2">
          <Field label="Season override" type="number" value={draft.season} onChange={(event) => setDraft({ ...draft, season: Number(event.target.value) })} />
          <Field label="Event override" value={draft.event} onChange={(event) => setDraft({ ...draft, event: event.target.value })} />
          <Field label="Session override" value={draft.session} onChange={(event) => setDraft({ ...draft, session: event.target.value })} />
          <TextAreaField label="Drivers (ALL or codes)" value={draft.drivers} onChange={(event) => setDraft({ ...draft, drivers: event.target.value })} />
          <div className="grid gap-2"><span className="text-sm font-medium text-ink">Data source</span><div className="flex gap-2">{(["fastf1", "local"] as const).map((source) => <button key={source} type="button" className={choiceButton(source === draft.dataSource)} onClick={() => setDraft({ ...draft, dataSource: source })}>{source === "fastf1" ? "FastF1" : "Local dataset"}</button>)}</div></div>
          {draft.dataSource === "local" ? <Field label="Local dataset" value={draft.localDatasetPath} onChange={(event) => setDraft({ ...draft, localDatasetPath: event.target.value })} /> : <><Field label="Cache directory" value={draft.cacheDirectory} onChange={(event) => setDraft({ ...draft, cacheDirectory: event.target.value })} /><SelectField label="Cache mode" value={draft.cacheMode} onValueChange={(value) => setDraft({ ...draft, cacheMode: value as "cache-or-fetch" | "cache-only" })} options={[{ value: "cache-or-fetch", label: "Cache or fetch" }, { value: "cache-only", label: "Cache only" }]} /></>}
        </div>}
        {pending && <LoadingProgress label="Loading session data" detail="Fetching timing, telemetry and driver information" />}
        <div className="sticky bottom-0 z-20 flex flex-wrap items-center justify-between gap-4 border-t border-line bg-panel/95 py-4 backdrop-blur">
          <div className="grid gap-1"><span className="text-xs font-semibold uppercase tracking-wide text-muted">Selection</span><span className="text-sm font-semibold text-ink">{draft.event && draft.session ? `${draft.season} ${draft.event} · ${draft.session}` : "Choose an event and session"}</span><span className="text-xs text-muted">{draft.drivers.trim() || "No drivers"} · {draft.dataSource === "fastf1" ? "FastF1" : "Local dataset"}</span></div>
          <Button variant="primary" icon={<Plus className="h-4 w-4" />} onClick={addSession} disabled={disabled || !draft.event.trim() || !draft.session.trim()} loading={pending}>Add session</Button>
        </div>
      </div>
    </Panel>
  );
}

function SessionEditor({ session, charts, recipes, loadSession, removeSession, selectChart, addChart, pendingAction }: { session: AnalysisSession; charts: ChartInstance[]; recipes: AnalysisView["recipes"]; loadSession: (session: AnalysisSession) => void; removeSession: (session: AnalysisSession) => void; selectChart: (id: string) => void; addChart: () => void; pendingAction: SessionPendingAction | null }) {
  const loading = pendingAction === "loading";
  const removing = pendingAction === "removing";
  const eventMetadata = useSessionEventMetadata([session])[sessionEventKey(session)];
  const eventSession = eventMetadata?.sessions.map((item) => typeof item === "string" ? { name: item, starts_at: null } : item).find((item) => item.name.toLowerCase() === session.session.session.toLowerCase());
  const dependentCharts = charts.filter((chart) => chart.target_session_ids.includes(session.session_id));
  const groups = groupedDriverOptions(session.drivers, session.driver_details, "");
  const coverage = session.snapshot?.coverage ?? {};
  const facts = session.snapshot?.session_facts ?? {};
  const result = session.snapshot?.session_result;
  const roundNumber = facts.round_number ?? eventMetadata?.round_number;
  const location = eventMetadata ? eventLocation(eventMetadata) : null;
  return <div className="grid gap-4">
    <Panel>
      <header className="flex flex-wrap items-start justify-between gap-4 border-b border-line pb-4">
        <div className="flex min-w-0 items-center gap-4">
          <CountryFlag code={eventMetadata?.country_code ?? countryCode(eventMetadata?.country)} country={eventMetadata?.country} large />
          <SessionIcon session={session.session.session} />
          <div className="grid min-w-0 gap-1">
            <span className="text-xs font-semibold uppercase tracking-wide text-brand">{roundNumber ? `Round ${roundNumber} · ` : ""}{session.session.season} season</span>
            <h2 className="truncate text-xl font-semibold text-ink">{session.session.event}</h2>
            <span className="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-muted"><strong className="font-semibold text-ink">{session.session.session}</strong>{eventSession?.starts_at && <span className="flex items-center gap-1"><Clock3 className="h-3.5 w-3.5" />{formatSessionStart(eventSession.starts_at)}</span>}</span>
            {location && <span className="flex items-center gap-1 text-sm text-muted"><MapPin className="h-3.5 w-3.5" />{location}</span>}
          </div>
        </div>
        <div className="flex items-center gap-2">
          <StatusBadge value={session.load_state} />
          <Button variant="primary" icon={<RefreshCw className="h-4 w-4" />} onClick={() => loadSession(session)} loading={loading} disabled={removing}>{session.load_state === "loaded" ? "Reload" : "Load"}</Button>
          <details className="relative"><summary className="grid h-9 w-9 cursor-pointer list-none place-items-center rounded-md border border-line bg-panel text-ink hover:bg-slate-100" aria-label="Session actions"><Ellipsis className="h-4 w-4" /></summary><div className="absolute right-0 z-20 mt-2 w-44 rounded-md border border-line bg-panel p-1 shadow-lg"><button type="button" className="flex w-full items-center gap-2 rounded px-3 py-2 text-left text-sm font-medium text-danger hover:bg-red-50 disabled:opacity-50" onClick={() => removeSession(session)} disabled={loading || removing}><Trash2 className="h-4 w-4" />{removing ? "Removing" : "Remove session"}</button></div></details>
        </div>
      </header>
      {loading && <div className="mt-4"><LoadingProgress label="Loading session" detail="Retrieving timing, telemetry and driver data" /></div>}
      {session.errors.length > 0 && <div className="mt-4"><ErrorList errors={session.errors} /></div>}
    </Panel>

    <Panel title="Data" actions={<span className="text-xs text-muted">{session.snapshot ? formatCompactDateTime(session.snapshot.created_at) : "Not loaded"}</span>}>
      <div className="grid gap-2 sm:grid-cols-3 xl:grid-cols-5">
        <CoverageItem label="Laps" value={coverage.laps} />
        <CoverageItem label="Timing" value={coverage.timing} />
        <CoverageItem label="Telemetry" value={coverage.telemetry} />
        <CoverageItem label="Weather" value={coverage.weather} />
        <CoverageItem label="Track map" value={coverage.track_geometry} />
      </div>
      {session.snapshot && <div className="mt-4 grid gap-3 border-t border-line pt-4 sm:grid-cols-2 xl:grid-cols-5">
        <SessionFact label="Circuit" value={facts.track_length_km ? `${facts.track_length_km.toFixed(2)} km${facts.corner_count ? ` · ${facts.corner_count} corners` : ""}` : facts.corner_count ? `${facts.corner_count} corners` : "—"} />
        <SessionFact label="Conditions" value={facts.conditions ?? "Unknown"} />
        <SessionFact label="Air" value={formatTemperatureRange(facts.air_temp_min_c, facts.air_temp_max_c)} />
        <SessionFact label="Track" value={formatTemperatureRange(facts.track_temp_min_c, facts.track_temp_max_c)} />
        <SessionFact label="Interruptions" value={facts.interruptions?.length ? facts.interruptions.join(" · ") : "None recorded"} />
      </div>}
    </Panel>

    <SessionResultPanel result={result} details={session.driver_details} season={session.session.season} />

    <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_minmax(24rem,0.85fr)] xl:items-start">
      <Panel title="Drivers" actions={<span className="text-xs text-muted">{session.drivers.length} drivers · {groups.length} teams</span>}>
        {groups.length > 0 ? <div className="grid gap-5">{groups.map((group) => <StaticDriverTeamGroup key={group.team} group={group} details={session.driver_details} season={session.session.season} />)}</div> : <p className="text-sm text-muted">Driver roster becomes available after loading.</p>}
      </Panel>
      <Panel title="Charts" actions={<Button icon={<Plus className="h-4 w-4" />} onClick={addChart} disabled={session.load_state !== "loaded"}>Add chart</Button>}>
        {dependentCharts.length > 0 ? <div className="grid gap-3">{dependentCharts.map((chart) => <AnalysisChartCard key={chart.chart_instance_id} chart={chart} recipe={recipes.find((recipe) => recipe.recipe_id === chart.recipe_id)} session={session} compact onClick={() => selectChart(chart.chart_instance_id)} />)}</div> : <EmptyOverviewCard icon={<LineChart className="h-6 w-6" />} label="No charts use this session" action="Add a chart" onClick={addChart} disabled={session.load_state !== "loaded"} />}
      </Panel>
    </div>

    <details className="rounded-lg border border-line bg-panel px-4 py-3"><summary className="cursor-pointer text-sm font-semibold text-ink">Technical details</summary><dl className="mt-3 grid gap-3 sm:grid-cols-2 xl:grid-cols-3"><Metric label="Source" value={session.snapshot?.source_type === "fixture" ? "Local dataset" : "FastF1"} /><Metric label="Cache mode" value={session.snapshot?.cache_mode ?? session.data_cache.mode} /><Metric label="Cache directory" value={compactPath(session.data_cache.directory)} /><Metric label="Snapshot" value={session.snapshot?.snapshot_id ?? "None"} /><Metric label="Dataset hash" value={session.snapshot?.dataset_hash.slice(0, 12) ?? "None"} /><Metric label="Dataset" value={session.snapshot?.dataset_path ? compactPath(session.snapshot.dataset_path) : "None"} /></dl></details>
  </div>;
}

function ChartDraftEditor({
  draft,
  setDraft,
  sessions,
  recipes,
  presets,
  schemaFields,
  addChart,
  pending
}: {
  draft: typeof chartDraftSeed;
  setDraft: (draft: typeof chartDraftSeed) => void;
  sessions: AnalysisSession[];
  recipes: AnalysisView["recipes"];
  presets: ParameterPreset[];
  schemaFields: ParameterField[];
  addChart: () => void;
  pending: boolean;
}) {
  const selectedRecipe = recipes.find((recipe) => recipe.recipe_id === draft.recipeId);
  const selectedSession = sessions.find((session) => session.session_id === draft.sessionId);
  const sessionDrivers = selectedSession?.drivers ?? [];
  const sessionDriverDetails = selectedSession?.driver_details ?? [];
  const sessionTeams = selectedSession?.available_teams ?? [];
  const [advancedOpen, setAdvancedOpen] = useState(false);
  const [diagnostics, setDiagnostics] = useState<ParameterDiagnostics | null>(null);
  const [diagnosticsLoading, setDiagnosticsLoading] = useState(false);
  const [presetFilter, setPresetFilter] = useState("");
  const [templatePickerOpen, setTemplatePickerOpen] = useState(false);
  const [templateFilter, setTemplateFilter] = useState("");
  const [trackSelectorOpen, setTrackSelectorOpen] = useState(false);
  const [trackMap, setTrackMap] = useState<TrackMapPayload | null>(null);
  const [trackMapLoading, setTrackMapLoading] = useState(false);
  const [trackMapError, setTrackMapError] = useState<string | null>(null);
  const fields = visibleSchemaFields(schemaFields, draft.parameters, advancedOpen ? "advanced" : "basic").filter((field) => field.name !== "title");
  const filteredPresets = filterPresets(presets, presetFilter);
  const compatibleRecipes = recipes.filter((recipe) => recipe.availability_status === "available" && recipeSupportsSession(recipe.supported_session_types, selectedSession?.session.session));
  const visibleRecipes = compatibleRecipes.filter((recipe) => `${recipe.display_name} ${recipe.description ?? ""} ${recipe.source_label}`.toLowerCase().includes(templateFilter.toLowerCase()));

  function chooseRecipe(recipeId: string) {
    const nextRecipe = recipes.find((recipe) => recipe.recipe_id === recipeId);
    const nextParameters = defaultParameters(nextRecipe?.parameter_schema.fields ?? []);
    const defaultTitle = String(nextParameters.title ?? nextRecipe?.display_name ?? "Untitled chart");
    setDraft({ ...draft, recipeId, name: defaultTitle, title: defaultTitle, parameters: nextParameters, presetId: noPresetValue });
    setTemplatePickerOpen(false);
  }

  function chooseSession(sessionId: string) {
    const session = sessions.find((item) => item.session_id === sessionId);
    const keepRecipe = selectedRecipe && recipeSupportsSession(selectedRecipe.supported_session_types, session?.session.session);
    setDraft({ ...draft, sessionId, ...(keepRecipe ? {} : { recipeId: "", name: "", title: "", parameters: {}, presetId: noPresetValue }) });
  }

  useEffect(() => {
    setTrackSelectorOpen(false);
    setTrackMap(null);
    setTrackMapError(null);
  }, [draft.recipeId, draft.sessionId]);

  useEffect(() => {
    if (!selectedRecipe || !selectedSession) return;
    const timer = window.setTimeout(() => {
      setDiagnosticsLoading(true);
      api
        .resolveAnalysisChartDiagnostics({
          template_id: draft.recipeId,
          target_session_ids: [selectedSession.session_id],
          parameters: { ...draft.parameters, title: draft.title || draft.name }
        })
        .then(setDiagnostics)
        .catch(() => setDiagnostics(null))
        .finally(() => setDiagnosticsLoading(false));
    }, 350);
    return () => window.clearTimeout(timer);
  }, [draft.recipeId, draft.parameters, draft.title, draft.name, selectedRecipe, selectedSession]);

  async function openDraftTrackSelector() {
    if (draft.recipeId !== "telemetry_trace" || !selectedSession) return;
    setTrackSelectorOpen(true);
    setTrackMapLoading(true);
    setTrackMapError(null);
    try {
      const payload = await api.getAnalysisTrackMap({
        template_id: draft.recipeId,
        target_session_ids: [selectedSession.session_id],
        parameters: { ...draft.parameters, title: draft.title || draft.name },
        max_points: 500
      });
      setTrackMap(payload);
    } catch (error) {
      setTrackMap(null);
      setTrackMapError(message(error));
    } finally {
      setTrackMapLoading(false);
    }
  }

  function applyDraftTrackSegment(startDistance: number, endDistance: number, payload: TrackMapPayload, cornerSelection?: TrackCornerSelection | null) {
    setDraft({
      ...draft,
      parameters: trackSegmentParameters(draft.parameters, startDistance, endDistance, payload, cornerSelection)
    });
    setTrackSelectorOpen(false);
  }

  const hasInvalidDiagnostics = diagnostics?.status === "invalid";
  const canAdd = Boolean(selectedSession && selectedRecipe && draft.name.trim()) && diagnostics?.status !== "invalid";
  const canUseTrackSelector =
    draft.recipeId === "telemetry_trace"
    && Boolean(selectedSession)
    && selectedSession?.load_state === "loaded"
    && !hasInvalidDiagnostics;
  return (
    <Panel title="Add Chart">
      <div className="grid gap-6">
      <section className="grid gap-3">
        <StepHeading number="1" title="Choose a session" />
        <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">{sessions.map((session) => <button key={session.session_id} type="button" className={cn("flex min-h-20 items-center gap-3 rounded-lg border p-3 text-left transition hover:border-brand/50", draft.sessionId === session.session_id ? "border-brand bg-teal-50/70 ring-1 ring-brand/20" : "border-line bg-panel")} onClick={() => chooseSession(session.session_id)}><SessionIcon session={session.session.session} /><span className="grid min-w-0"><span className="truncate font-semibold text-ink">{session.name}</span><span className="text-xs text-muted">{session.session.season} · {session.session.session}</span></span><StatusBadge value={session.load_state} /></button>)}</div>
      </section>
      <section className="grid gap-3">
        <StepHeading number="2" title="Choose a chart template" />
        {selectedRecipe ? <button type="button" className="flex min-h-24 items-center gap-4 rounded-lg border border-brand bg-teal-50/60 p-4 text-left" onClick={() => setTemplatePickerOpen(true)}><TemplateVisual recipe={selectedRecipe} /><span className="grid gap-1"><span className="font-semibold text-ink">{selectedRecipe.display_name}</span><span className="text-sm text-muted">{selectedRecipe.description ?? selectedRecipe.source_label}</span><span className="text-xs font-medium text-brand">Change template</span></span></button> : <button type="button" className="flex min-h-24 items-center justify-center gap-2 rounded-lg border border-dashed border-line bg-slate-50 text-sm font-semibold text-muted hover:border-brand hover:text-brand disabled:opacity-50" onClick={() => setTemplatePickerOpen(true)} disabled={!selectedSession}><LineChart className="h-5 w-5" />{selectedSession ? "Browse compatible templates" : "Choose a session first"}</button>}
      </section>
      {selectedRecipe && <>
      {presets.length > 0 && <section className="grid gap-3"><StepHeading number="3" title="Start from a preset" optional /><PresetPicker presets={filteredPresets} selectedPresetId={draft.presetId} filter={presetFilter} setFilter={setPresetFilter} onSelect={(presetId) => { const preset = presets.find((item) => item.preset_id === presetId); setDraft({ ...draft, presetId, parameters: preset?.parameters ?? defaultParameters(selectedRecipe.parameter_schema.fields), title: String(preset?.parameters.title ?? selectedRecipe.display_name) }); }} /></section>}
      <section className="grid gap-3"><div className="flex flex-wrap items-center justify-between gap-3"><StepHeading number={presets.length > 0 ? "4" : "3"} title="Configure" /><Button variant="ghost" icon={<Settings2 className="h-4 w-4" />} onClick={() => setAdvancedOpen((current) => !current)}>{advancedOpen ? "Hide advanced settings" : "Advanced settings"}</Button></div>
      {(diagnosticsLoading || diagnostics) && (
        <div className="mt-4 grid gap-2 rounded-md border border-line p-3">
          <div className="flex flex-wrap gap-2">
            {diagnosticsLoading && (
              <span className="inline-flex items-center gap-2 rounded border border-line px-2 py-1 text-xs font-medium text-muted">
                <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                Checking
              </span>
            )}
            {diagnostics && <StatusBadge value={diagnostics.status} />}
            {diagnostics?.active_filter_summary.map((item) => (
              <span key={item} className="rounded border border-line px-2 py-1 text-xs text-muted">{item}</span>
            ))}
          </div>
          {diagnostics && diagnostics.warnings.length > 0 && <WarningList warnings={diagnostics.warnings.map((item) => item.message)} />}
          {diagnostics && diagnostics.errors.length > 0 && <ErrorList errors={diagnostics.errors.map((item) => item.message)} />}
          {diagnostics && <AnalyticalBasisSummary diagnostics={diagnostics} />}
        </div>
      )}
      <div>
        <ParameterSections
          fields={fields}
          allFields={schemaFields}
          parameters={draft.parameters}
          diagnostics={diagnostics}
          season={selectedSession?.session.season}
          drivers={sessionDrivers}
          driverDetails={sessionDriverDetails}
          teams={sessionTeams}
          renderFieldAction={(field) => field.name === "distance_range_m" && draft.recipeId === "telemetry_trace" ? (
            <Button icon={<MapIcon className="h-4 w-4" />} onClick={openDraftTrackSelector} disabled={!canUseTrackSelector} loading={trackMapLoading}>
              Track Selector
            </Button>
          ) : null}
          setParameter={(field, value) => {
            const parameters = parametersWithFieldValue(draft.parameters, field.name, value);
            setDraft({
              ...draft,
              parameters,
              title: field.name === "title" ? String(value ?? "") : draft.title
            });
          }}
        />
      </div>
      </section>
      <section className="grid gap-3"><StepHeading number={presets.length > 0 ? "5" : "4"} title="Name and add" /><Field label="Chart title" value={draft.name} onChange={(event) => setDraft({ ...draft, name: event.target.value, title: event.target.value, parameters: parametersWithFieldValue(draft.parameters, "title", event.target.value) })} /></section>
      </>}
      {pending && <LoadingProgress label="Adding chart" detail="Validating parameters and preparing the chart" />}
      <div className="sticky bottom-0 flex justify-end border-t border-line bg-panel pt-4"><Button variant="primary" icon={<Plus className="h-4 w-4" />} onClick={addChart} disabled={!canAdd} loading={pending}>Add chart</Button></div>
      </div>
      <Dialog open={templatePickerOpen} onOpenChange={setTemplatePickerOpen} title="Choose a chart template" description={selectedSession ? `Compatible with ${selectedSession.name}` : "Choose a session first"} className="w-[min(1100px,calc(100vw-48px))] grid-rows-[auto_auto_minmax(0,1fr)] overflow-hidden">
        <div className="relative"><Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" /><input className="w-full rounded-md border border-line bg-panel py-2 pl-9 pr-3 text-sm outline-none focus:border-brand focus:ring-2 focus:ring-teal-100" value={templateFilter} onChange={(event) => setTemplateFilter(event.target.value)} placeholder="Search templates" /></div>
        <div className="flex min-h-0 flex-wrap content-start items-start gap-3 overflow-y-auto pr-1">{visibleRecipes.map((recipe) => <button key={recipe.recipe_id} type="button" className="flex w-full flex-none flex-col self-start overflow-hidden rounded-lg border border-line bg-panel text-left transition-colors hover:border-brand/60 hover:bg-slate-50 focus-visible:border-brand focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-100 sm:w-[calc(50%-0.375rem)]" onClick={() => chooseRecipe(recipe.recipe_id)}><TemplateVisual recipe={recipe} large /><span className="grid content-start gap-1 p-3"><span className="font-semibold text-ink">{recipe.display_name}</span><span className="text-sm text-muted">{recipe.description ?? `Built from ${recipe.required_dataset_fields.join(", ")}`}</span><span className="mt-1 text-xs font-medium text-brand">{recipe.source_label}</span></span></button>)}{visibleRecipes.length === 0 && <div className="w-full rounded-lg border border-dashed border-line p-6 text-center text-sm text-muted">No compatible templates found.</div>}</div>
      </Dialog>
      <TrackSegmentDialog
        open={trackSelectorOpen}
        onOpenChange={setTrackSelectorOpen}
        payload={trackMap}
        loading={trackMapLoading}
        error={trackMapError}
        onApply={applyDraftTrackSegment}
      />
    </Panel>
  );
}

const chartDraftSeed = {
  recipeId: "",
  sessionId: "",
  name: "",
  title: "",
  parameters: {} as Record<string, unknown>,
  presetId: noPresetValue,
  presetName: "Lap time delta",
  saveGlobal: false
};

function ChartEditor({
  chart,
  sessions,
  schemaFields,
  presets,
  updateChart,
  generateChart,
  removeChart,
  savePreset,
  updatePreset,
  deletePreset,
  presetName,
  setPresetName,
  saveGlobal,
  setSaveGlobal,
  openArtifact,
  pendingAction,
  presetPendingAction
}: {
  chart: ChartInstance;
  sessions: AnalysisSession[];
  schemaFields: ParameterField[];
  presets: AnalysisView["analysis"]["presets"];
  updateChart: (chart: ChartInstance, parameters: Record<string, unknown>, presetId?: string | null) => Promise<void>;
  generateChart: (chart: ChartInstance, parameters?: Record<string, unknown>, presetId?: string | null) => void;
  removeChart: (chart: ChartInstance) => void;
  savePreset: (chart: ChartInstance, parameters: Record<string, unknown>, global: boolean, replaceExisting?: boolean) => Promise<void>;
  updatePreset: (presetId: string, displayName: string, parameters?: Record<string, unknown>, replaceExisting?: boolean) => Promise<void>;
  deletePreset: (preset: ParameterPreset) => Promise<void>;
  presetName: string;
  setPresetName: (value: string) => void;
  saveGlobal: boolean;
  setSaveGlobal: (value: boolean) => void;
  openArtifact: (artifact: Artifact, assetBase: string) => void;
  pendingAction: ChartPendingAction | null;
  presetPendingAction: PresetPendingAction | null;
}) {
  const [parameters, setParameters] = useState<Record<string, unknown>>(chart.parameters);
  const [selectedPresetId, setSelectedPresetId] = useState(chart.preset_id ?? noPresetValue);
  const [advancedOpen, setAdvancedOpen] = useState(false);
  const [diagnostics, setDiagnostics] = useState<ParameterDiagnostics | null>(null);
  const [diagnosticsLoading, setDiagnosticsLoading] = useState(false);
  const [optionsOpen, setOptionsOpen] = useState(true);
  const [inspectorWidth, setInspectorWidth] = useState(inspectorDefaultWidth);
  const [presetToolsOpen, setPresetToolsOpen] = useState(false);
  const [presetFilter, setPresetFilter] = useState("");
  const [trackSelectorOpen, setTrackSelectorOpen] = useState(false);
  const [trackMap, setTrackMap] = useState<TrackMapPayload | null>(null);
  const [trackMapLoading, setTrackMapLoading] = useState(false);
  const [trackMapError, setTrackMapError] = useState<string | null>(null);
  const selectedPreset = presets.find((item) => item.preset_id === selectedPresetId) ?? null;
  const filteredPresets = filterPresets(presets, presetFilter);
  const targetSession = sessions.find((session) => chart.target_session_ids.includes(session.session_id));
  const sessionDrivers = targetSession?.drivers ?? [];
  const sessionDriverDetails = targetSession?.driver_details ?? [];
  const sessionTeams = targetSession?.available_teams ?? [];
  const drivers = sessionDrivers.length > 0 ? sessionDrivers : Array.isArray(parameters.drivers) ? parameters.drivers.map(String) : [];
  const fields = visibleSchemaFields(schemaFields, parameters, advancedOpen ? "advanced" : "basic");
  const dirty = !sameJson(parameters, chart.parameters) || selectedPresetId !== (chart.preset_id ?? noPresetValue);
  const hasInvalidDiagnostics = diagnostics?.status === "invalid";
  const saving = pendingAction === "saving";
  const generating = pendingAction === "generating";
  const removing = pendingAction === "removing";
  const pending = pendingAction !== null;

  useEffect(() => {
    setParameters(chart.parameters);
    setSelectedPresetId(chart.preset_id ?? noPresetValue);
    setTrackSelectorOpen(false);
    setTrackMap(null);
    setTrackMapError(null);
  }, [chart.chart_instance_id, chart.parameters]);

  useEffect(() => {
    if (!targetSession) return;
    const timer = window.setTimeout(() => {
      setDiagnosticsLoading(true);
      api
        .resolveAnalysisChartDiagnostics({
          template_id: chart.recipe_id,
          target_session_ids: chart.target_session_ids,
          parameters
        })
        .then(setDiagnostics)
        .catch(() => setDiagnostics(null))
        .finally(() => setDiagnosticsLoading(false));
    }, 350);
    return () => window.clearTimeout(timer);
  }, [chart.recipe_id, chart.target_session_ids, parameters, targetSession]);

  function applyPreset(presetId: string) {
    setSelectedPresetId(presetId);
    if (presetId === noPresetValue) return;
        const preset = presets.find((item) => item.preset_id === presetId);
        if (preset) setParameters(preset.parameters);
  }

  function resetSection(group: string) {
    setParameters((current) => resetParametersByGroup(schemaFields, current, group));
  }

  function resetChart() {
    setParameters(defaultParameters(schemaFields));
    setSelectedPresetId(noPresetValue);
  }

  function restorePreset() {
    if (selectedPreset) setParameters(selectedPreset.parameters);
  }

  function clearOverrides() {
    setParameters((current) => clearCustomOverrides(current));
  }

  function resizeInspector(event: MouseEvent<HTMLButtonElement>) {
    event.preventDefault();
    const startX = event.clientX;
    const startWidth = inspectorWidth;

    function onMouseMove(moveEvent: globalThis.MouseEvent) {
      const nextWidth = clampNumber(startWidth - (moveEvent.clientX - startX), inspectorMinWidth, inspectorMaxWidth);
      setInspectorWidth(nextWidth);
    }

    function onMouseUp() {
      window.removeEventListener("mousemove", onMouseMove);
      window.removeEventListener("mouseup", onMouseUp);
    }

    window.addEventListener("mousemove", onMouseMove);
    window.addEventListener("mouseup", onMouseUp);
  }

  async function openTrackSelector() {
    if (chart.recipe_id !== "telemetry_trace") return;
    setTrackSelectorOpen(true);
    setTrackMapLoading(true);
    setTrackMapError(null);
    try {
      const payload = await api.getAnalysisTrackMap({
        template_id: chart.recipe_id,
        target_session_ids: chart.target_session_ids,
        parameters,
        max_points: 500
      });
      setTrackMap(payload);
    } catch (error) {
      setTrackMap(null);
      setTrackMapError(message(error));
    } finally {
      setTrackMapLoading(false);
    }
  }

  function applyTrackSegment(startDistance: number, endDistance: number, payload: TrackMapPayload, cornerSelection?: TrackCornerSelection | null) {
    setParameters((current) => trackSegmentParameters(current, startDistance, endDistance, payload, cornerSelection));
    setTrackSelectorOpen(false);
  }

  const artifact: Artifact | null = chart.image_path
    ? {
        artifact_id: chart.artifact_id ?? chart.chart_instance_id,
        recipe_id: chart.recipe_id,
        image_path: chart.image_path,
        metadata_path: chart.metadata_path,
        title: chart.name
      }
    : null;

  return (
    <Panel className="xl:h-[calc(100vh-152px)] xl:overflow-hidden [&>div]:xl:h-full [&>div]:xl:min-h-0">
      <div
        className={cn("grid gap-4 xl:h-full xl:min-h-0", optionsOpen && "xl:grid-cols-[minmax(0,1fr)_minmax(300px,var(--inspector-width))]")}
        style={optionsOpen ? { "--inspector-width": `${inspectorWidth}px` } as CSSProperties : undefined}
      >
        <div className="grid gap-3 xl:min-h-0 xl:grid-rows-[auto_minmax(0,1fr)_auto] xl:overflow-hidden">
          <div className="flex min-w-0 flex-wrap items-center justify-between gap-3">
            <div className="flex min-w-0 flex-wrap items-center gap-2">
              <h2 className="min-w-0 break-words text-base font-semibold text-ink">{chart.name}</h2>
              <StatusBadge value={pendingAction ?? chart.generation_state} />
            </div>
            <Button
              variant="ghost"
              className="h-9 w-9 px-0"
              icon={optionsOpen ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
              aria-label={optionsOpen ? "Collapse chart options" : "Expand chart options"}
              title={optionsOpen ? "Collapse chart options" : "Expand chart options"}
              onClick={() => setOptionsOpen((current) => !current)}
            />
          </div>
          {artifact && generating ? (
            <button type="button" className="relative flex min-h-0 items-center justify-center overflow-hidden rounded-md border border-line bg-slate-50 max-xl:aspect-video xl:h-full" onClick={() => openArtifact(artifact, "/api/analysis/assets")}>
              <img src={`/api/analysis/assets/${artifact.image_path}`} alt={artifact.artifact_id} className="max-h-full max-w-full object-contain opacity-40 max-xl:h-auto max-xl:w-full" />
              <div className="absolute inset-0 flex items-center justify-center bg-panel/60">
                <span className="inline-flex items-center gap-2 rounded-md border border-line bg-panel px-3 py-2 text-sm font-medium text-ink">
                  <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                  Generating
                </span>
              </div>
              <div className="absolute inset-x-0 bottom-0 border-t border-line bg-panel/95 px-3 py-2 text-sm font-medium text-ink">Previous render</div>
            </button>
          ) : artifact ? (
            <button type="button" className="flex min-h-0 items-center justify-center overflow-hidden rounded-md border border-line bg-slate-50 max-xl:aspect-video xl:h-full" onClick={() => openArtifact(artifact, "/api/analysis/assets")}>
              <img src={`/api/analysis/assets/${artifact.image_path}`} alt={artifact.artifact_id} className="max-h-full max-w-full object-contain max-xl:h-auto max-xl:w-full" />
            </button>
          ) : generating ? (
            <div className="flex min-h-0 items-center justify-center rounded-md border border-dashed border-line bg-slate-50 text-muted max-xl:aspect-video xl:h-full">
              <span className="inline-flex items-center gap-2 text-sm font-medium">
                <Loader2 className="h-5 w-5 animate-spin" aria-hidden="true" />
                Generating
              </span>
            </div>
          ) : (
            <div className="flex min-h-0 items-center justify-center rounded-md border border-dashed border-line bg-slate-50 text-muted max-xl:aspect-video xl:h-full">
              <Image className="h-8 w-8" />
            </div>
          )}
          {chart.errors.length > 0 && <ErrorList errors={chart.errors} />}
        </div>
        {optionsOpen && (
          <aside className="relative grid content-start gap-4 rounded-md border border-line bg-slate-50 p-3 max-xl:w-full xl:h-full xl:min-h-0 xl:grid-rows-[auto_minmax(0,1fr)_auto] xl:overflow-hidden">
            <button
              type="button"
              className="absolute -left-2 top-0 hidden h-full w-3 cursor-col-resize rounded-full bg-transparent outline-none transition hover:bg-teal-100 focus-visible:bg-teal-100 focus-visible:outline focus-visible:outline-2 focus-visible:outline-accent xl:block"
              aria-label="Resize chart options"
              title="Resize chart options"
              onMouseDown={resizeInspector}
            >
              <span className="mx-auto block h-full w-px bg-line" />
            </button>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-sm font-semibold text-ink">Chart Options</h3>
            </div>
            <div className="grid content-start gap-4 xl:min-h-0 xl:overflow-y-auto xl:pr-1">
              <div className="flex flex-wrap gap-2">
                <Button variant="ghost" icon={<Settings2 className="h-4 w-4" />} onClick={() => setAdvancedOpen((current) => !current)}>{advancedOpen ? "Hide advanced settings" : "Advanced settings"}</Button>
                <Button icon={<RotateCcw className="h-4 w-4" />} onClick={resetChart} disabled={pending}>Reset chart</Button>
                <Button icon={<RotateCcw className="h-4 w-4" />} onClick={restorePreset} disabled={!selectedPreset || pending}>Restore preset</Button>
                <Button icon={<XCircle className="h-4 w-4" />} onClick={clearOverrides} disabled={pending}>Clear overrides</Button>
              </div>
              {(diagnosticsLoading || diagnostics) && (
                <div className="grid gap-2 rounded-md border border-line bg-panel p-3">
                  <div className="flex flex-wrap gap-2">
                    {diagnosticsLoading && (
                      <span className="inline-flex items-center gap-2 rounded border border-line px-2 py-1 text-xs font-medium text-muted">
                        <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                        Checking
                      </span>
                    )}
                    {diagnostics && <StatusBadge value={diagnostics.status} />}
                    {diagnostics?.active_filter_summary.map((item) => (
                      <span key={item} className="rounded border border-line px-2 py-1 text-xs text-muted">{item}</span>
                    ))}
                  </div>
                  {diagnostics && diagnostics.warnings.length > 0 && <WarningList warnings={diagnostics.warnings.map((item) => item.message)} />}
                  {diagnostics && diagnostics.errors.length > 0 && <ErrorList errors={diagnostics.errors.map((item) => item.message)} />}
                  {diagnostics && <AnalyticalBasisSummary diagnostics={diagnostics} />}
                </div>
              )}
              <ParameterSections
                fields={fields}
                allFields={schemaFields}
                parameters={parameters}
                diagnostics={diagnostics}
                  season={targetSession?.session.season}
                  drivers={drivers}
                  driverDetails={sessionDriverDetails}
                  teams={sessionTeams}
                renderFieldAction={(field) => field.name === "distance_range_m" && chart.recipe_id === "telemetry_trace" ? (
                  <Button icon={<MapIcon className="h-4 w-4" />} onClick={openTrackSelector} disabled={!targetSession || hasInvalidDiagnostics} loading={trackMapLoading}>
                    Track Selector
                  </Button>
                ) : null}
                setParameter={(field, value) => setParameters((current) => parametersWithFieldValue(current, field.name, value))}
              />
              {advancedOpen && (
                <div className="flex flex-wrap gap-2">
                  <Button icon={<RotateCcw className="h-4 w-4" />} onClick={() => resetSection("selection")} disabled={pending}>Reset selection</Button>
                  <Button icon={<RotateCcw className="h-4 w-4" />} onClick={() => resetSection("filters")} disabled={pending}>Reset filters</Button>
                  <Button icon={<RotateCcw className="h-4 w-4" />} onClick={() => resetSection("presentation")} disabled={pending}>Reset style</Button>
                </div>
              )}
              <PresetApplyPanel presets={filteredPresets} selectedPresetId={selectedPresetId} presetFilter={presetFilter} setPresetFilter={setPresetFilter} applyPreset={applyPreset} disabled={pending || presetPendingAction !== null} />
              <div className="flex justify-end">
                <Button icon={presetToolsOpen ? <ChevronDown className="h-4 w-4" /> : <ChevronRight className="h-4 w-4" />} onClick={() => setPresetToolsOpen((current) => !current)}>
                  Preset Tools
                </Button>
              </div>
              {presetToolsOpen && (
                <PresetManagementPanel
                  chart={chart}
                  parameters={parameters}
                  selectedPreset={selectedPreset}
                  presetName={presetName}
                  setPresetName={setPresetName}
                  saveGlobal={saveGlobal}
                  setSaveGlobal={setSaveGlobal}
                  savePreset={savePreset}
                  updatePreset={updatePreset}
                  deletePreset={deletePreset}
                  pendingAction={presetPendingAction}
                />
              )}
            </div>
            <div className="-mx-3 -mb-3 mt-1 flex flex-wrap justify-end gap-2 border-t border-line bg-panel p-3">
              <Button icon={<Save className="h-4 w-4" />} onClick={() => updateChart(chart, parameters, selectedPresetId === noPresetValue ? null : selectedPresetId)} disabled={hasInvalidDiagnostics || (pending && !saving)} loading={saving}>Save</Button>
              <Button variant="primary" icon={<Play className="h-4 w-4" />} onClick={() => generateChart(chart, parameters, selectedPresetId === noPresetValue ? null : selectedPresetId)} disabled={hasInvalidDiagnostics || (pending && !generating)} loading={generating}>{dirty ? "Save + Generate" : "Generate"}</Button>
              <Button variant="destructive" icon={<Trash2 className="h-4 w-4" />} onClick={() => removeChart(chart)} disabled={pending && !removing} loading={removing}>Remove</Button>
            </div>
          </aside>
        )}
      </div>
      <TrackSegmentDialog
        open={trackSelectorOpen}
        onOpenChange={setTrackSelectorOpen}
        payload={trackMap}
        loading={trackMapLoading}
        error={trackMapError}
        onApply={applyTrackSegment}
      />
    </Panel>
  );
}

type TrackDraft = {
  start: number;
  end: number;
  activeEndpoint: "start" | "end";
  selectedCornerLabel: string | null;
  prePaddingM: number;
  postPaddingM: number;
};

type TrackCornerSelection = {
  corner: TrackMapCorner;
  prePaddingM: number;
  postPaddingM: number;
};

const defaultCornerPaddingM = 100;

function TrackSegmentDialog({
  open,
  onOpenChange,
  payload,
  loading,
  error,
  onApply
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  payload: TrackMapPayload | null;
  loading: boolean;
  error: string | null;
  onApply: (startDistance: number, endDistance: number, payload: TrackMapPayload, cornerSelection?: TrackCornerSelection | null) => void;
}) {
  const bounds = payload ? trackMapDistanceBounds(payload) : null;
  const [draft, setDraft] = useState<TrackDraft | null>(null);

  useEffect(() => {
    if (!open || !payload || payload.status !== "available" || !bounds) {
      setDraft(null);
      return;
    }
    const segment = payload.segment;
    const corner = objectValue(segment?.corner);
    const prePadding = numericValue(corner.pre_padding_m, defaultCornerPaddingM);
    const postPadding = numericValue(corner.post_padding_m, defaultCornerPaddingM);
    setDraft({
      start: clampDistance(segment?.start_distance_m ?? bounds.minimum, bounds),
      end: clampDistance(segment?.end_distance_m ?? bounds.maximum, bounds),
      activeEndpoint: "start",
      selectedCornerLabel: typeof corner.label === "string" ? corner.label : null,
      prePaddingM: prePadding,
      postPaddingM: postPadding
    });
  }, [open, payload, bounds?.minimum, bounds?.maximum]);

  const available = payload?.status === "available" && payload.points.length >= 2 && draft !== null && bounds !== null;
  const projectedCorners = available
    ? payload.corners.filter((corner) => corner.distance_m !== null && corner.display_x !== null && corner.display_y !== null)
    : [];
  const selectedCorner = available && draft.selectedCornerLabel
    ? projectedCorners.find((corner) => corner.label === draft.selectedCornerLabel) ?? null
    : null;
  const startMarker = available ? markerAtDistance(payload.points, draft.start) : null;
  const endMarker = available ? markerAtDistance(payload.points, draft.end) : null;
  const fullTrace = payload ? polylinePoints(payload.points) : "";
  const selectedTrace = available ? segmentPolylinePoints(payload.points, draft.start, draft.end) : "";

  function setEndpoint(endpoint: "start" | "end", distance: number) {
    if (!bounds) return;
    setDraft((current) => {
      if (!current) return current;
      const nextDistance = clampDistance(distance, bounds);
      if (endpoint === "start") {
        return { ...current, start: Math.min(nextDistance, current.end), activeEndpoint: endpoint, selectedCornerLabel: null };
      }
      return { ...current, end: Math.max(nextDistance, current.start), activeEndpoint: endpoint, selectedCornerLabel: null };
    });
  }

  function resetToFullLap() {
    if (!bounds || !draft) return;
    setDraft({ ...draft, start: bounds.minimum, end: bounds.maximum, selectedCornerLabel: null });
  }

  function selectCorner(corner: TrackMapCorner) {
    const cornerDistance = corner.distance_m;
    if (!bounds || cornerDistance === null || cornerDistance === undefined) return;
    setDraft((current) => {
      const prePaddingM = current?.prePaddingM ?? defaultCornerPaddingM;
      const postPaddingM = current?.postPaddingM ?? defaultCornerPaddingM;
      return {
        start: clampDistance(cornerDistance - prePaddingM, bounds),
        end: clampDistance(cornerDistance + postPaddingM, bounds),
        activeEndpoint: "start",
        selectedCornerLabel: corner.label,
        prePaddingM,
        postPaddingM
      };
    });
  }

  function setCornerPadding(key: "prePaddingM" | "postPaddingM", value: number) {
    if (!bounds || !draft) return;
    const nextValue = Math.max(0, Number.isFinite(value) ? value : 0);
    const nextDraft = { ...draft, [key]: nextValue };
    const corner = projectedCorners.find((item) => item.label === nextDraft.selectedCornerLabel);
    if (corner?.distance_m !== null && corner?.distance_m !== undefined) {
      nextDraft.start = clampDistance(corner.distance_m - nextDraft.prePaddingM, bounds);
      nextDraft.end = clampDistance(corner.distance_m + nextDraft.postPaddingM, bounds);
    }
    setDraft(nextDraft);
  }

  function selectNearestPoint(event: MouseEvent<SVGSVGElement>) {
    if (!available) return;
    const rect = event.currentTarget.getBoundingClientRect();
    const x = ((event.clientX - rect.left) / rect.width) * 108 - 4;
    const y = ((event.clientY - rect.top) / rect.height) * 108 - 4;
    setEndpoint(draft.activeEndpoint, nearestPointDistance(payload.points, x, y));
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange} title="Track Range" className="w-[min(920px,calc(100vw-32px))]">
      {loading ? (
        <div className="flex min-h-64 items-center justify-center rounded-md border border-line bg-slate-50 text-sm font-medium text-muted">
          <span className="inline-flex items-center gap-2">
            <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
            Loading track
          </span>
        </div>
      ) : error ? (
        <div className="grid gap-4">
          <ErrorList errors={[error]} />
          <div className="flex justify-end">
            <Button onClick={() => onOpenChange(false)}>Cancel</Button>
          </div>
        </div>
      ) : available ? (
        <div className="grid gap-4">
          <div className="grid gap-3 lg:hidden">
            <dl className="grid gap-2">
              <Metric label="Selected range" value={`${Math.round(Math.min(draft.start, draft.end))}-${Math.round(Math.max(draft.start, draft.end))} m`} />
              <Metric label="Loaded range" value={`${Math.round(bounds.minimum)}-${Math.round(bounds.maximum)} m`} />
            </dl>
            <div className="flex flex-wrap justify-end gap-2">
              <Button onClick={resetToFullLap}>Reset</Button>
              <Button onClick={() => onOpenChange(false)}>Cancel</Button>
              <Button
                variant="primary"
                icon={<Save className="h-4 w-4" />}
                onClick={() => onApply(
                  draft.start,
                  draft.end,
                  payload,
                  selectedCorner ? {
                    corner: selectedCorner,
                    prePaddingM: draft.prePaddingM,
                    postPaddingM: draft.postPaddingM
                  } : null
                )}
              >
                Apply
              </Button>
            </div>
          </div>
          <div className="grid gap-3 lg:grid-cols-[minmax(0,1fr)_240px]">
            <div className="rounded-md border border-line bg-slate-50 p-3">
              <svg
                className="h-[min(58vh,440px)] w-full cursor-crosshair"
                data-testid="track-map-selector"
                role="img"
                viewBox="-4 -4 108 108"
                onClick={selectNearestPoint}
              >
                <polyline points={fullTrace} fill="none" stroke="#94a3b8" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />
                <polyline points={selectedTrace} fill="none" stroke="#0f766e" strokeWidth="4" strokeLinecap="round" strokeLinejoin="round" />
                {startMarker && (
                  <circle cx={startMarker.display_x} cy={startMarker.display_y} r="3.5" fill="#0f766e" stroke="#ffffff" strokeWidth="1.5" />
                )}
                {endMarker && (
                  <circle cx={endMarker.display_x} cy={endMarker.display_y} r="3.5" fill="#2563eb" stroke="#ffffff" strokeWidth="1.5" />
                )}
                {projectedCorners.map((corner) => (
                  <g key={corner.label} className="cursor-pointer" onClick={(event) => { event.stopPropagation(); selectCorner(corner); }}>
                    <title>{`Turn ${corner.label}`}</title>
                    <circle
                      cx={corner.display_x ?? 0}
                      cy={corner.display_y ?? 0}
                      r={draft.selectedCornerLabel === corner.label ? "3.8" : "2.8"}
                      fill={draft.selectedCornerLabel === corner.label ? "#f97316" : "#ffffff"}
                      stroke="#f97316"
                      strokeWidth="1.4"
                    />
                    <text x={(corner.display_x ?? 0) + 2.6} y={(corner.display_y ?? 0) - 2.6} className="fill-slate-800 text-[4px] font-semibold">{corner.label}</text>
                  </g>
                ))}
              </svg>
            </div>
            <div className="grid content-start gap-3">
              <dl className="hidden gap-2 lg:grid">
                <Metric label="Selected range" value={`${Math.round(Math.min(draft.start, draft.end))}-${Math.round(Math.max(draft.start, draft.end))} m`} />
                <Metric label="Loaded range" value={`${Math.round(bounds.minimum)}-${Math.round(bounds.maximum)} m`} />
              </dl>
              <div className="grid grid-cols-2 gap-2">
                <Button variant={draft.activeEndpoint === "start" ? "primary" : "secondary"} onClick={() => setDraft({ ...draft, activeEndpoint: "start" })}>Start</Button>
                <Button variant={draft.activeEndpoint === "end" ? "primary" : "secondary"} onClick={() => setDraft({ ...draft, activeEndpoint: "end" })}>End</Button>
              </div>
              <Field label="Start" type="number" min={bounds.minimum} max={bounds.maximum} value={draft.start} onChange={(event) => setEndpoint("start", Number(event.target.value))} />
              <Field label="End" type="number" min={bounds.minimum} max={bounds.maximum} value={draft.end} onChange={(event) => setEndpoint("end", Number(event.target.value))} />
              <div className="hidden flex-wrap justify-end gap-2 lg:flex">
                <Button onClick={resetToFullLap}>Reset</Button>
                <Button onClick={() => onOpenChange(false)}>Cancel</Button>
                <Button
                  variant="primary"
                  icon={<Save className="h-4 w-4" />}
                  onClick={() => onApply(
                    draft.start,
                    draft.end,
                    payload,
                    selectedCorner ? {
                      corner: selectedCorner,
                      prePaddingM: draft.prePaddingM,
                      postPaddingM: draft.postPaddingM
                    } : null
                  )}
                >
                  Apply
                </Button>
              </div>
              {projectedCorners.length > 0 && (
                <div className="grid gap-2">
                  <div className="grid grid-cols-2 gap-2">
                    <Field label="Before" type="number" min={0} value={draft.prePaddingM} onChange={(event) => setCornerPadding("prePaddingM", Number(event.target.value))} />
                    <Field label="After" type="number" min={0} value={draft.postPaddingM} onChange={(event) => setCornerPadding("postPaddingM", Number(event.target.value))} />
                  </div>
                  <div className="grid max-h-40 grid-cols-3 gap-2 overflow-auto rounded-md border border-line p-2">
                    {projectedCorners.map((corner) => (
                      <Button
                        key={corner.label}
                        variant={draft.selectedCornerLabel === corner.label ? "primary" : "secondary"}
                        onClick={() => selectCorner(corner)}
                      >
                        {corner.label}
                      </Button>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>
          <div className="grid gap-3 md:grid-cols-2">
            <TrackDistanceSlider label="Start" value={draft.start} minimum={bounds.minimum} maximum={draft.end} onChange={(value) => setEndpoint("start", value)} />
            <TrackDistanceSlider label="End" value={draft.end} minimum={draft.start} maximum={bounds.maximum} onChange={(value) => setEndpoint("end", value)} />
          </div>
          {payload.diagnostics.length > 0 && <WarningList warnings={payload.diagnostics.map((item) => item.message)} />}
        </div>
      ) : (
        <div className="grid gap-4">
          <div className="rounded-md border border-line bg-slate-50 p-4">
            <StatusBadge value={payload?.status ?? "unavailable"} />
            <div className="mt-3 grid gap-2">
              {(payload?.diagnostics.length ? payload.diagnostics : [{ field: "track_map", message: "Track geometry is unavailable" }]).map((item) => (
                <div key={`${item.field}-${item.message}`} className="text-sm text-muted">{item.message}</div>
              ))}
            </div>
          </div>
          <div className="flex justify-end">
            <Button onClick={() => onOpenChange(false)}>Cancel</Button>
          </div>
        </div>
      )}
    </Dialog>
  );
}

function TrackDistanceSlider({
  label,
  value,
  minimum,
  maximum,
  unit = "m",
  onChange
}: {
  label: string;
  value: number;
  minimum: number;
  maximum: number;
  unit?: string;
  onChange: (value: number) => void;
}) {
  return (
    <label className="grid gap-1.5 text-sm">
      <span className="font-medium text-ink">{label}</span>
      <input
        className="h-9 w-full accent-teal-700"
        type="range"
        min={minimum}
        max={maximum}
        step={1}
        value={value}
        onChange={(event) => onChange(Number(event.target.value))}
      />
      <span className="text-xs text-muted">{Math.round(value)}{unit ? ` ${unit}` : ""}</span>
    </label>
  );
}

function PlaybackExplorer({
  sessions
}: {
  sessions: AnalysisSession[];
}) {
  const loadedSessions = sessions.filter((session) => session.load_state === "loaded");
  const [sessionId, setSessionId] = useState(loadedSessions[0]?.session_id ?? "");
  const [mode, setMode] = useState<PlaybackMode>("lap");
  const [cursorLap, setCursorLap] = useState<number | null>(null);
  const [cursorTime, setCursorTime] = useState<number | null>(null);
  const [timelineSpanSeconds, setTimelineSpanSeconds] = useState<number | null>(null);
  const [selectedDrivers, setSelectedDrivers] = useState<string[]>([]);
  const [payload, setPayload] = useState<PlaybackPayload | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [playing, setPlaying] = useState(false);
  const [playbackSpeed, setPlaybackSpeed] = useState<number>(1);
  const playbackClockRef = useRef<number | null>(null);
  const debug = playbackDebugEnabled();
  const frame = payload?.frames[0] ?? null;
  const lapBounds = payload ? playbackLapBounds(payload) : null;
  const timeBounds = payload ? playbackTimeBounds(payload) : null;
  const lapMinimum = lapBounds?.minimum ?? 1;
  const lapMaximum = lapBounds?.maximum ?? lapMinimum;
  const lapCursor = clampNumber(cursorLap ?? lapMinimum, lapMinimum, lapMaximum);
  const timeCursor = timeBounds
    ? clampNumber(cursorTime ?? frame?.session_time_seconds ?? timeBounds.minimum, timeBounds.minimum, timeBounds.maximum)
    : 0;
  const timeView = timeBounds ? playbackTimeView(timeBounds, timeCursor, timelineSpanSeconds) : null;
  const markers = frame?.markers ?? [];
  const timeAvailability = payload?.available_modes.time;

  useEffect(() => {
    if (!sessionId && loadedSessions[0]) setSessionId(loadedSessions[0].session_id);
  }, [sessionId, loadedSessions]);

  useEffect(() => {
    setCursorLap(null);
    setCursorTime(null);
    setTimelineSpanSeconds(null);
    setSelectedDrivers([]);
    setPlaying(false);
    playbackClockRef.current = null;
  }, [sessionId]);

  useEffect(() => {
    if (!sessionId) return;
    let cancelled = false;
    const controller = new AbortController();
    setLoading(true);
    const timer = window.setTimeout(() => {
      setError(null);
      api
        .getAnalysisPlayback({
          session_id: sessionId,
          mode,
          cursor: mode === "lap" ? cursorLap : cursorTime,
          max_frames: 1,
          max_markers: 60,
          max_points: 500,
          maximum_sample_gap_seconds: 5,
          maximum_timing_sample_age_seconds: 10
        }, controller.signal)
        .then((nextPayload) => {
          if (cancelled) return;
          setPayload(nextPayload);
          const bounds = playbackLapBounds(nextPayload);
          if (bounds) {
            const defaultLap = Math.round(nextPayload.frames[0]?.cursor?.leader_lap_number ?? nextPayload.frames[0]?.lap_number ?? nextPayload.available_modes.lap?.default ?? bounds.minimum);
            setCursorLap((current) => clampNumber(current ?? defaultLap, bounds.minimum, bounds.maximum));
          }
          const nextTimeBounds = playbackTimeBounds(nextPayload);
          if (nextTimeBounds) {
            const defaultTime = nextPayload.frames[0]?.session_time_seconds ?? nextPayload.available_modes.time?.default ?? nextTimeBounds.minimum;
            setCursorTime((current) => clampNumber(current ?? defaultTime, nextTimeBounds.minimum, nextTimeBounds.maximum));
            setTimelineSpanSeconds((current) => {
              const fullSpan = nextTimeBounds.maximum - nextTimeBounds.minimum;
              if (!Number.isFinite(fullSpan) || fullSpan <= 0) return null;
              return current === null ? fullSpan : clampNumber(current, Math.min(fullSpan, 10), fullSpan);
            });
          }
        })
        .catch((requestError) => {
          if (cancelled || (requestError instanceof DOMException && requestError.name === "AbortError")) return;
          setPayload(null);
          setError(message(requestError));
          setPlaying(false);
        })
        .finally(() => {
          if (!cancelled) setLoading(false);
        });
    }, 150);
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [sessionId, mode, cursorLap, cursorTime]);

  useEffect(() => {
    if (!playing || payload?.status !== "available") return;
    if (mode === "lap") {
      const atEnd = playbackAtEnd(lapCursor, lapMaximum);
      if (atEnd) {
        setPlaying(false);
        return;
      }
      if (!playbackCanAdvance(playing, loading, payload.status, atEnd)) return;
      const timer = window.setTimeout(() => {
        setCursorLap((current) => nextLapCursor(current ?? lapCursor, lapMinimum, lapMaximum));
      }, lapPlaybackDelayMs(playbackSpeed));
      return () => window.clearTimeout(timer);
    }
    if (!timeBounds) return;
    const atEnd = playbackAtEnd(timeCursor, timeBounds.maximum);
    if (atEnd) {
      setPlaying(false);
      return;
    }
    if (!playbackCanAdvance(playing, loading, payload.status, atEnd)) return;
    const timer = window.setTimeout(() => {
      const now = performance.now();
      const previous = playbackClockRef.current ?? now;
      playbackClockRef.current = now;
      setCursorTime((current) => nextTimeCursor(
        current ?? timeCursor,
        timeBounds.minimum,
        timeBounds.maximum,
        now - previous,
        playbackSpeed
      ));
    }, TIME_PLAYBACK_INTERVAL_MS);
    return () => window.clearTimeout(timer);
  }, [playing, loading, mode, playbackSpeed, payload?.status, lapCursor, lapMinimum, lapMaximum, timeCursor, timeBounds]);

  function changePlaybackMode(nextMode: PlaybackMode) {
    setPlaying(false);
    playbackClockRef.current = null;
    setMode(nextMode);
  }

  function togglePlayback() {
    if (playing) {
      setPlaying(false);
      playbackClockRef.current = null;
      return;
    }
    if (mode === "lap" && playbackAtEnd(lapCursor, lapMaximum)) {
      setCursorLap(restartPlaybackCursor(lapCursor, lapMinimum, lapMaximum));
    }
    if (mode === "time" && timeBounds && playbackAtEnd(timeCursor, timeBounds.maximum)) {
      setCursorTime(restartPlaybackCursor(timeCursor, timeBounds.minimum, timeBounds.maximum));
    }
    playbackClockRef.current = performance.now();
    setPlaying(true);
  }

  function changePlaybackSpeed(value: number) {
    setPlaybackSpeed(value);
    playbackClockRef.current = playing ? performance.now() : null;
  }

  function zoomTimeline(factor: number) {
    if (!timeBounds) return;
    const fullSpan = timeBounds.maximum - timeBounds.minimum;
    if (!Number.isFinite(fullSpan) || fullSpan <= 0) return;
    setTimelineSpanSeconds((current) => clampNumber((current ?? fullSpan) * factor, Math.min(fullSpan, 10), fullSpan));
  }

  function fitTimeline() {
    if (!timeBounds) return;
    setTimelineSpanSeconds(timeBounds.maximum - timeBounds.minimum);
  }

  function toggleSelectedDriver(driver: string) {
    setSelectedDrivers((current) => current.includes(driver) ? current.filter((item) => item !== driver) : [...current, driver]);
  }

  if (loadedSessions.length === 0) {
    return (
      <Panel title="Race Playback">
        <div className="rounded-md border border-dashed border-line bg-slate-50 p-6 text-sm text-muted">No loaded sessions</div>
      </Panel>
    );
  }

  return (
    <Panel
      title="Race Playback"
      actions={
        <div className="flex flex-wrap items-center justify-end gap-2">
          {frame && (
            <div
              className="inline-flex w-fit items-center rounded-full border border-line bg-slate-50 px-3 py-1 text-xs font-semibold tabular-nums text-ink"
              data-testid="playback-cursor-chip"
            >
              Lap {frame.cursor.leader_lap_number ?? frame.lap_number ?? "—"} · {formatSessionTime(frame.session_time_seconds)} · {markers.filter((marker) => marker.status !== "missing").length} cars
            </div>
          )}
          <Button
            variant={playing ? "secondary" : "primary"}
            className="min-h-8 px-2.5"
            icon={playing ? <Pause className="h-4 w-4" /> : <Play className="h-4 w-4" />}
            onClick={togglePlayback}
            disabled={!frame || loading || payload?.status !== "available"}
            aria-label={playing ? "Pause playback" : "Play playback"}
            data-testid="playback-toggle"
          >
            {playing ? "Pause" : "Play"}
          </Button>
          <label className="inline-flex items-center gap-1.5 text-xs font-medium text-muted">
            <span>Speed</span>
            <select
              className="h-8 rounded-md border border-line bg-panel px-2 text-sm font-semibold text-ink outline-none focus:border-accent focus:ring-2 focus:ring-blue-100"
              value={playbackSpeed}
              onChange={(event) => changePlaybackSpeed(Number(event.target.value))}
              disabled={loading}
              aria-label="Playback speed"
              data-testid="playback-speed"
            >
              {PLAYBACK_SPEEDS.map((speed) => <option key={speed} value={speed}>{speed}×</option>)}
            </select>
          </label>
          <SelectField
            label="Session"
            className="flex min-w-[240px] items-center gap-2"
            value={sessionId}
            onValueChange={setSessionId}
            options={loadedSessions.map((session) => ({ value: session.session_id, label: session.name }))}
          />
        </div>
      }
    >
      <div className="grid gap-4">
        <div className="grid gap-3">
          {error && <ErrorList errors={[error]} />}
          {payload?.status === "available" && frame && lapBounds ? (
            <>
              <div className="grid min-w-0 gap-3 xl:grid-cols-[minmax(0,1fr)_112px] xl:items-stretch">
                <div className="relative min-w-0">
                  <PlaybackMap
                    points={payload.points}
                    markers={markers}
                    selectedDrivers={selectedDrivers}
                    onToggleDriver={toggleSelectedDriver}
                  />
                  <div className="mt-3 min-w-0 xl:absolute xl:bottom-2 xl:right-3 xl:top-2 xl:mt-0 xl:w-[min(430px,55%)]">
                    <PlaybackTimingTower
                      markers={markers}
                      selectedDrivers={selectedDrivers}
                      onToggleDriver={toggleSelectedDriver}
                      debug={debug}
                    />
                  </div>
                </div>
                <PlaybackTimeline
                  mode={mode}
                  payload={payload}
                  lapBounds={lapBounds}
                  timeBounds={timeBounds}
                  timeView={timeView}
                  lapValue={lapCursor}
                  timeValue={timeCursor}
                  loading={loading}
                  timeAvailable={payload !== null && timeAvailability?.available === true}
                  onModeChange={changePlaybackMode}
                  onLapChange={(value) => setCursorLap(Math.round(value))}
                  onTimeChange={setCursorTime}
                  onZoomIn={() => zoomTimeline(0.5)}
                  onZoomOut={() => zoomTimeline(2)}
                  onFit={fitTimeline}
                />
              </div>
            </>
          ) : loading ? (
            <LoadingBlock label="Loading playback" />
          ) : (
            <div className="rounded-md border border-line bg-slate-50 p-4">
              <StatusBadge value={payload?.status ?? "unavailable"} />
              <div className="mt-3 grid gap-2">
                {(payload?.diagnostics.length ? payload.diagnostics : [{ field: "playback", message: "Playback position data is unavailable" }]).map((item) => (
                  <div key={`${item.field}-${item.message}`} className="text-sm text-muted">{item.message}</div>
                ))}
              </div>
            </div>
          )}
          {payload?.diagnostics.length ? <WarningList warnings={payload.diagnostics.map((item) => item.message)} /> : null}
        </div>
      </div>
    </Panel>
  );
}

const TIMING_PERFORMANCE_COLORS = {
  fastest: "#bd29c1",
  personalBest: "#31ce34",
  slower: "#ddcd35"
} as const;

const TIMING_PERFORMANCE_TEXT = {
  fastest: "text-[#bd29c1]",
  personalBest: "text-[#31ce34]",
  slower: "text-[#ddcd35]"
} as const;

const TIMING_PERFORMANCE_BACKGROUND = {
  fastest: "bg-[#bd29c1]",
  personalBest: "bg-[#31ce34]",
  slower: "bg-[#ddcd35]"
} as const;

function PlaybackTimingTower({
  markers,
  selectedDrivers,
  onToggleDriver,
  debug
}: {
  markers: PlaybackMarker[];
  selectedDrivers: string[];
  onToggleDriver: (driver: string) => void;
  debug: boolean;
}) {
  const [view, setView] = useState<"race" | "laps" | "sectors-last" | "sectors-best" | "mini">("race");
  const [collapsed, setCollapsed] = useState(false);
  const selectedDriverSet = new Set(selectedDrivers);
  const selectedMarkers = markers.filter((marker) => selectedDriverSet.has(marker.driver));
  const focusedMarker = selectedMarkers.length === 1 ? selectedMarkers[0] : null;
  const relativeMode = selectedMarkers.length === 1;
  const comparisonMode = selectedMarkers.length > 1;
  const fastestLastLap = minimumFinite(markers.map((marker) => marker.context.last_lap_time_seconds));
  const fastestBestLap = minimumFinite(markers.map((marker) => marker.context.best_lap_time_seconds));
  const fastestLastSectors = [0, 1, 2].map((index) => minimumFinite(markers.map((marker) => marker.context.last_sector_times_seconds[index])));
  const fastestBestSectors = [0, 1, 2].map((index) => minimumFinite(markers.map((marker) => marker.context.best_sector_times_seconds[index])));
  const selectedFastestLastLap = minimumFinite(selectedMarkers.map((marker) => marker.context.last_lap_time_seconds));
  const selectedFastestBestLap = minimumFinite(selectedMarkers.map((marker) => marker.context.best_lap_time_seconds));
  const selectedFastestLastSectors = [0, 1, 2].map((index) => minimumFinite(selectedMarkers.map((marker) => marker.context.last_sector_times_seconds[index])));
  const selectedFastestBestSectors = [0, 1, 2].map((index) => minimumFinite(selectedMarkers.map((marker) => marker.context.best_sector_times_seconds[index])));
  const selectedFastestTheoreticalLap = minimumFinite(selectedMarkers.map((marker) => sumCompleteSectors(marker.context.best_sector_times_seconds)));
  const sectorMode: "last" | "best" = view === "sectors-best" ? "best" : "last";

  if (collapsed) {
    return (
      <button
        type="button"
        className="ml-auto flex h-10 items-center gap-2 rounded-md border border-line bg-white/90 px-3 text-xs font-semibold text-ink shadow-lg backdrop-blur"
        onClick={() => setCollapsed(false)}
        data-testid="playback-timing-expand"
      >
        <ChevronLeft className="h-4 w-4" />
        Timing
      </button>
    );
  }

  return (
    <div className="grid max-h-full min-w-0 gap-1 overflow-hidden rounded-lg border border-white/70 bg-white/90 p-1.5 shadow-xl backdrop-blur-md" data-testid="playback-timing-tower">
      <div className="flex min-w-0 items-center gap-1 px-1">
        <div className="flex shrink-0 items-center gap-1">
          <div className="text-base font-semibold text-ink">Live timing</div>
          {debug && <span className="rounded bg-slate-200 px-1.5 py-0.5 text-[10px] font-semibold uppercase text-muted">Debug</span>}
        </div>
        <div className="flex min-w-0 flex-1 gap-0.5 overflow-x-auto rounded bg-slate-100 p-0.5" aria-label="Timing view">
          {([
            ["race", "Race"],
            ["laps", "Laps"],
            ["sectors-last", "Last Sec"],
            ["sectors-best", "Best Sec"],
            ["mini", "Minis"]
          ] as const).map(([value, label]) => (
            <button
              key={value}
              type="button"
              className={cn("shrink-0 rounded px-1.5 py-0.5 text-[10px] font-semibold text-muted", view === value && "bg-white text-ink shadow-sm")}
              onClick={() => setView(value)}
              data-testid={`playback-timing-view-${value}`}
            >
              {label}
            </button>
          ))}
        </div>
        <div className="flex shrink-0 items-center">
          <button type="button" className="rounded p-1 text-muted hover:bg-slate-100 hover:text-ink" aria-label="Collapse timing" onClick={() => setCollapsed(true)} data-testid="playback-timing-collapse">
            <ChevronRight className="h-4 w-4" />
          </button>
        </div>
      </div>
      <div className="min-h-0 overflow-auto rounded-md border border-line bg-panel">
        {markers.length === 0 ? (
          <div className="px-3 py-3 text-sm text-muted">No markers</div>
        ) : view === "race" ? (
          <>
            <div className="grid grid-cols-[0.15rem_1.2rem_2.2rem_2.8rem_2.7rem_3rem_3.2rem] items-center justify-center gap-x-0.5 border-b border-line bg-slate-50 pr-1 py-0.5 text-[11px] font-semibold uppercase text-muted sm:grid-cols-[0.2rem_1.5rem_2.8rem_3.6rem_3.6rem_4rem_4.1rem] sm:gap-x-1 sm:pr-2">
              <span /><span>P</span><span>DRV</span><span className="text-right">INT</span><span className="text-right">{relativeMode ? "REL" : "GAP"}</span><span className="text-center">{relativeMode ? "TYRE Δ" : "TYRE"}</span><span className="text-right">{relativeMode ? "LAST Δ" : "LAST"}</span>
            </div>
            {markers.map((marker) => {
              const selected = selectedDriverSet.has(marker.driver);
              return (
                <div key={marker.driver} className={cn(selected && "bg-teal-50")} data-testid={`playback-timing-row-${marker.driver}`}>
                  <button
                    type="button"
                    className="grid h-[19px] w-full grid-cols-[0.15rem_1.2rem_2.2rem_2.8rem_2.7rem_3rem_3.2rem] items-center justify-center gap-x-0.5 border-b border-line pr-1 text-left text-[11px] hover:bg-slate-50/80 sm:grid-cols-[0.2rem_1.5rem_2.8rem_3.6rem_3.6rem_4rem_4.1rem] sm:gap-x-1 sm:pr-2"
                    onClick={() => onToggleDriver(marker.driver)}
                    aria-pressed={selected}
                  >
                    <span className="h-full w-full" style={{ backgroundColor: marker.color ?? "#0f766e" }} aria-hidden="true" />
                    <span className="font-bold tabular-nums text-ink">{marker.context.timing_position ?? marker.context.position ?? "—"}</span>
                    <span className={cn("flex min-w-0 items-center gap-1 truncate font-bold text-ink", selected && "text-brand")}>
                      {driverAbbreviation(marker.driver)}
                      {marker.context.pit_state !== "none" && <span className="text-[8px] font-bold text-amber-700">PIT</span>}
                    </span>
                    <span className="text-right tabular-nums text-muted">{relativeMode ? "—" : formatRaceGap(marker.context.interval_to_ahead_seconds, marker.context.interval_to_ahead_laps, { leaderLabel: "—" })}</span>
                    <span className="text-right font-semibold tabular-nums text-ink">{playbackTimingGap(marker, focusedMarker)}</span>
                    <TyreIcon compound={marker.context.compound} age={marker.context.tyre_age_laps} referenceAge={focusedMarker?.context.tyre_age_laps} relative={relativeMode} isReference={selected && relativeMode} />
                    <span
                      className={cn("text-right font-semibold tabular-nums", relativeMode ? relativeValueTone(marker.context.last_lap_time_seconds, focusedMarker?.context.last_lap_time_seconds, selected) : comparisonMode && selected && isTimingWinner(marker.context.last_lap_time_seconds, selectedFastestLastLap) ? comparisonWinnerClass() : lastLapToneClass(marker.context.last_lap_time_seconds, marker.context.best_lap_time_seconds, fastestBestLap))}
                      data-comparison-winner={comparisonMode && selected && isTimingWinner(marker.context.last_lap_time_seconds, selectedFastestLastLap) ? "last-lap" : undefined}
                    >
                      {relativeMode ? formatRelativeValue(marker.context.last_lap_time_seconds, focusedMarker?.context.last_lap_time_seconds, selected) : formatLapTime(marker.context.last_lap_time_seconds)}
                    </span>
                  </button>
                  {selected && debug && <div className="px-3 pb-2"><PlaybackDebugDetails marker={marker} /></div>}
                </div>
              );
            })}
          </>
        ) : view === "laps" ? (
          <>
            <div className="grid grid-cols-[0.15rem_1.2rem_2.2rem_3.8rem_3.8rem] items-center justify-center gap-x-0.5 border-b border-line bg-slate-50 pr-1 py-0.5 text-[11px] font-semibold uppercase text-muted sm:grid-cols-[0.2rem_1.5rem_2.8rem_4.6rem_4.6rem] sm:gap-x-1 sm:pr-2">
              <span /><span>P</span><span>DRV</span><span className="text-right">{relativeMode ? "LAST Δ" : "LAST"}</span><span className="text-right">{relativeMode ? "BEST Δ" : "BEST"}</span>
            </div>
            {markers.map((marker) => {
              const selected = selectedDriverSet.has(marker.driver);
              return (
                <button key={marker.driver} type="button" className={cn(
                  "grid h-[19px] w-full grid-cols-[0.15rem_1.2rem_2.2rem_3.8rem_3.8rem] items-center justify-center gap-x-0.5 border-b border-line pr-1 text-left text-[11px] hover:bg-slate-50 sm:grid-cols-[0.2rem_1.5rem_2.8rem_4.6rem_4.6rem] sm:gap-x-1 sm:pr-2",
                  selected && "bg-teal-50"
                )} onClick={() => onToggleDriver(marker.driver)} data-testid={`playback-timing-row-${marker.driver}`} aria-pressed={selected}>
                  <span className="h-full" style={{ backgroundColor: marker.color ?? "#0f766e" }} />
                  <span className="font-bold">{marker.context.timing_position ?? marker.context.position ?? "—"}</span>
                  <span className={cn("font-bold", selected && "text-brand")}>{driverAbbreviation(marker.driver)}</span>
                  <span className={cn("text-right font-semibold tabular-nums", relativeMode ? relativeValueTone(marker.context.last_lap_time_seconds, focusedMarker?.context.last_lap_time_seconds, selected) : comparisonMode && selected && isTimingWinner(marker.context.last_lap_time_seconds, selectedFastestLastLap) ? comparisonWinnerClass() : lastLapToneClass(marker.context.last_lap_time_seconds, marker.context.best_lap_time_seconds, fastestBestLap))} data-comparison-winner={comparisonMode && selected && isTimingWinner(marker.context.last_lap_time_seconds, selectedFastestLastLap) ? "last-lap" : undefined}>{relativeMode ? formatRelativeValue(marker.context.last_lap_time_seconds, focusedMarker?.context.last_lap_time_seconds, selected) : formatLapTime(marker.context.last_lap_time_seconds)}</span>
                  <span className={cn("text-right font-semibold tabular-nums", relativeMode ? relativeValueTone(marker.context.best_lap_time_seconds, focusedMarker?.context.best_lap_time_seconds, selected) : comparisonMode && selected && isTimingWinner(marker.context.best_lap_time_seconds, selectedFastestBestLap) && comparisonWinnerClass())} data-comparison-winner={comparisonMode && selected && isTimingWinner(marker.context.best_lap_time_seconds, selectedFastestBestLap) ? "best-lap" : undefined}>{relativeMode ? formatRelativeValue(marker.context.best_lap_time_seconds, focusedMarker?.context.best_lap_time_seconds, selected) : formatLapTime(marker.context.best_lap_time_seconds)}</span>
                </button>
              );
            })}
          </>
        ) : view === "sectors-last" || view === "sectors-best" ? (
          <>
            <div className="grid grid-cols-[0.15rem_1.2rem_2.2rem_repeat(3,2.7rem)_3.2rem] items-center justify-center gap-x-0.5 border-b border-line bg-slate-50 pr-1 py-0.5 text-[11px] font-semibold uppercase text-muted sm:grid-cols-[0.2rem_1.5rem_2.8rem_repeat(3,3.3rem)_4rem] sm:gap-x-1 sm:pr-2">
              <span /><span>P</span><span>DRV</span><span className="text-right">S1{relativeMode ? " Δ" : ""}</span><span className="text-right">S2{relativeMode ? " Δ" : ""}</span><span className="text-right">S3{relativeMode ? " Δ" : ""}</span><span className="text-right">{sectorMode === "best" ? (relativeMode ? "THEO Δ" : "THEO") : (relativeMode ? "LAP Δ" : "LAP")}</span>
            </div>
            {markers.map((marker) => {
              const selected = selectedDriverSet.has(marker.driver);
              const values = sectorMode === "best" ? marker.context.best_sector_times_seconds : marker.context.last_sector_times_seconds;
              const fastest = sectorMode === "best" ? fastestBestSectors : fastestLastSectors;
              const total = values.length === 3 && values.every((value) => value !== null) ? values.reduce<number>((sum, value) => sum + Number(value), 0) : null;
              const referenceValues = sectorMode === "best" ? focusedMarker?.context.best_sector_times_seconds : focusedMarker?.context.last_sector_times_seconds;
              const referenceTotal = sectorMode === "best"
                ? referenceValues?.length === 3 && referenceValues.every((value) => value !== null)
                  ? referenceValues.reduce<number>((sum, value) => sum + Number(value), 0)
                  : null
                : focusedMarker?.context.last_lap_time_seconds;
              return (
                <button key={marker.driver} type="button" className={cn("grid h-[19px] w-full grid-cols-[0.15rem_1.2rem_2.2rem_repeat(3,2.7rem)_3.2rem] items-center justify-center gap-x-0.5 border-b border-line pr-1 text-left text-[11px] hover:bg-slate-50 sm:grid-cols-[0.2rem_1.5rem_2.8rem_repeat(3,3.3rem)_4rem] sm:gap-x-1 sm:pr-2", selected && "bg-teal-50")} onClick={() => onToggleDriver(marker.driver)} data-testid={`playback-timing-row-${marker.driver}`} aria-pressed={selected}>
                  <span className="h-full" style={{ backgroundColor: marker.color ?? "#0f766e" }} />
                  <span className="font-bold">{marker.context.timing_position ?? marker.context.position ?? "—"}</span>
                  <span className={cn("font-bold", selected && "text-brand")}>{driverAbbreviation(marker.driver)}</span>
                  {values.map((value, index) => <SectorComparison key={index} value={value} fastest={fastest[index]} mode={sectorMode} reference={relativeMode ? referenceValues?.[index] : undefined} relative={relativeMode} isReference={selected && relativeMode} comparisonWinner={comparisonMode && selected && isTimingWinner(value, (sectorMode === "best" ? selectedFastestBestSectors : selectedFastestLastSectors)[index])} comparisonLabel={`S${index + 1}`} />)}
                  <span
                    className={cn("text-right font-semibold tabular-nums", relativeMode ? relativeValueTone(sectorMode === "best" ? total : marker.context.last_lap_time_seconds, referenceTotal, selected) : comparisonMode && selected && isTimingWinner(sectorMode === "best" ? total : marker.context.last_lap_time_seconds, sectorMode === "best" ? selectedFastestTheoreticalLap : selectedFastestLastLap) ? comparisonWinnerClass() : sectorMode === "last" && lastLapToneClass(marker.context.last_lap_time_seconds, marker.context.best_lap_time_seconds, fastestBestLap))}
                    data-comparison-winner={comparisonMode && selected && isTimingWinner(sectorMode === "best" ? total : marker.context.last_lap_time_seconds, sectorMode === "best" ? selectedFastestTheoreticalLap : selectedFastestLastLap) ? (sectorMode === "best" ? "theoretical-lap" : "last-lap") : undefined}
                  >
                    {relativeMode ? formatRelativeValue(sectorMode === "best" ? total : marker.context.last_lap_time_seconds, referenceTotal, selected) : sectorMode === "best" ? formatLapTime(total) : formatLapTime(marker.context.last_lap_time_seconds)}
                  </span>
                </button>
              );
            })}
          </>
        ) : (
          <>
            <div className="grid grid-cols-[0.15rem_1.2rem_2.2rem_minmax(0,1fr)] items-center gap-x-0.5 border-b border-line bg-slate-50 pr-1 py-0.5 text-[11px] font-semibold uppercase text-muted sm:grid-cols-[0.2rem_1.5rem_2.8rem_minmax(0,1fr)] sm:gap-x-1 sm:pr-2">
              <span /><span>P</span><span>DRV</span><span>LAST LAP</span>
            </div>
            {markers.map((marker) => {
              const selected = selectedDriverSet.has(marker.driver);
              return (
                <button key={marker.driver} type="button" className={cn("grid h-[19px] w-full grid-cols-[0.15rem_1.2rem_2.2rem_minmax(0,1fr)] items-center gap-x-0.5 border-b border-line pr-1 text-left text-[11px] hover:bg-slate-50 sm:grid-cols-[0.2rem_1.5rem_2.8rem_minmax(0,1fr)] sm:gap-x-1 sm:pr-2", selected && "bg-teal-50")} onClick={() => onToggleDriver(marker.driver)} data-testid={`playback-timing-row-${marker.driver}`} aria-pressed={selected}>
                  <span className="h-full" style={{ backgroundColor: marker.color ?? "#0f766e" }} />
                  <span className="font-bold">{marker.context.timing_position ?? marker.context.position ?? "—"}</span>
                  <span className={cn("font-bold", selected && "text-brand")}>{driverAbbreviation(marker.driver)}</span>
                  <MiniSectorStrip states={marker.context.mini_sector_states} groups={marker.context.mini_sector_groups} />
                </button>
              );
            })}
          </>
        )}
      </div>
    </div>
  );
}

function playbackTimingGap(marker: PlaybackMarker, focusedMarker: PlaybackMarker | null): string {
  if (focusedMarker === null) {
    return formatRaceGap(marker.context.gap_to_leader_seconds, marker.context.gap_to_leader_laps, { leaderLabel: "Leader" });
  }
  if (marker.driver === focusedMarker.driver) return "REF";
  const markerLaps = comparableLapDeficit(marker);
  const focusedLaps = comparableLapDeficit(focusedMarker);
  if (markerLaps !== null && focusedLaps !== null && markerLaps !== focusedLaps) {
    const delta = markerLaps - focusedLaps;
    return `${delta > 0 ? "+" : "−"}${Math.abs(delta)} LAP${Math.abs(delta) === 1 ? "" : "S"}`;
  }
  const markerGap = freshTimingGap(marker);
  const focusedGap = freshTimingGap(focusedMarker);
  if (markerGap === null || focusedGap === null) return "—";
  return formatGapSeconds(markerGap - focusedGap, { signed: true, leaderLabel: "0.000s" });
}

function comparableLapDeficit(marker: PlaybackMarker): number | null {
  if (marker.context.timing_status !== "fresh") return null;
  const laps = marker.context.gap_to_leader_laps;
  if (laps !== null && laps !== undefined && Number.isFinite(laps)) return laps;
  const seconds = marker.context.gap_to_leader_seconds;
  return seconds !== null && seconds !== undefined && Number.isFinite(seconds) ? 0 : null;
}

function freshTimingGap(marker: PlaybackMarker): number | null {
  const gap = marker.context.gap_to_leader_seconds;
  if (marker.context.timing_status !== "fresh" || gap === null || gap === undefined || !Number.isFinite(gap)) return null;
  return gap;
}

function MiniSectorStrip({
  states,
  groups
}: {
  states: PlaybackMarker["context"]["mini_sector_states"];
  groups: PlaybackMarker["context"]["mini_sector_groups"];
}) {
  if (!states.length) return <span className="text-xs text-muted">—</span>;
  const summary = [
    `${states.filter((state) => state === "fastest").length} session best`,
    `${states.filter((state) => state === "faster").length} personal best`,
    `${states.filter((state) => state === "slower").length} slower`,
    `${states.filter((state) => state === "unavailable").length} unavailable`
  ].join(", ");
  return (
    <span className="flex min-w-0 items-center gap-[2px]" aria-label={`Mini sectors: ${summary}`} data-testid="mini-sector-strip">
      {states.map((state, index) => (
        <span
          key={index}
          data-mini-sector-group={groups[index] ?? 0}
          data-mini-sector-state={state}
          className={cn(
            "h-3.5 min-w-[3px] flex-1 rounded-[1px]",
            index > 0 && groups[index] !== groups[index - 1] && "ml-1.5",
            state === "fastest" && TIMING_PERFORMANCE_BACKGROUND.fastest,
            state === "faster" && TIMING_PERFORMANCE_BACKGROUND.personalBest,
            state === "slower" && TIMING_PERFORMANCE_BACKGROUND.slower,
            state === "unavailable" && "bg-slate-300"
          )}
          title={`${groups[index] ? `Sector ${groups[index]} · ` : ""}${state === "fastest" ? "Session best" : state === "faster" ? "Personal best" : state === "slower" ? "Slower" : "Unavailable"}`}
        />
      ))}
    </span>
  );
}

function TyreIcon({
  compound,
  age,
  referenceAge,
  relative = false,
  isReference = false
}: {
  compound: string | null | undefined;
  age: number | null | undefined;
  referenceAge?: number | null;
  relative?: boolean;
  isReference?: boolean;
}) {
  const code = compoundCode(compound);
  const iconByCode: Record<string, string> = {
    S: "/tyres/tire_S_red.svg",
    M: "/tyres/tire_M_yellow.svg",
    H: "/tyres/tire_H_white.svg",
    I: "/tyres/tire_I_green.svg",
    W: "/tyres/tire_W_blue.svg"
  };
  const label = compound?.trim() || "Unknown compound";
  return (
    <span className="flex items-center justify-center gap-1" title={label}>
      {iconByCode[code] ? <img src={iconByCode[code]} alt={label} className="h-4 w-4 shrink-0" /> : <span className="font-bold">{code}</span>}
      <span className={cn("text-[10px] font-semibold", relative ? relativeLapTone(age, referenceAge, isReference) : "text-muted")}>
        {relative ? formatRelativeLaps(age, referenceAge, isReference) : formatTyreAge(age)}
      </span>
    </span>
  );
}

function formatRelativeValue(
  value: number | null | undefined,
  reference: number | null | undefined,
  isReference: boolean
): string {
  if (isReference) return "REF";
  if (value === null || value === undefined || !Number.isFinite(value) || reference === null || reference === undefined || !Number.isFinite(reference)) return "—";
  const delta = value - reference;
  if (Math.abs(delta) <= 0.0005) return "0.000";
  return `${delta > 0 ? "+" : "−"}${Math.abs(delta).toFixed(3)}`;
}

function formatRelativeLaps(
  value: number | null | undefined,
  reference: number | null | undefined,
  isReference: boolean
): string {
  if (isReference) return "REF";
  if (value === null || value === undefined || !Number.isFinite(value) || reference === null || reference === undefined || !Number.isFinite(reference)) return "—";
  const delta = Math.round(value - reference);
  if (delta === 0) return "0L";
  return `${delta > 0 ? "+" : "−"}${Math.abs(delta)}L`;
}

function relativeValueTone(
  value: number | null | undefined,
  reference: number | null | undefined,
  isReference: boolean
): string {
  if (isReference) return "text-brand";
  if (value === null || value === undefined || !Number.isFinite(value) || reference === null || reference === undefined || !Number.isFinite(reference)) return "text-muted";
  const delta = value - reference;
  if (Math.abs(delta) <= 0.0005) return "text-purple-700";
  return delta < 0 ? "text-emerald-700" : "text-amber-700";
}

function relativeLapTone(
  value: number | null | undefined,
  reference: number | null | undefined,
  isReference: boolean
): string {
  if (isReference) return "text-brand";
  if (value === null || value === undefined || !Number.isFinite(value) || reference === null || reference === undefined || !Number.isFinite(reference)) return "text-muted";
  const delta = Math.round(value - reference);
  if (delta === 0) return "text-muted";
  return delta < 0 ? "text-emerald-700" : "text-amber-700";
}

function lastLapToneClass(
  lastLap: number | null | undefined,
  personalBest: number | null | undefined,
  sessionBest: number | null
): string {
  if (lastLap === null || lastLap === undefined || !Number.isFinite(lastLap)) return "text-muted";
  if (sessionBest !== null && Math.abs(lastLap - sessionBest) <= 0.0005) return TIMING_PERFORMANCE_TEXT.fastest;
  if (personalBest !== null && personalBest !== undefined && Number.isFinite(personalBest) && Math.abs(lastLap - personalBest) <= 0.0005) return TIMING_PERFORMANCE_TEXT.personalBest;
  return TIMING_PERFORMANCE_TEXT.slower;
}

function SectorComparison({
  value,
  fastest,
  mode,
  reference,
  relative = false,
  isReference = false,
  comparisonWinner = false,
  comparisonLabel
}: {
  value: number | null;
  fastest: number | null;
  mode: "last" | "best";
  reference?: number | null;
  relative?: boolean;
  isReference?: boolean;
  comparisonWinner?: boolean;
  comparisonLabel?: string;
}) {
  const delta = timingDelta(value, fastest);
  if (relative) {
    return (
      <span className={cn("text-right font-semibold tabular-nums", relativeValueTone(value, reference, isReference))}>
        {formatRelativeValue(value, reference, isReference)}
      </span>
    );
  }
  if (value === null || delta === null) return <span className="text-right text-muted">—</span>;
  const isFastest = Math.abs(delta) <= 0.0005;
  return (
    <span
      className={cn("text-right font-semibold tabular-nums", comparisonWinner ? comparisonWinnerClass() : isFastest ? TIMING_PERFORMANCE_TEXT.fastest : mode === "best" ? TIMING_PERFORMANCE_TEXT.personalBest : TIMING_PERFORMANCE_TEXT.slower)}
      title={comparisonWinner ? `Fastest selected ${comparisonLabel ?? "sector"}` : isFastest ? "Fastest visible sector" : `+${delta.toFixed(3)}s to fastest visible sector`}
      data-comparison-winner={comparisonWinner ? comparisonLabel : undefined}
    >
      {value.toFixed(3)}
    </span>
  );
}

function minimumFinite(values: Array<number | null | undefined>): number | null {
  const finite = values.filter((value): value is number => typeof value === "number" && Number.isFinite(value));
  return finite.length ? Math.min(...finite) : null;
}

function timingDelta(value: number | null | undefined, reference: number | null): number | null {
  if (value === null || value === undefined || !Number.isFinite(value) || reference === null) return null;
  return Math.max(0, value - reference);
}

function isTimingWinner(value: number | null | undefined, fastestSelected: number | null) {
  return value !== null && value !== undefined && Number.isFinite(value) && fastestSelected !== null && Math.abs(value - fastestSelected) <= 0.0005;
}

function comparisonWinnerClass() {
  return cn(TIMING_PERFORMANCE_TEXT.fastest, "rounded-sm bg-[#bd29c1]/10");
}

function sumCompleteSectors(values: Array<number | null>) {
  return values.length === 3 && values.every((value) => value !== null) ? values.reduce<number>((sum, value) => sum + Number(value), 0) : null;
}

function PlaybackDebugDetails({ marker }: { marker: PlaybackMarker }) {
  return (
    <div className="grid grid-cols-2 gap-x-3 gap-y-1 rounded bg-slate-100 p-2 font-mono text-[9px] text-muted" data-testid={`playback-debug-${marker.driver}`}>
      <span>map {marker.status}</span>
      <span>timing {marker.context.timing_status}</span>
      <span>interp {marker.interpolation_method}</span>
      <span>age {marker.context.timing_sample_age_seconds ?? "—"}s</span>
      <span className="col-span-2 truncate">source {marker.context.gap_source ?? "—"} / {marker.context.timing_app_source ?? "—"}</span>
    </div>
  );
}

function driverAbbreviation(driver: string): string {
  return driver.trim().toUpperCase().slice(0, 3) || "—";
}

function compoundCode(compound: string | null | undefined): string {
  const normalized = compound?.trim().toUpperCase();
  const codes: Record<string, string> = {
    SOFT: "S",
    MEDIUM: "M",
    HARD: "H",
    INTERMEDIATE: "I",
    WET: "W"
  };
  return normalized ? codes[normalized] ?? normalized.slice(0, 1) : "—";
}

function formatTyreAge(value: number | null | undefined): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return "—";
  return `${Math.max(0, Math.round(value))}L`;
}

function formatLapTime(value: number | null | undefined): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return "—";
  const minutes = Math.floor(value / 60);
  const seconds = value - minutes * 60;
  return minutes > 0 ? `${minutes}:${seconds.toFixed(3).padStart(6, "0")}` : seconds.toFixed(3);
}

function formatSectors(values: Array<number | null>): string {
  if (!values.length || values.every((value) => value === null)) return "—";
  return values.map((value, index) => `S${index + 1} ${value === null ? "—" : value.toFixed(3)}`).join(" · ");
}

function playbackDebugEnabled(): boolean {
  if (typeof window === "undefined") return false;
  const value = new URLSearchParams(window.location.search).get("debug");
  return value === "" || value === "1" || value?.toLowerCase() === "true";
}

function formatGapSeconds(
  value: number | null | undefined,
  options: { signed?: boolean; leaderLabel?: string } = {}
): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return "—";
  if (Math.abs(value) < 0.0005) return options.leaderLabel ?? "0.000s";
  const prefix = options.signed && value > 0 ? "+" : "";
  return `${prefix}${value.toFixed(3)}s`;
}

function formatRaceGap(
  seconds: number | null | undefined,
  laps: number | null | undefined,
  options: { leaderLabel?: string } = {}
): string {
  if (laps !== null && laps !== undefined && Number.isFinite(laps)) {
    return `+${laps} LAP${laps === 1 ? "" : "S"}`;
  }
  return formatGapSeconds(seconds, options);
}

type PlaybackMapView = {
  scale: number;
  panX: number;
  panY: number;
  rotationDeg: number;
};

type PlaybackMapDrag = {
  pointerId: number;
  startX: number;
  startY: number;
  panX: number;
  panY: number;
  moved: boolean;
};

function PlaybackMap({
  points,
  markers,
  selectedDrivers,
  onToggleDriver
}: {
  points: TrackMapPoint[];
  markers: PlaybackMarker[];
  selectedDrivers: string[];
  onToggleDriver: (driver: string) => void;
}) {
  const [view, setView] = useState<PlaybackMapView>(() => fitPlaybackMapView(points));
  const [drag, setDrag] = useState<PlaybackMapDrag | null>(null);
  const mapLayerRef = useRef<SVGGElement | null>(null);
  const boundsKey = points.map((point) => `${point.display_x}:${point.display_y}`).join("|");

  useEffect(() => {
    setView(fitPlaybackMapView(points));
  }, [boundsKey]);

  const bounds = playbackDisplayBounds(points);
  const centerX = (bounds.minimumX + bounds.maximumX) / 2;
  const centerY = (bounds.minimumY + bounds.maximumY) / 2;
  const transform = `translate(${view.panX} ${view.panY}) translate(50 50) rotate(${view.rotationDeg}) scale(${view.scale}) translate(${-centerX} ${-centerY})`;
  const visualSizeScale = 1 / Math.max(view.scale, 0.75);
  const hitSizeScale = 1 / Math.max(view.scale, 0.55);
  const selectedDriverSet = new Set(selectedDrivers);
  const selectedMarkers = markers.filter((marker) => selectedDriverSet.has(marker.driver));
  const focusedMarker = selectedMarkers.length === 1 ? selectedMarkers[0] : null;
  const focusedMiniSectorStates = focusedMarker?.context.mini_sector_states ?? [];
  const focusedMiniSectorGroups = focusedMarker?.context.mini_sector_groups ?? [];
  const miniSectorTrackSegments = useMemo(
    () => playbackMiniSectorTrackSegments(points, focusedMiniSectorStates, focusedMiniSectorGroups),
    [points, focusedMiniSectorStates, focusedMiniSectorGroups]
  );
  const officialSectorTrackSegments = useMemo(
    () => playbackOfficialSectorTrackSegments(points, selectedMarkers),
    [points, markers, selectedDrivers]
  );
  const renderedMarkers = markers.flatMap((marker, markerIndex) => {
    if (marker.display_x === null || marker.display_x === undefined || marker.display_y === null || marker.display_y === undefined) return [];
    const displayX = marker.display_x;
    const displayY = marker.display_y;
    const selected = selectedDriverSet.has(marker.driver);
    const dimmed = selectedDrivers.length > 0 && !selected;
    const labelOffset = ((markerIndex % 5) - 2) * 3.1 * visualSizeScale;
    const markerOpacity = marker.status === "stale" ? 0.55 : 1;
    const radius = (selected ? 4.2 : 3.2) * visualSizeScale;
    const selectedRingRadius = 5.7 * visualSizeScale;
    const hitRadius = Math.max(8.6 * hitSizeScale, selectedRingRadius + 1.8 * visualSizeScale);
    return [
      {
        marker,
        displayX,
        displayY,
        selected,
        dimmed,
        labelOffset,
        markerOpacity,
        radius,
        selectedRingRadius,
        hitRadius
      }
    ];
  });

  function zoomMap(factor: number) {
    setView((current) => ({
      ...current,
      scale: clampNumber(current.scale * factor, 0.35, 10)
    }));
  }

  function rotateMap(delta: number) {
    setView((current) => ({
      ...current,
      rotationDeg: normalizeRotation(current.rotationDeg + delta)
    }));
  }

  function fitMap() {
    setView((current) => ({
      ...fitPlaybackMapView(points),
      rotationDeg: current.rotationDeg
    }));
  }

  function resetMap() {
    setView(fitPlaybackMapView(points));
  }

  function startPan(event: PointerEvent<SVGSVGElement>) {
    event.currentTarget.setPointerCapture(event.pointerId);
    setDrag({
      pointerId: event.pointerId,
      startX: event.clientX,
      startY: event.clientY,
      panX: view.panX,
      panY: view.panY,
      moved: false
    });
  }

  function movePan(event: PointerEvent<SVGSVGElement>) {
    if (!drag || drag.pointerId !== event.pointerId) return;
    const rect = event.currentTarget.getBoundingClientRect();
    const deltaX = ((event.clientX - drag.startX) / Math.max(rect.width, 1)) * 108;
    const deltaY = ((event.clientY - drag.startY) / Math.max(rect.height, 1)) * 108;
    setDrag({ ...drag, moved: drag.moved || Math.abs(deltaX) > 0.4 || Math.abs(deltaY) > 0.4 });
    setView((current) => ({
      ...current,
      panX: clampNumber(drag.panX + deltaX, -80, 80),
      panY: clampNumber(drag.panY + deltaY, -80, 80)
    }));
  }

  function endPan(event: PointerEvent<SVGSVGElement>) {
    if (drag?.pointerId === event.pointerId) setDrag(null);
  }

  function wheelZoom(event: WheelEvent<SVGSVGElement>) {
    event.preventDefault();
    zoomMap(event.deltaY < 0 ? 1.15 : 0.87);
  }

  function focusNearestMarker(event: MouseEvent<SVGCircleElement>, fallbackDriver: string) {
    event.stopPropagation();
    const svg = event.currentTarget.ownerSVGElement;
    const inverseTransform = mapLayerRef.current?.getScreenCTM()?.inverse();
    if (!svg || !inverseTransform) {
      onToggleDriver(fallbackDriver);
      return;
    }

    const pointer = svg.createSVGPoint();
    pointer.x = event.clientX;
    pointer.y = event.clientY;
    const mapPoint = pointer.matrixTransform(inverseTransform);
    let nearestDriver = fallbackDriver;
    const fallbackMarker = renderedMarkers.find(({ marker }) => marker.driver === fallbackDriver);
    let nearestDistance = fallbackMarker
      ? (mapPoint.x - fallbackMarker.displayX) ** 2 + (mapPoint.y - fallbackMarker.displayY) ** 2
      : Number.POSITIVE_INFINITY;

    for (const { marker, displayX, displayY } of renderedMarkers) {
      const deltaX = mapPoint.x - displayX;
      const deltaY = mapPoint.y - displayY;
      const distance = deltaX * deltaX + deltaY * deltaY;
      if (distance + 1e-6 < nearestDistance) {
        nearestDistance = distance;
        nearestDriver = marker.driver;
      }
    }

    onToggleDriver(nearestDriver);
  }

  return (
    <div className="relative rounded-md border border-line bg-slate-50 p-3">
      <div className="absolute bottom-3 left-3 z-20 flex flex-wrap items-center gap-1" data-testid="playback-map-controls">
        <Button className="h-8 min-h-8 px-2" icon={<ZoomIn className="h-4 w-4" />} aria-label="Zoom map in" data-testid="playback-map-zoom-in" onClick={() => zoomMap(1.2)} />
        <Button className="h-8 min-h-8 px-2" icon={<ZoomOut className="h-4 w-4" />} aria-label="Zoom map out" data-testid="playback-map-zoom-out" onClick={() => zoomMap(1 / 1.2)} />
        <Button className="h-8 min-h-8 px-2" icon={<RotateCcw className="h-4 w-4" />} aria-label="Rotate map left" data-testid="playback-map-rotate-left" onClick={() => rotateMap(-15)} />
        <Button className="h-8 min-h-8 px-2" icon={<RotateCw className="h-4 w-4" />} aria-label="Rotate map right" data-testid="playback-map-rotate-right" onClick={() => rotateMap(15)} />
        <Button className="h-8 min-h-8 px-2" icon={<Maximize2 className="h-4 w-4" />} aria-label="Fit map" data-testid="playback-map-fit" onClick={fitMap} />
        <Button className="h-8 min-h-8 px-2" icon={<RefreshCw className="h-4 w-4" />} aria-label="Reset map" data-testid="playback-map-reset" onClick={resetMap} />
      </div>
      <svg
        className="h-[min(58vh,480px)] w-full cursor-grab touch-none active:cursor-grabbing xl:h-[calc(100vh-17.5rem)] xl:min-h-[440px] xl:max-h-[640px]"
        data-testid="race-playback-map"
        role="img"
        viewBox="-4 -4 108 108"
        onPointerDown={startPan}
        onPointerMove={movePan}
        onPointerUp={endPan}
        onPointerCancel={endPan}
        onWheel={wheelZoom}
      >
        <g data-testid="playback-map-layer" transform={transform} ref={mapLayerRef}>
          <polyline points={polylinePoints(points)} fill="none" stroke="#94a3b8" strokeWidth={2.5 * visualSizeScale} strokeLinecap="round" strokeLinejoin="round" />
          {miniSectorTrackSegments.map((segment) => (
            <polyline
              key={segment.index}
              points={segment.points}
              fill="none"
              stroke={miniSectorStateColor(segment.state)}
              strokeWidth={3.6 * visualSizeScale}
              strokeLinecap="butt"
              strokeLinejoin="round"
              data-testid={`playback-map-mini-sector-${segment.index}`}
              data-mini-sector-state={segment.state}
              data-mini-sector-group={segment.group}
              data-start-distance={segment.startDistance}
              data-end-distance={segment.endDistance}
              pointerEvents="none"
            />
          ))}
          {officialSectorTrackSegments.map((segment) => (
            <polyline
              key={segment.sector}
              points={segment.points}
              fill="none"
              stroke={segment.color}
              strokeWidth={4.2 * visualSizeScale}
              strokeLinecap="butt"
              strokeLinejoin="round"
              data-testid={`playback-map-sector-${segment.sector}`}
              data-sector={segment.sector}
              data-driver={segment.driver}
              data-sector-time={segment.time}
              data-start-distance={segment.startDistance}
              data-end-distance={segment.endDistance}
              pointerEvents="none"
            />
          ))}
          {renderedMarkers.map(({ marker, displayX, displayY, hitRadius }) => (
            <circle
              key={`${marker.driver}-hitbox`}
              cx={displayX}
              cy={displayY}
              r={hitRadius}
              fill="transparent"
              stroke="none"
              pointerEvents="all"
              data-testid={`playback-marker-hitbox-${marker.driver}`}
              onPointerDown={(event) => event.stopPropagation()}
              onClick={(event) => focusNearestMarker(event, marker.driver)}
            />
          ))}
          {renderedMarkers.map(({ marker, displayX, displayY, selected, dimmed, markerOpacity, radius, selectedRingRadius }) => {
            return (
              <g key={marker.driver}>
                <title>{`${marker.driver} ${marker.status}`}</title>
                {selected && (
                  <circle
                    cx={displayX}
                    cy={displayY}
                    r={selectedRingRadius}
                    fill="none"
                    stroke="#0f172a"
                    strokeWidth={1.4 * visualSizeScale}
                    opacity="0.9"
                    pointerEvents="none"
                  />
                )}
                <circle
                  cx={displayX}
                  cy={displayY}
                  r={radius}
                  fill={marker.color ?? "#0f766e"}
                  opacity={dimmed ? 0.32 : markerOpacity}
                  stroke={selected ? "#0f172a" : "#ffffff"}
                  strokeWidth={(selected ? 1.8 : 1.25) * visualSizeScale}
                  data-testid={`playback-marker-${marker.driver}`}
                  pointerEvents="all"
                  onPointerDown={(event) => event.stopPropagation()}
                  onClick={(event) => focusNearestMarker(event, marker.driver)}
                />
              </g>
            );
          })}
          {renderedMarkers.map(({ marker, displayX, displayY, dimmed, labelOffset }) => (
            <g
              key={`${marker.driver}-label`}
              transform={`translate(${displayX} ${displayY}) rotate(${-view.rotationDeg})`}
              data-testid={`playback-label-${marker.driver}`}
              pointerEvents="none"
            >
              <text
                x={3.8 * visualSizeScale}
                y={-3.2 * visualSizeScale + labelOffset}
                className="fill-slate-900 font-semibold"
                fontSize={3.7 * visualSizeScale}
                opacity={dimmed ? 0.45 : 1}
              >
                {marker.driver}
              </text>
            </g>
          ))}
        </g>
      </svg>
    </div>
  );
}

function PlaybackTimeline({
  mode,
  payload,
  lapBounds,
  timeBounds,
  timeView,
  lapValue,
  timeValue,
  loading,
  timeAvailable,
  onModeChange,
  onLapChange,
  onTimeChange,
  onZoomIn,
  onZoomOut,
  onFit
}: {
  mode: PlaybackMode;
  payload: PlaybackPayload;
  lapBounds: TrackBounds;
  timeBounds: TrackBounds | null;
  timeView: TrackBounds | null;
  lapValue: number;
  timeValue: number;
  loading: boolean;
  timeAvailable: boolean;
  onModeChange: (mode: PlaybackMode) => void;
  onLapChange: (value: number) => void;
  onTimeChange: (value: number) => void;
  onZoomIn: () => void;
  onZoomOut: () => void;
  onFit: () => void;
}) {
  const bounds = mode === "lap" ? lapBounds : timeView ?? timeBounds;
  const value = mode === "lap" ? lapValue : timeValue;
  const disabled = bounds === null;
  const minimum = bounds?.minimum ?? 0;
  const maximum = bounds?.maximum ?? minimum;
  const span = Math.max(maximum - minimum, 0);
  const step = mode === "lap" ? 1 : Math.max(span / 600, 0.05);
  const ticks = payload.leader_lap_markers.filter((marker) => {
    const tickValue = mode === "lap" ? marker.lap_number : marker.session_time_seconds;
    return tickValue >= minimum && tickValue <= maximum;
  });
  const tickStride = Math.max(1, Math.ceil(ticks.length / 12));
  const displayTicks = ticks.filter((_, index) => index % tickStride === 0 || index === ticks.length - 1);
  const label = mode === "lap"
    ? `Lap ${Math.round(lapValue)}`
    : formatSessionTime(timeValue);

  return (
    <div className="grid gap-2 rounded-md border border-line bg-slate-50 p-2 xl:h-full xl:min-h-0 xl:grid-rows-[auto_auto_auto_minmax(0,1fr)]" data-testid="race-playback-timeline">
      <div className="flex flex-wrap items-center justify-between gap-1 xl:grid xl:justify-items-center">
        <div className="text-xs font-semibold text-ink">Timeline</div>
        <div className="text-xs font-semibold tabular-nums text-ink">{label}</div>
      </div>
      <div className="flex items-center justify-center gap-1">
        <Button
          className="h-7 min-h-7 px-2 text-[10px]"
          variant={mode === "time" ? "primary" : "secondary"}
          onClick={() => onModeChange("time")}
          disabled={!timeAvailable}
        >
          Time
        </Button>
        <Button className="h-7 min-h-7 px-2 text-[10px]" variant={mode === "lap" ? "primary" : "secondary"} onClick={() => onModeChange("lap")}>Lap</Button>
        {loading && <Loader2 className="h-3.5 w-3.5 animate-spin text-muted" aria-label="Loading playback" />}
      </div>
      <div className="flex justify-center gap-1">
        <Button className="h-7 min-h-7 px-1.5" icon={<ZoomIn className="h-3.5 w-3.5" />} aria-label="Zoom in" onClick={onZoomIn} disabled={mode !== "time" || !timeBounds} />
        <Button className="h-7 min-h-7 px-1.5" icon={<ZoomOut className="h-3.5 w-3.5" />} aria-label="Zoom out" onClick={onZoomOut} disabled={mode !== "time" || !timeBounds} />
        <Button className="h-7 min-h-7 px-1.5" icon={<Maximize2 className="h-3.5 w-3.5" />} aria-label="Fit timeline" onClick={onFit} disabled={mode !== "time" || !timeBounds} />
      </div>
      <div className="relative hidden min-h-0 xl:block" data-testid="race-playback-timeline-vertical">
        <div className="absolute bottom-1 left-1/2 top-1 w-1 -translate-x-1/2 rounded bg-slate-300" />
        {displayTicks.map((marker) => {
          const tickValue = mode === "lap" ? marker.lap_number : marker.session_time_seconds;
          const top = span > 0 ? (1 - ((tickValue - minimum) / span)) * 100 : 100;
          return (
            <div
              key={`${marker.lap_number}-${marker.session_time_seconds}`}
              className="absolute left-1/2 flex -translate-x-1/2 -translate-y-1/2 items-center"
              style={{ top: `${top}%` }}
            >
              <div className="h-px w-5 bg-slate-500" />
              <div className="ml-1 whitespace-nowrap text-[9px] font-medium text-muted">L{marker.lap_number}</div>
            </div>
          );
        })}
        <input
          className="absolute bottom-1 left-1/2 top-1 h-[calc(100%-0.5rem)] w-5 -translate-x-1/2 cursor-pointer bg-transparent accent-teal-700"
          data-testid="race-playback-timeline-slider-vertical"
          aria-label="Playback timeline"
          type="range"
          min={minimum}
          max={maximum}
          step={step}
          value={clampNumber(value, minimum, maximum)}
          style={{ writingMode: "vertical-lr", direction: "rtl" }}
          onChange={(event) => {
            const next = Number(event.target.value);
            if (mode === "lap") onLapChange(next);
            else onTimeChange(next);
          }}
          disabled={disabled || span <= 0}
        />
        <span className="absolute left-1 top-0 text-[9px] tabular-nums text-muted">{mode === "lap" ? `L${maximum}` : formatSessionTime(maximum)}</span>
        <span className="absolute bottom-0 left-1 text-[9px] tabular-nums text-muted">{mode === "lap" ? `L${minimum}` : formatSessionTime(minimum)}</span>
      </div>
      <div className="xl:hidden">
        <div className="relative h-12">
          <div className="absolute inset-x-0 top-6 h-1 rounded bg-slate-300" />
          {displayTicks.map((marker) => {
            const tickValue = mode === "lap" ? marker.lap_number : marker.session_time_seconds;
            const left = span > 0 ? ((tickValue - minimum) / span) * 100 : 0;
            return (
              <div
                key={`${marker.lap_number}-${marker.session_time_seconds}`}
                className="absolute top-1 h-9 -translate-x-1/2"
                style={{ left: `${left}%` }}
              >
                <div className="mx-auto h-8 w-px bg-slate-500" />
                <div className="mt-0.5 whitespace-nowrap text-[10px] font-medium text-muted">L{marker.lap_number}</div>
              </div>
            );
          })}
          <input
            className="absolute inset-x-0 top-[18px] h-5 w-full cursor-pointer bg-transparent accent-teal-700"
            data-testid="race-playback-timeline-slider"
            aria-label="Playback timeline"
            type="range"
            min={minimum}
            max={maximum}
            step={step}
            value={clampNumber(value, minimum, maximum)}
            onChange={(event) => {
              const next = Number(event.target.value);
              if (mode === "lap") onLapChange(next);
              else onTimeChange(next);
            }}
            disabled={disabled || span <= 0}
          />
        </div>
        <div className="flex justify-between text-xs tabular-nums text-muted">
          <span>{mode === "lap" ? `L${minimum}` : formatSessionTime(minimum)}</span>
          <span>{mode === "lap" ? `L${maximum}` : formatSessionTime(maximum)}</span>
        </div>
      </div>
    </div>
  );
}

function playbackLapBounds(payload: PlaybackPayload): TrackBounds | null {
  const laps = objectValue(payload.bounds.laps);
  const mode = payload.available_modes.lap;
  const minimum = typeof laps.minimum === "number" ? laps.minimum : typeof mode?.minimum === "number" ? mode.minimum : null;
  const maximum = typeof laps.maximum === "number" ? laps.maximum : typeof mode?.maximum === "number" ? mode.maximum : null;
  if (minimum === null || maximum === null || !Number.isFinite(minimum) || !Number.isFinite(maximum)) return null;
  return { minimum, maximum };
}

function playbackTimeBounds(payload: PlaybackPayload): TrackBounds | null {
  const sessionTime = objectValue(payload.bounds.session_time);
  const mode = payload.available_modes.time;
  const minimum = typeof sessionTime.minimum === "number" ? sessionTime.minimum : typeof mode?.minimum === "number" ? mode.minimum : null;
  const maximum = typeof sessionTime.maximum === "number" ? sessionTime.maximum : typeof mode?.maximum === "number" ? mode.maximum : null;
  if (minimum === null || maximum === null || !Number.isFinite(minimum) || !Number.isFinite(maximum)) return null;
  return { minimum, maximum };
}

function playbackTimeView(bounds: TrackBounds, cursor: number, requestedSpan: number | null): TrackBounds {
  const fullSpan = Math.max(bounds.maximum - bounds.minimum, 0);
  if (fullSpan <= 0) return bounds;
  const span = clampNumber(requestedSpan ?? fullSpan, Math.min(fullSpan, 10), fullSpan);
  const start = clampNumber(cursor - span / 2, bounds.minimum, bounds.maximum - span);
  return { minimum: start, maximum: start + span };
}

function playbackDisplayBounds(points: TrackMapPoint[]) {
  const finitePoints = points.filter((point) => Number.isFinite(point.display_x) && Number.isFinite(point.display_y));
  if (finitePoints.length === 0) {
    return { minimumX: 0, maximumX: 100, minimumY: 0, maximumY: 100 };
  }
  return {
    minimumX: Math.min(...finitePoints.map((point) => point.display_x)),
    maximumX: Math.max(...finitePoints.map((point) => point.display_x)),
    minimumY: Math.min(...finitePoints.map((point) => point.display_y)),
    maximumY: Math.max(...finitePoints.map((point) => point.display_y))
  };
}

function fitPlaybackMapView(points: TrackMapPoint[]): PlaybackMapView {
  const bounds = playbackDisplayBounds(points);
  const width = Math.max(bounds.maximumX - bounds.minimumX, 1);
  const height = Math.max(bounds.maximumY - bounds.minimumY, 1);
  const scale = clampNumber(Math.min(92 / width, 92 / height), 0.35, 10);
  return { scale, panX: 0, panY: 0, rotationDeg: 0 };
}

function normalizeRotation(value: number) {
  const normalized = value % 360;
  return normalized > 180 ? normalized - 360 : normalized < -180 ? normalized + 360 : normalized;
}

function formatSessionTime(value: number) {
  if (!Number.isFinite(value)) return "None";
  const minutes = Math.floor(value / 60);
  const seconds = value - minutes * 60;
  return `${minutes}:${seconds.toFixed(1).padStart(4, "0")}`;
}

function WeekendRecordPanel({
  analysis,
  view,
  exportWeekend,
  pending = false
}: {
  analysis: AnalysisView["analysis"];
  view: "story" | "evidence" | "preview" | "export";
  exportWeekend?: () => void;
  pending?: boolean;
}) {
  const weekend = analysis.weekend_synthesis;
  if (!weekend) return null;
  const storyClaims = weekend.summary_claim_ids
    .map((claimId) => weekend.claims.find((claim) => claim.claim_id === claimId))
    .filter((claim) => claim !== undefined);
  if (view === "story") {
    return <div className="grid gap-4">
      <Panel title="Standard Weekend Story" actions={<StatusBadge value={weekend.readiness.ready ? "ready" : "blocked"} />}>
        <div className="grid gap-3">
          <div><h2 className="text-xl font-semibold text-ink">{weekend.editorial.headline}</h2><p className="mt-1 text-sm text-muted">{weekend.editorial.standfirst}</p></div>
          <p className="text-sm text-ink">{weekend.editorial.lede}</p>
          <dl className="grid gap-3 sm:grid-cols-3">
            <Metric label="Event" value={`${weekend.event.season} ${weekend.event.event_name}`} />
            <Metric label="Claims" value={weekend.claims.length} />
            <Metric label="Figures" value={weekend.figures.length} />
          </dl>
        </div>
      </Panel>
      <Panel title="Weekend Story claims"><div className="grid gap-2">{storyClaims.map((claim) => <article key={claim.claim_id} className="rounded-md border border-line bg-panel p-3"><p className="text-sm text-ink">{claim.text}</p><span className="mt-2 block font-mono text-xs text-muted">{claim.claim_id}</span></article>)}</div></Panel>
    </div>;
  }
  if (view === "evidence") {
    return <div className="grid gap-4">
      <Panel title="Weekend Evidence" actions={<StatusBadge value={weekend.readiness.ready ? "current" : "blocked"} />}>
        <div className="grid min-w-0 gap-2">{weekend.inventory.map((item) => <article key={item.session_id} className="min-w-0 rounded-md border border-line bg-panel p-3"><div className="flex flex-wrap items-center justify-between gap-2"><span className="font-medium uppercase text-ink">{item.session_kind}</span><StatusBadge value={item.source_status} /></div><p className="mt-1 text-xs text-muted">{item.inclusion_reason}</p><span className="mt-2 block break-all font-mono text-xs text-muted">{item.source_fingerprint}</span></article>)}</div>
      </Panel>
      <Panel title="Claim provenance"><div className="grid min-w-0 gap-2">{weekend.claims.map((claim) => <details key={claim.claim_id} className="min-w-0 rounded-md border border-line bg-panel p-3"><summary className="cursor-pointer text-sm font-medium text-ink" onKeyDown={(event) => { if (event.key === "Enter" || event.key === " ") { event.preventDefault(); const details = event.currentTarget.parentElement as HTMLDetailsElement; details.open = !details.open; } }}>{claim.text}</summary><div className="mt-2 grid min-w-0 gap-1 break-all font-mono text-xs text-muted"><span>Sessions: {claim.source_session_ids.join(", ")}</span><span>Results: {claim.source_result_ids.join(", ")}</span><span>Assets: {claim.source_chart_asset_ids.join(", ") || "None"}</span></div></details>)}</div></Panel>
    </div>;
  }
  if (view === "preview") {
    const sectionClaims = (section: "practice_to_grid" | "race_outcome") => weekend.claims.filter((claim) => claim.section === section);
    return <div className="grid gap-4">
      <Panel title="Weekend Preview" actions={<StatusBadge value={weekend.readiness.ready ? "publication_draft_ready" : "review_required"} />}>
        <article className="prose max-w-none"><h1>{weekend.editorial.headline}</h1><p>{weekend.editorial.standfirst}</p><h2>Weekend Story</h2><p>{weekend.editorial.lede}</p><h2>From Practice to the Grid</h2>{sectionClaims("practice_to_grid").map((claim) => <p key={claim.claim_id}>{claim.text}</p>)}<h2>Race Outcome</h2>{sectionClaims("race_outcome").map((claim) => <p key={claim.claim_id}>{claim.text}</p>)}{weekend.expectations.length > 0 && <><h2>Expectations and Outcomes</h2>{weekend.expectations.map((item) => <p key={item.comparison_id}>{item.state.replaceAll("_", " ")}</p>)}</>}<h2>Evidence and Limitations</h2>{weekend.limitations.map((value) => <p key={value}>{value}</p>)}<p>{weekend.editorial.conclusion}</p></article>
      </Panel>
    </div>;
  }
  return <div className="grid gap-4">
    <Panel title="Weekend Export" actions={<div className="flex items-center gap-2"><StatusBadge value={weekend.readiness.ready ? "ready" : "blocked"} /><Button variant="primary" icon={<Download className="h-4 w-4" />} onClick={exportWeekend} disabled={!weekend.readiness.ready} loading={pending}>Export weekend</Button></div>}>
      {pending && <div className="mb-4"><LoadingProgress label="Exporting weekend story" detail="Validating and packaging the composed weekend report" /></div>}
      <dl className="grid gap-3 sm:grid-cols-3"><Metric label="Readiness" value={weekend.readiness.ready ? "Ready" : "Blocked"} /><Metric label="Package" value={analysis.weekend_package_path ? compactPath(analysis.weekend_package_path) : "Not exported"} /><Metric label="Package hash" value={weekend.package_hash.slice(0, 16)} /></dl>
      {weekend.readiness.blockers.length > 0 && <div className="mt-4"><WarningList warnings={weekend.readiness.blockers} /></div>}
    </Panel>
  </div>;
}

function ReportScope({ analysis }: { analysis: AnalysisView["analysis"] }) {
  const target = analysis.sessions.find((session) => session.session_id === analysis.report_target_session_id) ?? analysis.sessions[0] ?? null;
  const included = analysis.charts.filter((chart) => chart.generation_state === "generated" && (!target || chart.target_session_ids.includes(target.session_id)));
  const unavailable = analysis.charts.filter((chart) => target && chart.target_session_ids.includes(target.session_id) && chart.generation_state !== "generated");
  return <div className="grid gap-4">
    <ReportStageHeader stage="Scope" description="The selected session and generated charts define what the report may discuss." />
    <Panel title="Report scope" actions={target ? <StatusBadge value={analysis.report_freshness.evidence.status} /> : undefined}>
      {target ? <div className="grid gap-4">
        <div className="rounded-lg border border-brand/30 bg-teal-50/60 p-4"><span className="text-xs font-semibold uppercase tracking-wide text-brand">Target session</span><div className="mt-1 text-lg font-semibold text-ink">{target.name}</div><div className="text-sm text-muted">{target.session.season} · {target.session.event} · {target.session.session}</div></div>
        <div className="grid gap-2"><h3 className="text-sm font-semibold text-ink">Generated charts in scope</h3>{included.length > 0 ? included.map((chart) => <div key={chart.chart_instance_id} className="flex items-center gap-3 rounded-lg border border-line p-3"><LineChart className="h-5 w-5 text-brand" /><span className="min-w-0 flex-1 truncate font-medium text-ink">{chart.name}</span><StatusBadge value="included" /></div>) : <div className="rounded-lg border border-dashed border-line p-5 text-sm text-muted">Generate at least one chart for this session to establish analytical scope.</div>}</div>
        {unavailable.length > 0 && <div className="text-sm text-muted">{unavailable.length} configured chart{unavailable.length === 1 ? " is" : "s are"} not included until generated.</div>}
      </div> : <div className="rounded-lg border border-dashed border-line p-5 text-sm text-muted">Add a session before preparing a report.</div>}
    </Panel>
  </div>;
}

function StoryEditor({
  analysis,
  savePublication,
  pending
}: {
  analysis: AnalysisView["analysis"] | null;
  savePublication: (plan: PublicationPlan, editorial: PublicationEditorial) => Promise<void>;
  pending: boolean;
}) {
  const authority = analysis?.report_content;
  const [plan, setPlan] = useState<PublicationPlan | null>(authority?.publication_plan ?? null);
  const [editorial, setEditorial] = useState<PublicationEditorial | null>(authority?.publication_editorial ?? null);
  useEffect(() => {
    setPlan(authority?.publication_plan ? structuredClone(authority.publication_plan) : null);
    setEditorial(authority?.publication_editorial ? structuredClone(authority.publication_editorial) : null);
  }, [authority?.evidence_fingerprint, authority?.publication_plan, authority?.publication_editorial]);
  if (!authority || !plan || !editorial) {
    return (
      <Panel title="Story">
        <div className="rounded-md border border-dashed border-line bg-slate-50 p-6 text-sm text-muted">Refresh Evidence to create the publication proposal.</div>
      </Panel>
    );
  }
  const claimById = new Map([...authority.findings, ...authority.conclusions].map((claim) => [claim.finding_id, claim]));
  const updateEditorialValue = (key: "headline" | "standfirst" | "conclusion", value: string) => {
    setEditorial((current) => current ? { ...current, [key]: { ...current[key], value, review_required: false } } : current);
  };
  const qualifying = plan.policy_id === "qualifying-publication-selection";
  const practice = plan.policy_id === "practice-publication-selection";
  const ledeFields = qualifying
    ? [
        ["how_qualifying_unfolded", "How Qualifying Unfolded lede"],
        ["pole_and_cutoff_battles", "Pole and Cutoff Battles lede"],
        ["sector_comparison", "Sector Comparison lede"],
        ["session_context", "Session Context lede"]
      ] as const
    : practice
    ? [
        ["session_context", "Session Context lede"],
        ["official_classification", "Official Classification lede"],
        ["relevant_runs", "Relevant Runs lede"],
        ["matched_long_run_comparison", "Matched Long-Run Comparison lede"],
        ["observed_run_trend", "Observed Run Trend lede"]
      ] as const
    : [
        ["how_the_race_developed", "How the Race Developed lede"],
        ["pace_and_strategy", "Pace and Strategy lede"]
      ] as const;
  const updateLede = (section: string, value: string) => setEditorial((current) => current ? {
    ...current,
    section_ledes: {
      ...current.section_ledes,
      [section]: { value, provenance: "human", dependency_fingerprints: [], review_required: false }
    }
  } : current);
  return (
    <div className="grid gap-4">
      <ReportStageHeader stage="Story" description="Choose the findings and charts that matter, then shape the reader-facing narrative." />
      <Panel title="Story" actions={<Button variant="primary" icon={<Save className="h-4 w-4" />} onClick={() => void savePublication(plan, editorial)} loading={pending}>Save story</Button>}>
        <div className="grid gap-4">
          <dl className="grid gap-3 sm:grid-cols-3">
            <Metric label="State" value={authority.publication_readiness.state.replaceAll("_", " ")} />
            <Metric label="Selected claims" value={plan.claims.filter((item) => item.included).length} />
            <Metric label="Selected charts" value={plan.charts.filter((item) => item.included).length} />
          </dl>
          <Field label="Headline" value={editorial.headline.value} onChange={(event) => updateEditorialValue("headline", event.target.value)} aria-label="Publication headline" />
          <TextAreaField label="Standfirst" value={editorial.standfirst.value} onChange={(event) => updateEditorialValue("standfirst", event.target.value)} aria-label="Publication standfirst" />
          {ledeFields.map(([section, label]) => (
            <TextAreaField key={section} label={label} value={editorial.section_ledes[section]?.value ?? ""} onChange={(event) => updateLede(section, event.target.value)} />
          ))}
          <TextAreaField label="Conclusion" value={editorial.conclusion.value} onChange={(event) => updateEditorialValue("conclusion", event.target.value)} />
        </div>
      </Panel>
      <Panel title="Canonical claims">
        <div className="grid gap-3">
          {plan.claims.map((placement, index) => {
            const claim = claimById.get(placement.finding_id);
            return (
              <CheckboxField
                key={placement.finding_id}
                label={claim?.finding_type.replaceAll("_", " ") ?? "Claim"}
                description={`${placement.section.replaceAll("_", " ")} · ${claim?.text ?? "Unavailable"}`}
                checked={placement.included}
                onCheckedChange={(included) => setPlan((current) => current ? { ...current, claims: current.claims.map((item, itemIndex) => itemIndex === index ? { ...item, included, selection_mode: "explicit" } : item) } : current)}
              />
            );
          })}
        </div>
      </Panel>
      <Panel title="Purposeful charts">
        <div className="grid gap-4">
          {plan.charts.length === 0 && <div className="rounded-md border border-dashed border-line bg-slate-50 p-6 text-sm text-muted">No useful chart was selected. A measured report remains valid.</div>}
          {plan.charts.map((chart, index) => (
            <section key={chart.chart_instance_id} className="grid gap-3 rounded-md border border-line p-4">
              <CheckboxField label={chart.chart_instance_id} description={chart.purpose} checked={chart.included} onCheckedChange={(included) => setPlan((current) => current ? { ...current, charts: current.charts.map((item, itemIndex) => itemIndex === index ? { ...item, included, selection_mode: "explicit" } : item) } : current)} />
              <Field label="Purpose" value={chart.purpose} onChange={(event) => setPlan((current) => current ? { ...current, charts: current.charts.map((item, itemIndex) => itemIndex === index ? { ...item, purpose: event.target.value, selection_mode: "explicit" } : item) } : current)} />
              <TextAreaField label="Caption" value={chart.caption.value} onChange={(event) => setPlan((current) => current ? { ...current, charts: current.charts.map((item, itemIndex) => itemIndex === index ? { ...item, caption: { ...item.caption, value: event.target.value, review_required: false } } : item) } : current)} />
              <TextAreaField label="Alt text" value={chart.alt_text.value} onChange={(event) => setPlan((current) => current ? { ...current, charts: current.charts.map((item, itemIndex) => itemIndex === index ? { ...item, alt_text: { ...item.alt_text, value: event.target.value, review_required: false } } : item) } : current)} />
            </section>
          ))}
        </div>
      </Panel>
    </div>
  );
}

function PublicationPreview({ analysis, packageView, packageLoading }: { analysis: AnalysisView["analysis"] | null; packageView: PackageView | null; packageLoading: boolean }) {
  const readiness = analysis?.report_content?.publication_readiness;
  return (
    <div className="grid gap-4">
      <ReportStageHeader stage="Preview" description="Review the exact reader-facing draft before export." />
      <Panel title="Preview" actions={readiness && <StatusBadge value={readiness.state} />}>
        <dl className="grid gap-3 sm:grid-cols-3">
          <Metric label="Readiness" value={readiness?.ready ? "Publication draft ready" : "Not ready"} />
          <Metric label="Next action" value={readiness?.next_action ?? "Refresh evidence"} />
          <Metric label="Package integrity" value={readiness?.package_integrity ?? "unchecked"} />
        </dl>
        {readiness && readiness.blockers.length > 0 && <div className="mt-4"><WarningList warnings={readiness.blockers} /></div>}
      </Panel>
      {packageLoading ? <LoadingBlock label="Loading preview" /> : <DraftPreview markdown={packageView?.draft_markdown ?? null} />}
    </div>
  );
}

function ReviewEditor({
  analysis,
  packageView,
  refreshReview,
  updateObservation,
  updateReportClaim,
  updateReportPlan,
  pending,
  observationPendingActions
}: {
  analysis: AnalysisView["analysis"] | null;
  packageView: PackageView | null;
  refreshReview: () => void;
  updateObservation: (observationId: string, reviewStatus: ReviewStatus, editedText?: string | null) => Promise<void>;
  updateReportClaim: (claim: ReportClaim, reviewStatus: "pending" | "accepted" | "edited" | "rejected", editedText?: string | null) => Promise<void>;
  updateReportPlan: (plan: ReportPlan) => Promise<void>;
  pending: boolean;
  observationPendingActions: Record<string, ObservationPendingAction>;
}) {
  const observations = packageView?.observations ?? [];
  const authority = analysis?.report_content;
  const reportClaims = packageView?.findings?.length ? packageView.findings : [...(authority?.findings ?? []), ...(authority?.conclusions ?? [])];
  const reviewEntries = packageView?.report_review?.length ? packageView.report_review : (analysis?.report_reviews ?? []);
  const reportReviews = new Map(reviewEntries.map((entry) => [entry.item_id, entry]));
  const reportSections = packageView?.report?.sections?.length ? packageView.report.sections : (authority?.plan.sections ?? []);
  const resultEntries = packageView?.results?.length ? packageView.results : (authority?.results ?? []);
  const assessmentEntries = packageView?.assessments?.length ? packageView.assessments : (authority?.assessments ?? []);
  const reportCharts = new Map<string, ReportEvidence>();
  for (const result of resultEntries) {
    for (const evidence of result.chart_evidence ?? []) reportCharts.set(evidence.chart_instance_id, evidence);
  }
  const operationalStatus = reportOperationalStatus(analysis);
  function changePlan(mutator: (plan: ReportPlan) => void) {
    const currentPlan = packageView?.report ?? authority?.plan;
    if (!currentPlan) return;
    const next = structuredClone(currentPlan);
    mutator(next);
    void updateReportPlan(next);
  }
  return (
    <Panel title="Findings" actions={<Button icon={<RefreshCw className="h-4 w-4" />} onClick={refreshReview} disabled={!analysis} loading={pending}>Refresh findings</Button>}>
      <div className="grid gap-4">
        {pending && <LoadingProgress label="Refreshing findings" detail="Collecting evidence from generated charts and rebuilding report claims" />}
        <dl className="grid gap-3 sm:grid-cols-3">
          <Metric label="State" value={operationalStatus.label} />
          <Metric label="Charts" value={analysis?.charts.length ?? 0} />
          <Metric label="Publishable claims" value={reportClaims.length || observations.length} />
        </dl>
        <div className="grid gap-3">
          {reportClaims.length > 0 || reportSections.some((section) => section.items.some((item) => item.item_type === "chart")) ? (
            reportSections.filter((section) => section.included).map((section, sectionIndex, includedSections) => {
              const planItems = section.items.filter((item) => item.included).filter((item) =>
                item.item_type === "claim"
                  ? reportClaims.some((claim) => claim.finding_id === item.reference_id)
                  : item.item_type === "chart" && reportCharts.has(item.reference_id)
              );
              if (planItems.length === 0) return null;
              return (
                <section key={section.section_id} className="grid gap-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h3 className="text-base font-semibold text-ink">{section.title}</h3>
                    <div className="flex flex-wrap gap-2">
                    <Button onClick={() => changePlan((plan) => {
                      const index = plan.sections.findIndex((item) => item.section_id === section.section_id);
                      if (index > 0) [plan.sections[index - 1], plan.sections[index]] = [plan.sections[index], plan.sections[index - 1]];
                    })} disabled={pending || sectionIndex === 0}>Move section up</Button>
                    <Button onClick={() => changePlan((plan) => {
                      const index = plan.sections.findIndex((item) => item.section_id === section.section_id);
                      if (index >= 0 && index < plan.sections.length - 1) [plan.sections[index], plan.sections[index + 1]] = [plan.sections[index + 1], plan.sections[index]];
                    })} disabled={pending || sectionIndex === includedSections.length - 1}>Move section down</Button>
                    <Button onClick={() => changePlan((plan) => {
                      const target = plan.sections.find((item) => item.section_id === section.section_id);
                      if (target) target.included = false;
                    })} disabled={pending}>Exclude section</Button>
                    </div>
                  </div>
                  {planItems.map((planItem, itemIndex) => {
                    const claim = planItem.item_type === "claim"
                      ? reportClaims.find((value) => value.finding_id === planItem.reference_id)
                      : undefined;
                    const chart = planItem.item_type === "chart" ? reportCharts.get(planItem.reference_id) : undefined;
                    return (
                    <div key={planItem.item_id} className="grid gap-2">
                    {claim ? <ReportClaimCard
                      claim={claim}
                      review={reportReviews.get(claim.finding_id) ?? null}
                      updateReportClaim={updateReportClaim}
                      pendingAction={observationPendingActions[claim.finding_id] ?? null}
                    /> : chart ? <article className="grid gap-2 rounded-md border border-line bg-panel p-3">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="rounded bg-slate-100 px-2 py-1 text-xs text-muted">Chart</span>
                        <span className="font-medium text-ink">{chart.title ?? chart.chart_instance_id}</span>
                      </div>
                      <span className="text-xs text-muted">Explicit report placement</span>
                    </article> : null}
                    <div className="flex flex-wrap justify-end gap-2">
                      <Button onClick={() => changePlan((plan) => {
                        const target = plan.sections.find((item) => item.section_id === section.section_id);
                        const index = target?.items.findIndex((item) => item.item_id === planItem.item_id) ?? -1;
                        if (target && index > 0) [target.items[index - 1], target.items[index]] = [target.items[index], target.items[index - 1]];
                      })} disabled={pending || itemIndex === 0}>Move up</Button>
                      <Button onClick={() => changePlan((plan) => {
                        const target = plan.sections.find((item) => item.section_id === section.section_id);
                        const index = target?.items.findIndex((item) => item.item_id === planItem.item_id) ?? -1;
                        if (target && index >= 0 && index < target.items.length - 1) [target.items[index], target.items[index + 1]] = [target.items[index + 1], target.items[index]];
                      })} disabled={pending || itemIndex === planItems.length - 1}>Move down</Button>
                      <Button onClick={() => changePlan((plan) => {
                        const target = plan.sections.find((item) => item.section_id === section.section_id);
                        const item = target?.items.find((value) => value.item_id === planItem.item_id);
                        if (item) item.included = false;
                      })} disabled={pending}>Exclude {planItem.item_type}</Button>
                    </div>
                    </div>
                  )})}
                </section>
              );
            })
          ) : observations.length > 0 ? (
            observations.map((observation) => (
              <ObservationCard key={observation.observation_id} observation={observation} updateObservation={updateObservation} pendingAction={observationPendingActions[observation.observation_id] ?? null} />
            ))
          ) : (
            <div className="rounded-md border border-dashed border-line bg-slate-50 p-6 text-sm text-muted">No publishable claims. Context, excluded, and unavailable results remain listed in package evidence.</div>
          )}
        </div>
        {assessmentEntries.length > 0 && (
          <details className="rounded-md border border-line bg-slate-50 p-3">
            <summary className="cursor-pointer text-sm font-medium">Result accounting ({assessmentEntries.length})</summary>
            <div className="mt-3 grid gap-2 text-sm">
              {assessmentEntries.map((assessment) => (
                <div key={assessment.assessment_id} className="flex flex-wrap items-start justify-between gap-2 rounded border border-line bg-white p-2">
                  <span>{assessment.result_type}</span>
                  <span className="font-mono text-xs">{assessment.report_disposition} · {assessment.reason_code}</span>
                  <span className="basis-full text-xs text-muted">{assessment.reasons.join(" ")}</span>
                  {assessment.next_action && <span className="basis-full text-xs text-muted">Next action: {assessment.next_action}</span>}
                </div>
              ))}
            </div>
          </details>
        )}
        {(packageView?.report?.sections.some((section) => !section.included || section.items.some((item) => !item.included)) ?? false) && (
          <div className="grid gap-2 rounded-md border border-line bg-slate-50 p-3">
            <span className="text-sm font-medium">Excluded report content</span>
            {packageView?.report?.sections.filter((section) => !section.included).map((section) => (
              <Button key={section.section_id} onClick={() => changePlan((plan) => {
                const target = plan.sections.find((item) => item.section_id === section.section_id);
                if (target) target.included = true;
              })}>Include {section.title}</Button>
            ))}
            {packageView?.report?.sections.flatMap((section) => section.items.filter((item) => !item.included).map((item) => ({ section, item }))).map(({ section, item }) => (
              <Button key={item.item_id} onClick={() => changePlan((plan) => {
                const target = plan.sections.find((value) => value.section_id === section.section_id)?.items.find((value) => value.item_id === item.item_id);
                if (target) target.included = true;
              })}>Include {reportClaims.find((claim) => claim.finding_id === item.reference_id)?.finding_type ?? item.reference_id}</Button>
            ))}
          </div>
        )}
      </div>
    </Panel>
  );
}

function reportOperationalStatus(analysis: AnalysisView["analysis"] | null) {
  const freshness = analysis?.report_freshness;
  if (!freshness || freshness.evidence.status !== "current") return { label: "Evidence changed", action: "Refresh report evidence" };
  if (freshness.review.status !== "current") return { label: "Review required", action: "Review included claims" };
  if (freshness.draft.status !== "current") return { label: "Regenerate draft", action: "Regenerate report draft" };
  return { label: "Report current", action: "Export current report" };
}

function ReportClaimCard({
  claim,
  review,
  updateReportClaim,
  pendingAction
}: {
  claim: ReportClaim;
  review: ReportReviewEntry | null;
  updateReportClaim: (claim: ReportClaim, reviewStatus: "pending" | "accepted" | "edited" | "rejected", editedText?: string | null) => Promise<void>;
  pendingAction: ObservationPendingAction | null;
}) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(review?.edited_text ?? claim.text);
  const status = review?.review_status ?? "pending";
  useEffect(() => {
    setEditing(false);
    setDraft(review?.edited_text ?? claim.text);
  }, [claim.finding_id, claim.text, review?.edited_text]);
  return (
    <article className="grid gap-3 rounded-md border border-line bg-panel p-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <StatusBadge value={status} />
          <span className="text-xs text-muted">Confidence: {claim.confidence}</span>
          {claim.finding_kind === "conclusion" && <span className="rounded bg-teal-50 px-2 py-1 text-xs text-brand">Synthesis</span>}
        </div>
        <div className="flex flex-wrap gap-2">
          <Button icon={<CheckCircle2 className="h-4 w-4" />} onClick={() => updateReportClaim(claim, "accepted")} loading={pendingAction === "accepting"}>Accept</Button>
          <Button icon={<XCircle className="h-4 w-4" />} onClick={() => updateReportClaim(claim, "rejected")} loading={pendingAction === "rejecting"}>Reject</Button>
          <Button icon={<Edit3 className="h-4 w-4" />} onClick={() => setEditing(true)} disabled={pendingAction !== null}>Edit</Button>
          {status !== "pending" && <Button icon={<RotateCcw className="h-4 w-4" />} onClick={() => updateReportClaim(claim, "pending")} loading={pendingAction === "clearing"}>Reset</Button>}
        </div>
      </div>
      {editing ? (
        <div className="grid gap-2">
          <TextAreaField label="Report claim" value={draft} onChange={(event) => setDraft(event.target.value)} />
          <div className="flex justify-end gap-2">
            <Button onClick={() => setEditing(false)}>Cancel</Button>
            <Button variant="primary" icon={<Save className="h-4 w-4" />} onClick={() => updateReportClaim(claim, "edited", draft)} loading={pendingAction === "saving"}>Save</Button>
          </div>
        </div>
      ) : <p className="text-sm leading-6 text-ink">{review?.edited_text ?? claim.text}</p>}
      {Object.keys(claim.comparison_basis).length > 0 && (
        <div className="text-xs text-muted">Basis: {Object.entries(claim.comparison_basis).filter(([, value]) => value !== null).map(([key, value]) => `${key.replaceAll("_", " ")}=${String(value)}`).join("; ")}</div>
      )}
      {claim.limitations.length > 0 && <div className="text-xs text-muted">Limitations: {claim.limitations.join(" ")}</div>}
      {claim.evidence.length > 0 && (
        <div className="flex flex-wrap gap-2">
          {claim.evidence.map((evidence) => (
            <span key={evidence.chart_instance_id} className="flex items-center gap-2 rounded border border-line px-2 py-1 text-xs text-muted">
              {evidence.image_path ? <a className="text-brand underline" href={`/api/package/assets/${packageAssetPath(evidence.image_path)}`} target="_blank" rel="noreferrer">{evidence.title ?? evidence.artifact_id ?? evidence.chart_instance_id}</a> : (evidence.title ?? evidence.artifact_id ?? evidence.chart_instance_id)}
              {evidence.metadata_path && <a className="text-brand underline" href={`/api/package/assets/${packageAssetPath(evidence.metadata_path)}`} target="_blank" rel="noreferrer">metadata</a>}
            </span>
          ))}
        </div>
      )}
    </article>
  );
}

function packageAssetPath(path: string) {
  return path.split("/").map((segment) => encodeURIComponent(segment)).join("/");
}

function PresetApplyPanel({
  presets,
  selectedPresetId,
  presetFilter,
  setPresetFilter,
  applyPreset,
  disabled = false
}: {
  presets: ParameterPreset[];
  selectedPresetId: string;
  presetFilter: string;
  setPresetFilter: (value: string) => void;
  applyPreset: (presetId: string) => void;
  disabled?: boolean;
}) {
  return (
    <div className="grid gap-3 rounded-md border border-line p-3">
      <PresetPicker presets={presets} selectedPresetId={selectedPresetId} filter={presetFilter} setFilter={setPresetFilter} onSelect={applyPreset} disabled={disabled} />
    </div>
  );
}

function PresetManagementPanel({
  chart,
  parameters,
  selectedPreset,
  presetName,
  setPresetName,
  saveGlobal,
  setSaveGlobal,
  savePreset,
  updatePreset,
  deletePreset,
  pendingAction
}: {
  chart: ChartInstance;
  parameters: Record<string, unknown>;
  selectedPreset: ParameterPreset | null;
  presetName: string;
  setPresetName: (value: string) => void;
  saveGlobal: boolean;
  setSaveGlobal: (value: boolean) => void;
  savePreset: (chart: ChartInstance, parameters: Record<string, unknown>, global: boolean, replaceExisting?: boolean) => Promise<void>;
  updatePreset: (presetId: string, displayName: string, parameters?: Record<string, unknown>, replaceExisting?: boolean) => Promise<void>;
  deletePreset: (preset: ParameterPreset) => Promise<void>;
  pendingAction: PresetPendingAction | null;
}) {
  const pending = pendingAction !== null;
  return (
    <div className="grid gap-3 rounded-md border border-line p-3">
      <div className="grid gap-3 md:grid-cols-[minmax(0,1fr)_180px]">
        <Field label="Preset name" value={presetName} onChange={(event) => setPresetName(event.target.value)} />
        <CheckboxField label="Save globally" checked={saveGlobal} onCheckedChange={setSaveGlobal} />
      </div>
      <div className="grid gap-2 rounded-md border border-line bg-slate-50 p-3 text-sm text-muted">
        <div>Selected: {selectedPreset ? `${selectedPreset.display_name} (${selectedPreset.scope})` : "None"}</div>
        <div>Replace updates an existing preset with the current chart parameters. Delete removes the selected preset and clears it from linked charts.</div>
      </div>
      <div className="flex flex-wrap gap-2">
        <Button icon={<Save className="h-4 w-4" />} onClick={() => savePreset(chart, parameters, saveGlobal)} disabled={pending && pendingAction !== "saving"} loading={pendingAction === "saving"}>Save Preset</Button>
        <Button icon={<RefreshCw className="h-4 w-4" />} onClick={() => savePreset(chart, parameters, saveGlobal, true)} disabled={pending && pendingAction !== "replacing"} loading={pendingAction === "replacing"}>Replace</Button>
        <Button icon={<Edit3 className="h-4 w-4" />} onClick={() => selectedPreset && updatePreset(selectedPreset.preset_id, presetName || selectedPreset.display_name)} disabled={!selectedPreset || (pending && pendingAction !== "renaming")} loading={pendingAction === "renaming"}>Rename</Button>
        <Button variant="destructive" icon={<Trash2 className="h-4 w-4" />} onClick={() => selectedPreset && deletePreset(selectedPreset)} disabled={!selectedPreset || (pending && pendingAction !== "deleting")} loading={pendingAction === "deleting"}>Delete</Button>
      </div>
    </div>
  );
}

function ObservationCard({
  observation,
  updateObservation,
  pendingAction
}: {
  observation: Observation;
  updateObservation: (observationId: string, reviewStatus: ReviewStatus, editedText?: string | null) => Promise<void>;
  pendingAction: ObservationPendingAction | null;
}) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(observation.edited_text ?? observation.text);
  const pending = pendingAction !== null;

  useEffect(() => {
    setEditing(false);
    setDraft(observation.edited_text ?? observation.text);
  }, [observation.observation_id, observation.edited_text, observation.text]);

  return (
    <div className="grid gap-3 rounded-md border border-line bg-panel p-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <StatusBadge value={observation.review_status} />
        <div className="flex flex-wrap gap-2">
          {observation.review_status !== "accepted" && (
            <Button aria-label={`Accept ${observation.observation_id}`} icon={<CheckCircle2 className="h-4 w-4" />} onClick={() => updateObservation(observation.observation_id, "accepted")} disabled={pending && pendingAction !== "accepting"} loading={pendingAction === "accepting"}>Accept</Button>
          )}
          {observation.review_status !== "rejected" && (
            <Button aria-label={`Reject ${observation.observation_id}`} icon={<XCircle className="h-4 w-4" />} onClick={() => updateObservation(observation.observation_id, "rejected")} disabled={pending && pendingAction !== "rejecting"} loading={pendingAction === "rejecting"}>Reject</Button>
          )}
          <Button aria-label={`Edit ${observation.observation_id}`} icon={<Edit3 className="h-4 w-4" />} onClick={() => setEditing(true)} disabled={pending}>Edit</Button>
          {observation.review_status !== "unreviewed" && (
            <Button aria-label={`Clear ${observation.observation_id}`} icon={<RotateCcw className="h-4 w-4" />} onClick={() => updateObservation(observation.observation_id, "unreviewed", null)} disabled={pending && pendingAction !== "clearing"} loading={pendingAction === "clearing"}>Clear</Button>
          )}
        </div>
      </div>
      {editing ? (
        <div className="grid gap-2">
          <TextAreaField label="Observation" value={draft} onChange={(event) => setDraft(event.target.value)} />
          <div className="flex justify-end gap-2">
            <Button aria-label={`Cancel edit ${observation.observation_id}`} onClick={() => {
              setDraft(observation.edited_text ?? observation.text);
              setEditing(false);
            }}>Cancel</Button>
            <Button aria-label={`Save edit ${observation.observation_id}`} variant="primary" icon={<Save className="h-4 w-4" />} onClick={() => updateObservation(observation.observation_id, "edited", draft)} loading={pendingAction === "saving"}>Save</Button>
          </div>
        </div>
      ) : (
        <p className="text-sm leading-6 text-ink">{observation.edited_text ?? observation.text}</p>
      )}
      {observation.evidence && observation.evidence.length > 0 && (
        <div className="flex flex-wrap gap-2">
          {observation.evidence.map((evidence) => (
            <span key={`${evidence.artifact_id}-${evidence.metadata_path}`} className="rounded border border-line px-2 py-1 text-xs text-muted">{evidence.artifact_id}</span>
          ))}
        </div>
      )}
    </div>
  );
}

function ExportEditor({
  analysis,
  packageView,
  exportAnalysis,
  openArtifact,
  pending,
  packageLoading
}: {
  analysis: AnalysisView["analysis"] | null;
  packageView: PackageView | null;
  exportAnalysis: () => void;
  openArtifact: (artifact: Artifact, assetBase: string) => void;
  pending: boolean;
  packageLoading: boolean;
}) {
  const [previewTab, setPreviewTab] = useState<"overview" | "charts" | "draft" | "integrity">("overview");
  return (
    <div className="grid gap-4">
      <ReportStageHeader stage="Export" description="Validate readiness and create a portable analysis package." />
      <Panel title="Export" actions={<Button variant="primary" icon={<Download className="h-4 w-4" />} onClick={exportAnalysis} disabled={!analysis} loading={pending}>Export</Button>}>
        {pending && <div className="mb-4"><LoadingProgress label="Exporting analysis" detail="Validating the report and packaging its charts, metadata and draft" /></div>}
        <dl className="grid gap-3 sm:grid-cols-3">
          <Metric label="Sessions" value={analysis?.sessions.length ?? 0} />
          <Metric label="Charts" value={analysis?.charts.length ?? 0} />
          <Metric label="Package" value={analysis?.exported_package_path ? compactPath(analysis.exported_package_path) : "None"} />
        </dl>
      </Panel>
      {packageLoading ? (
        <LoadingBlock label="Loading package" />
      ) : packageView && (
        <Panel title="Export Preview" actions={<StatusBadge value={packageView.health.status} />}>
          <Tabs
            value={previewTab}
            onValueChange={setPreviewTab}
            items={[
              { value: "overview", label: "Overview" },
              { value: "charts", label: `Charts (${packageView.manifest?.artifacts.length ?? 0})` },
              { value: "draft", label: "Draft" },
              { value: "integrity", label: `Integrity (${packageView.health.findings.length})` }
            ]}
          >
            <TabContent value="overview" className="grid gap-4 outline-none">
              <dl className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                <Metric label="Health" value={packageView.health.status} />
                <Metric label="Charts" value={packageView.manifest?.artifacts.length ?? 0} />
                <Metric label="Observations" value={packageView.observations.length} />
                <Metric label="Draft" value={packageView.draft_markdown ? "Ready" : "None"} />
              </dl>
              <dl className="grid gap-3 sm:grid-cols-2">
                <Metric label="Package" value={compactPath(packageView.package_path)} />
                <Metric label="Created" value={packageView.manifest?.created_at ?? "Unknown"} />
              </dl>
            </TabContent>
            <TabContent value="charts" className="outline-none">
              {packageView.manifest?.artifacts.length ? (
                <div className="grid gap-3 md:grid-cols-2">
                  {packageView.manifest.artifacts.map((artifact) => (
                    <button key={artifact.artifact_id} className="overflow-hidden rounded-md border border-line bg-slate-50 text-left outline-none focus-visible:ring-2 focus-visible:ring-blue-100" onClick={() => openArtifact(artifact, "/api/package/assets")}>
                      <img src={`/api/package/assets/${artifact.image_path}`} alt={artifact.title ?? artifact.artifact_id} className="aspect-video w-full object-contain" />
                      <div className="grid gap-1 border-t border-line p-3">
                        <span className="text-sm font-medium text-ink">{artifact.title ?? artifact.artifact_id}</span>
                        <span className="text-xs text-muted">{artifact.recipe_id}</span>
                      </div>
                    </button>
                  ))}
                </div>
              ) : (
                <div className="rounded-md border border-dashed border-line bg-slate-50 p-6 text-sm text-muted">No charts</div>
              )}
            </TabContent>
            <TabContent value="draft" className="outline-none">
              <DraftPreview markdown={packageView.draft_markdown ?? null} />
            </TabContent>
            <TabContent value="integrity" className="outline-none">
              <IntegrityPreview findings={packageView.health.findings} />
            </TabContent>
          </Tabs>
        </Panel>
      )}
    </div>
  );
}

function DraftPreview({ markdown }: { markdown: string | null }) {
  const [view, setView] = useState<"rendered" | "raw">("rendered");
  if (!markdown) {
    return <div className="rounded-md border border-dashed border-line bg-slate-50 p-6 text-sm text-muted">No draft</div>;
  }
  return (
    <div className="grid gap-4">
      <div className="flex gap-2" role="group" aria-label="Draft view">
        <Button variant={view === "rendered" ? "primary" : "secondary"} onClick={() => setView("rendered")} aria-pressed={view === "rendered"}>Rendered</Button>
        <Button variant={view === "raw" ? "primary" : "secondary"} onClick={() => setView("raw")} aria-pressed={view === "raw"}>Raw</Button>
      </div>
      {view === "raw" ? (
        <pre className="max-h-[36rem] overflow-auto whitespace-pre-wrap rounded-md border border-line bg-slate-950 p-4 text-xs leading-6 text-slate-100"><code>{markdown}</code></pre>
      ) : (
        <article className="max-h-[36rem] overflow-auto rounded-md border border-line bg-white p-5 text-sm leading-7 text-ink">
          <ReactMarkdown
            remarkPlugins={[remarkGfm]}
            skipHtml
            components={{
              h1: ({ children }) => <h1 className="mb-4 text-2xl font-semibold">{children}</h1>,
              h2: ({ children }) => <h2 className="mb-3 mt-6 text-xl font-semibold">{children}</h2>,
              h3: ({ children }) => <h3 className="mb-2 mt-5 text-lg font-semibold">{children}</h3>,
              p: ({ children }) => <p className="my-3">{children}</p>,
              ul: ({ children }) => <ul className="my-3 list-disc space-y-1 pl-6">{children}</ul>,
              ol: ({ children }) => <ol className="my-3 list-decimal space-y-1 pl-6">{children}</ol>,
              blockquote: ({ children }) => <blockquote className="my-4 border-l-4 border-line pl-4 text-muted">{children}</blockquote>,
              code: ({ children }) => <code className="rounded bg-slate-100 px-1 py-0.5 font-mono text-xs">{children}</code>,
              img: ({ src, alt }) => {
                const safePath = (src ?? "").split("/").filter((part) => part && part !== ".").map(encodeURIComponent).join("/");
                return <img src={`/api/package/assets/${safePath}`} alt={alt ?? ""} className="my-4 h-auto max-w-full rounded border border-line" />;
              },
              table: ({ children }) => <div className="my-4 overflow-x-auto"><table className="w-full border-collapse text-left">{children}</table></div>,
              th: ({ children }) => <th className="border border-line bg-slate-50 px-3 py-2 font-semibold">{children}</th>,
              td: ({ children }) => <td className="border border-line px-3 py-2 align-top">{children}</td>
            }}
          >
            {markdown}
          </ReactMarkdown>
        </article>
      )}
    </div>
  );
}

function IntegrityPreview({ findings }: { findings: PackageView["health"]["findings"] }) {
  const [selectedIndex, setSelectedIndex] = useState<number | null>(null);
  const selected = selectedIndex === null ? null : findings[selectedIndex] ?? null;
  const errors = findings.filter((finding) => finding.severity === "error").length;
  const warnings = findings.filter((finding) => finding.severity === "warning").length;
  const present = findings.filter((finding) => finding.severity === "info").length;
  return (
    <div className="grid gap-4">
      <dl className="grid gap-3 sm:grid-cols-3">
        <Metric label="Errors" value={errors} />
        <Metric label="Warnings" value={warnings} />
        <Metric label="Present" value={present} />
      </dl>
      <div className="overflow-x-auto rounded-md border border-line">
        <table className="w-full min-w-[42rem] border-collapse text-left text-sm">
          <thead className="bg-slate-50 text-xs uppercase text-muted">
            <tr><th className="px-3 py-2">Severity</th><th className="px-3 py-2">Code</th><th className="px-3 py-2">Path</th><th className="px-3 py-2">Message</th></tr>
          </thead>
          <tbody className="divide-y divide-line">
            {findings.map((finding, index) => (
              <tr key={`${finding.code}-${finding.path ?? index}`} className={selectedIndex === index ? "bg-blue-50" : "bg-white"}>
                <td className="px-3 py-2"><StatusBadge value={finding.severity} /></td>
                <td className="px-3 py-2 font-mono text-xs text-ink">{finding.code}</td>
                <td className="px-3 py-2 text-muted">{finding.path ?? "Package"}</td>
                <td className="px-3 py-2"><button className="text-left text-ink underline-offset-2 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-100" onClick={() => setSelectedIndex(index)}>{finding.message}</button></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {selected && (
        <Panel title="Integrity Finding" actions={<StatusBadge value={selected.severity} />}>
          <dl className="grid gap-3 sm:grid-cols-2">
            <Metric label="Area" value={integrityArea(selected.code)} />
            <Metric label="Path" value={selected.path ?? "Package"} />
            <div className="sm:col-span-2"><Metric label="Message" value={selected.message} /></div>
          </dl>
        </Panel>
      )}
    </div>
  );
}

function integrityArea(code: string) {
  const area = code.split("_")[0] ?? "package";
  return area.charAt(0).toUpperCase() + area.slice(1);
}

function ParameterControl({
  field,
  value,
  season,
  drivers,
  driverDetails,
  teams,
  state,
  fieldAction,
  setValue
}: {
  field: ParameterField;
  value: unknown;
  season?: number;
  drivers: string[];
  driverDetails: AnalysisSession["driver_details"];
  teams: string[];
  state: ParameterFieldState;
  fieldAction?: ReactNode;
  setValue: (value: unknown) => void;
}) {
  const [driverFilter, setDriverFilter] = useState("");
  const [driverPickerOpen, setDriverPickerOpen] = useState(false);
  const [colorFilter, setColorFilter] = useState("");
  const label = state.required ? `${field.label} *` : field.label;
  const feedback = state.error ?? state.warning;
  if (field.field_type === "checkbox") {
    return <CheckboxField label={label} checked={Boolean(value ?? field.default)} disabled={state.disabled} description={feedback} onCheckedChange={setValue} />;
  }
  if (field.name === "driver_selection_mode") {
    const selectedMode = String(value ?? field.default ?? "all_session");
    const choices = [
      { value: "all_session", label: "All drivers", icon: Users },
      { value: "selected", label: "Choose drivers", icon: CheckCircle2 },
      { value: "top_n", label: "Top finishers", icon: ListOrdered },
      { value: "teams", label: "Choose teams", icon: Flag }
    ];
    return (
      <div className="grid gap-2 md:col-span-2">
        <div className="text-sm font-medium text-ink">{label}</div>
        <div className="grid gap-2 sm:grid-cols-2 xl:grid-cols-4">
          {choices.map((choice) => {
            const Icon = choice.icon;
            const active = selectedMode === choice.value;
            return <button key={choice.value} type="button" disabled={state.disabled} aria-pressed={active} className={cn("flex min-h-14 items-center gap-3 rounded-lg border px-3 text-left transition", active ? "border-brand bg-teal-50 text-brand ring-1 ring-brand/20" : "border-line bg-panel text-ink hover:border-brand/60")} onClick={() => setValue(choice.value)}><span className={cn("grid h-8 w-8 shrink-0 place-items-center rounded-lg", active ? "bg-brand text-white" : "bg-slate-100 text-muted")}><Icon className="h-4 w-4" /></span><span className="font-semibold">{choice.label}</span></button>;
          })}
        </div>
        {feedback && <div className={cn("text-xs font-medium", state.error ? "text-danger" : "text-amber-700")}>{feedback}</div>}
      </div>
    );
  }
  if (field.field_type === "select" && field.options.length > 0) {
    return <SelectField label={label} value={String(value ?? field.default ?? field.options[0])} disabled={state.disabled} error={state.error} description={state.warning} onValueChange={setValue} options={field.options.map((option) => ({ value: option, label: option }))} />;
  }
  if (field.field_type === "multi_select") {
    const selected = Array.isArray(value) ? value.map(String) : Array.isArray(field.default) ? field.default.map(String) : [];
    return (
      <div className="grid gap-2">
        <div className="text-sm font-medium text-ink">{label}</div>
        <div className="grid gap-2 sm:grid-cols-2">
          {field.options.map((option) => (
            <CheckboxField
              key={option}
              label={option}
              checked={selected.includes(option)}
              disabled={state.disabled}
              onCheckedChange={(checked) => {
                const next = checked ? [...selected, option] : selected.filter((item) => item !== option);
                setValue(next);
              }}
            />
          ))}
        </div>
        {feedback && <div className={cn("text-xs font-medium", state.error ? "text-danger" : "text-amber-700")}>{feedback}</div>}
      </div>
    );
  }
  if (field.field_type === "driver_selector") {
    const driverGroups = groupedDriverOptions(drivers, driverDetails, driverFilter);
    if (["reference_driver", "focal_driver", "rival_driver"].includes(field.name)) {
      const selectedDriver = String(value ?? "");
      return (
        <div className="grid gap-2">
          <div className="text-sm font-medium text-ink">{label}</div>
          <button type="button" disabled={state.disabled} className="flex min-h-11 items-center justify-between gap-3 rounded-md border border-line bg-panel px-3 text-left text-sm transition hover:border-brand disabled:bg-slate-50" onClick={() => setDriverPickerOpen(true)}>
            <DriverIdentity driver={selectedDriver} details={driverDetails} season={season} emptyLabel="Choose a driver" />
            <span className="shrink-0 font-medium text-brand">Change</span>
          </button>
          <Dialog open={driverPickerOpen} onOpenChange={setDriverPickerOpen} title="Choose a driver" description={selectedDriver ? `Selected: ${selectedDriver}` : "No driver selected"} className="grid-rows-[auto_auto_minmax(0,1fr)] overflow-hidden">
            <div className="relative"><Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" /><input className="w-full rounded-md border border-line bg-panel py-2 pl-9 pr-3 text-sm outline-none focus:border-brand" value={driverFilter} onChange={(event) => setDriverFilter(event.target.value)} placeholder="Search drivers" /></div>
            <div className="grid min-h-0 content-start gap-4 overflow-y-auto pr-1">
              <button type="button" className={cn("rounded-lg border p-3 text-left", !selectedDriver ? "border-brand bg-teal-50" : "border-line")} onClick={() => { setValue(null); setDriverPickerOpen(false); }}>None</button>
              {driverGroups.map((group) => <DriverTeamGroup key={group.team} group={group} details={driverDetails} season={season} selected={selectedDriver ? [selectedDriver] : []} onToggle={(driver) => { setValue(driver); setDriverPickerOpen(false); }} />)}
            </div>
          </Dialog>
          {feedback && <div className={cn("text-xs font-medium", state.error ? "text-danger" : "text-amber-700")}>{feedback}</div>}
        </div>
      );
    }
    const selected = Array.isArray(value) ? value.map(String) : [];
    const isTeamSelector = field.name === "teams";
    const options = isTeamSelector ? teams : drivers;
    const normalizedFilter = driverFilter.trim().toLowerCase();
    const visibleTeams = teams.filter((team) => {
      const members = driverDetails.filter((detail) => detail.team_name === team);
      return `${team} ${members.map((member) => `${member.full_name ?? ""} ${member.abbreviation}`).join(" ")}`.toLowerCase().includes(normalizedFilter);
    });
    const itemLabel = isTeamSelector ? "team" : "driver";
    return (
      <div className="grid gap-2">
        <div className="text-sm font-medium text-ink">{label}</div>
        <button type="button" disabled={state.disabled} className="flex min-h-11 items-center justify-between gap-3 rounded-md border border-line bg-panel px-3 text-left text-sm transition hover:border-brand disabled:bg-slate-50" onClick={() => setDriverPickerOpen(true)}><span className="min-w-0 truncate text-ink">{selected.length === options.length ? `All ${options.length} ${itemLabel}s` : selected.length === 0 ? `Choose ${itemLabel}s` : selected.length <= 3 ? selected.join(", ") : `${selected.slice(0, 2).join(", ")} and ${selected.length - 2} more`}</span><span className="shrink-0 font-medium text-brand">Change</span></button>
        <Dialog open={driverPickerOpen} onOpenChange={setDriverPickerOpen} title={`Choose ${itemLabel}s`} description={`${selected.length} of ${options.length} selected`} className="grid-rows-[auto_auto_minmax(0,1fr)_auto] overflow-hidden">
          <div className="relative"><Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" /><input className="w-full rounded-md border border-line bg-panel py-2 pl-9 pr-3 text-sm outline-none focus:border-brand" value={driverFilter} onChange={(event) => setDriverFilter(event.target.value)} placeholder={`Search ${itemLabel}s`} /></div>
          {isTeamSelector ? <div className="grid min-h-0 content-start gap-2 overflow-y-auto pr-1 sm:grid-cols-2">{visibleTeams.map((team) => <label key={team} className={cn("relative flex cursor-pointer items-center gap-3 overflow-hidden rounded-lg border p-3 transition hover:border-brand", selected.includes(team) ? "border-brand bg-teal-50 ring-1 ring-brand/20" : "border-line bg-panel")}><span className="absolute inset-y-0 left-0 w-1" style={{ backgroundColor: teamIdentityColor(team, driverDetails) }} /><input type="checkbox" checked={selected.includes(team)} onChange={(event) => setValue(event.target.checked ? [...selected.filter((item) => item !== team), team] : selected.filter((item) => item !== team))} /><TeamIdentity team={team} details={driverDetails} season={season} /></label>)}</div> : <div className="grid min-h-0 content-start gap-4 overflow-y-auto pr-1">{driverGroups.map((group) => <DriverTeamGroup key={group.team} group={group} details={driverDetails} season={season} selected={selected} onToggle={(driver) => setValue(selected.includes(driver) ? selected.filter((item) => item !== driver) : [...selected, driver])} />)}</div>}
          <div className="flex items-center justify-between border-t border-line pt-3"><div className="flex gap-3"><button className="text-sm font-medium text-brand" type="button" onClick={() => setValue(options)}>Select all</button><button className="text-sm font-medium text-brand" type="button" onClick={() => setValue([])}>Clear</button></div><Button variant="primary" onClick={() => setDriverPickerOpen(false)}>Done</Button></div>
        </Dialog>
        {feedback && <div className={cn("text-xs font-medium", state.error ? "text-danger" : "text-amber-700")}>{feedback}</div>}
      </div>
    );
  }
  if (field.field_type === "lap_range" || field.field_type === "numeric_range") {
    const range = isRange(value) ? value : {};
    const minimum = state.minimum ?? field.minimum ?? undefined;
    const maximum = state.maximum ?? field.maximum ?? undefined;
    const rangeDescription = feedback ?? state.boundsLabel;
    return (
      <div className="grid gap-2">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="text-sm font-medium text-ink">{label}</div>
          {fieldAction}
        </div>
        <div className="grid gap-2 sm:grid-cols-2">
          <Field label="Start" type="number" min={minimum} max={maximum} value={range.start ?? ""} disabled={state.disabled} onChange={(event) => setValue({ ...range, start: numberOrNull(event.target.value) })} />
          <Field label="End" type="number" min={minimum} max={maximum} value={range.end ?? ""} disabled={state.disabled} onChange={(event) => setValue({ ...range, end: numberOrNull(event.target.value) })} />
        </div>
        {rangeDescription && <div className={cn("text-xs font-medium", state.error ? "text-danger" : state.warning ? "text-amber-700" : "text-muted")}>{rangeDescription}</div>}
      </div>
    );
  }
  if (field.field_type === "color_map") {
    const colors = isStringMap(value) ? value : {};
    const labels = drivers.length > 0 ? drivers : Object.keys(colors);
    const visibleLabels = labels.filter((item) => item.toLowerCase().includes(colorFilter.toLowerCase()) || colors[item]);
    return (
      <div className="grid gap-2">
        <div className="text-sm font-medium text-ink">{label}</div>
        {labels.length > 8 && <Field label="Find series" value={colorFilter} disabled={state.disabled} onChange={(event) => setColorFilter(event.target.value)} />}
        <div className="max-h-64 overflow-auto rounded-md border border-line">
          <table className="min-w-full border-separate border-spacing-0 text-left text-sm">
            <thead>
              <tr>
                <th className="sticky top-0 border-b border-line bg-slate-50 px-3 py-2 text-xs font-semibold uppercase tracking-normal text-muted">Series</th>
                <th className="sticky top-0 border-b border-line bg-slate-50 px-3 py-2 text-xs font-semibold uppercase tracking-normal text-muted">Override</th>
                <th className="sticky top-0 border-b border-line bg-slate-50 px-3 py-2 text-xs font-semibold uppercase tracking-normal text-muted">Clear</th>
              </tr>
            </thead>
            <tbody>
              {visibleLabels.map((item) => (
                <tr key={item}>
                  <td className="border-b border-line px-3 py-2 font-medium text-ink">{item}</td>
                  <td className="border-b border-line px-3 py-2">
                    <input
                      className="h-8 w-12 rounded border border-line bg-panel"
                      type="color"
                      value={colors[item] ?? "#0f766e"}
                      disabled={state.disabled}
                      onChange={(event) => setValue({ ...colors, [item]: event.target.value })}
                    />
                  </td>
                  <td className="border-b border-line px-3 py-2">
                    <button
                      className="text-sm font-medium text-brand disabled:text-muted"
                      type="button"
                      disabled={state.disabled || !(item in colors)}
                      onClick={() => {
                        const next = { ...colors };
                        delete next[item];
                        setValue(next);
                      }}
                    >
                      Clear
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {feedback && <div className={cn("text-xs font-medium", state.error ? "text-danger" : "text-amber-700")}>{feedback}</div>}
      </div>
    );
  }
  if (field.field_type === "number") {
    return <Field label={label} type="number" min={state.minimum ?? field.minimum ?? undefined} max={state.maximum ?? field.maximum ?? undefined} value={String(value ?? field.default ?? "")} disabled={state.disabled} error={state.error} description={state.warning ?? state.boundsLabel} onChange={(event) => setValue(numberOrNull(event.target.value))} />;
  }
  if (field.field_type === "object") {
    if (field.name === "strategy_exclusion_policy") {
      const policy = objectValue(value ?? field.default);
      const options = [
        ["exclude_first_race_lap", "Exclude race lap 1"],
        ["exclude_pit_in_laps", "Exclude pit-in laps"],
        ["exclude_pit_out_laps", "Exclude pit-out laps"],
        ["exclude_deleted_laps", "Exclude deleted laps"],
        ["exclude_generated_laps", "Exclude generated laps"],
        ["exclude_inaccurate_laps", "Exclude inaccurate laps"],
        ["exclude_non_green_status", "Exclude non-green track status"],
        ["require_complete_sectors", "Require all three sectors"]
      ] as const;
      return (
        <div className="grid gap-2">
          <div className="text-sm font-medium text-ink">{label}</div>
          <div className="grid gap-2 sm:grid-cols-2">
            {options.map(([key, optionLabel]) => (
              <CheckboxField
                key={key}
                label={optionLabel}
                checked={Boolean(policy[key])}
                disabled={state.disabled}
                onCheckedChange={(checked) => setValue({ ...policy, [key]: checked })}
              />
            ))}
          </div>
          {feedback && <div className={cn("text-xs font-medium", state.error ? "text-danger" : "text-amber-700")}>{feedback}</div>}
        </div>
      );
    }
    return <Field label={label} value="Structured controls only" disabled description={feedback} />;
  }
  if (field.field_type === "color") {
    return <Field label={label} type="color" value={String(value ?? field.default ?? "#0f766e")} disabled={state.disabled} error={state.error} description={state.warning} onChange={(event) => setValue(event.target.value)} />;
  }
  return <Field label={label} value={String(value ?? field.default ?? "")} disabled={state.disabled} error={state.error} description={state.warning} onChange={(event) => setValue(event.target.value)} />;
}

function OutlineButton({
  active,
  label,
  onClick,
  status,
  icon,
  disabled,
  collapsed
}: {
  active: boolean;
  label: string;
  onClick: () => void;
  status?: string;
  icon: ReactNode;
  disabled?: boolean;
  collapsed: boolean;
}) {
  return (
    <button
      className={cn(
        "flex min-h-9 w-full min-w-0 items-center justify-between gap-2 rounded-md px-2 text-left text-sm text-muted hover:bg-slate-100 hover:text-ink disabled:cursor-not-allowed disabled:opacity-50",
        collapsed && "justify-center px-0",
        active && "bg-teal-50 text-brand"
      )}
      onClick={onClick}
      disabled={disabled}
      title={label}
    >
      <span className={cn("flex min-w-0 items-center gap-2", collapsed && "justify-center")}>
        <span className="shrink-0">{icon}</span>
        {!collapsed && <span className="truncate">{label}</span>}
      </span>
      {!collapsed && status && <span className="hidden shrink-0 rounded border border-line px-1.5 py-0.5 text-[11px] lg:inline">{status}</span>}
    </button>
  );
}

function GroupLabel({
  label,
  count,
  open,
  onToggle,
  collapsed
}: {
  label: string;
  count: number;
  open: boolean;
  onToggle: () => void;
  collapsed: boolean;
}) {
  return (
    <button
      className={cn(
        "flex min-h-8 w-full min-w-0 items-center justify-between rounded-md px-2 py-1 text-xs font-semibold uppercase tracking-normal text-muted hover:bg-slate-100 hover:text-ink",
        collapsed && "justify-center px-0"
      )}
      onClick={onToggle}
      title={label}
    >
      <span className={cn("flex min-w-0 items-center gap-2", collapsed && "justify-center")}>
        <span className="shrink-0">{open ? <ChevronDown className="h-4 w-4" /> : <ChevronRight className="h-4 w-4" />}</span>
        {!collapsed && <span>{label}</span>}
      </span>
      {!collapsed && <span className="shrink-0">{count}</span>}
    </button>
  );
}

function Metric({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="min-w-0 rounded-md border border-line bg-slate-50 p-3">
      <dt className="text-xs font-semibold uppercase tracking-normal text-muted">{label}</dt>
      <dd className="mt-1 break-all text-sm font-medium text-ink">{value}</dd>
    </div>
  );
}

function AnalyticalBasisSummary({ diagnostics }: { diagnostics: ParameterDiagnostics }) {
  const basis = diagnostics.analytical_basis ?? {};
  const results = diagnostics.analytical_results ?? {};
  const items = [
    ["Representative", basis.representative_sample_count],
    ["Excluded", basis.excluded_sample_count],
    ["Stints", basis.stint_count],
    ["Category", results.value_category],
    ["Status", results.status],
    ["Quality", results.quality]
  ].filter((item): item is [string, string | number] => typeof item[1] === "string" || typeof item[1] === "number");
  if (items.length === 0) return null;
  return (
    <div className="grid gap-2" aria-label="Analytical basis">
      <div className="text-xs font-semibold uppercase tracking-wide text-muted">Analytical basis</div>
      <dl className="grid gap-2 sm:grid-cols-3">
        {items.map(([label, value]) => <Metric key={label} label={label} value={value} />)}
      </dl>
    </div>
  );
}

function StepHeading({ number, title, optional = false }: { number: string; title: string; optional?: boolean }) {
  return <div className="flex items-center gap-3"><span className="grid h-7 w-7 place-items-center rounded-full bg-brand text-xs font-bold text-white">{number}</span><h2 className="text-sm font-semibold text-ink">{title}</h2>{optional && <span className="text-xs text-muted">Optional</span>}</div>;
}

function choiceButton(active: boolean) {
  return cn("shrink-0 rounded-md border px-3 py-2 text-sm font-semibold transition", active ? "border-brand bg-brand text-white" : "border-line bg-panel text-ink hover:border-brand/60");
}

function countryCode(country?: string | null) {
  if (!country) return null;
  const codes: Record<string, string> = { Australia: "AU", Austria: "AT", Azerbaijan: "AZ", Bahrain: "BH", Belgium: "BE", Brazil: "BR", Canada: "CA", China: "CN", Hungary: "HU", Italy: "IT", Japan: "JP", Mexico: "MX", Monaco: "MC", Netherlands: "NL", Qatar: "QA", Singapore: "SG", Spain: "ES", Switzerland: "CH", UAE: "AE", "United Arab Emirates": "AE", UK: "GB", "United Kingdom": "GB", "Great Britain": "GB", USA: "US", "United States": "US", "United States of America": "US", France: "FR", Germany: "DE", Portugal: "PT", Russia: "RU", Turkey: "TR", Malaysia: "MY", India: "IN", Korea: "KR", "South Korea": "KR", "Saudi Arabia": "SA" };
  return codes[country] ?? null;
}

function CountryFlag({ code, country, large = false }: { code?: string | null; country?: string | null; large?: boolean }) {
  const normalized = code?.trim().toLowerCase();
  return <span className={cn("relative grid shrink-0 place-items-center overflow-hidden rounded-md border border-line bg-slate-100 text-slate-400 shadow-sm", large ? "h-14 w-20" : "h-10 w-14")}><Flag className={large ? "h-6 w-6" : "h-5 w-5"} aria-hidden="true" />{normalized && /^[a-z]{2}$/.test(normalized) && <img className="absolute inset-0 h-full w-full object-cover" src={`https://flagcdn.com/${normalized}.svg`} alt={`${country ?? normalized.toUpperCase()} flag`} loading="lazy" onError={(event) => { event.currentTarget.hidden = true; }} />}</span>;
}

function groupEventsByMonth(events: EventCatalogEvent[]): Array<[string, EventCatalogEvent[]]> {
  const groups = new Map<string, EventCatalogEvent[]>();
  for (const event of events) {
    const value = event.event_date ?? event.date;
    const date = value ? new Date(value) : null;
    const month = date && !Number.isNaN(date.getTime()) ? new Intl.DateTimeFormat(undefined, { month: "long" }).format(date) : "Date unavailable";
    groups.set(month, [...(groups.get(month) ?? []), event]);
  }
  return [...groups.entries()];
}

function eventLocation(event: EventCatalogEvent) {
  return [event.location, event.country].filter(Boolean).join(", ") || "Location unavailable";
}

function formatWeekendRange(event: EventCatalogEvent) {
  const values = event.sessions.flatMap((session) => typeof session === "string" || !session.starts_at ? [] : [new Date(session.starts_at)]).filter((date) => !Number.isNaN(date.getTime()));
  const eventValue = event.event_date ?? event.date;
  if (values.length === 0 && eventValue) {
    const eventDate = new Date(eventValue);
    if (!Number.isNaN(eventDate.getTime())) values.push(eventDate);
  }
  if (values.length === 0) return "Date unavailable";
  values.sort((left, right) => left.getTime() - right.getTime());
  const formatter = new Intl.DateTimeFormat(undefined, { month: "short", day: "numeric" });
  const first = formatter.format(values[0]);
  const last = formatter.format(values[values.length - 1]);
  return first === last ? first : `${first}–${last}`;
}

function formatSessionStart(value?: string | null) {
  if (!value) return "Time unavailable";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat(undefined, { weekday: "short", month: "short", day: "numeric", hour: "2-digit", minute: "2-digit", timeZone: "UTC", timeZoneName: "short" }).format(date);
}

function isSprintWeekend(value?: string | null) {
  return value?.toLowerCase().includes("sprint") ?? false;
}

function formatEventFormat(value?: string | null) {
  return isSprintWeekend(value) ? "Sprint weekend" : "Standard weekend";
}

function sessionCategory(session: string) {
  const normalized = session.toLowerCase();
  if (normalized.includes("practice") || normalized.startsWith("fp")) return "practice";
  if (normalized.includes("sprint") && (normalized.includes("qual") || normalized.includes("shootout"))) return "sprint qualifying";
  if (normalized.includes("sprint")) return "sprint";
  if (normalized.includes("qual") || normalized === "q") return "qualifying";
  if (normalized.includes("race") || normalized === "r") return "race";
  return "session";
}

function SessionIcon({ session }: { session: string }) {
  const normalized = session.toLowerCase();
  const race = normalized === "r" || normalized.includes("race");
  const qualifying = normalized === "q" || normalized.includes("qual");
  return <span className={cn("grid h-9 w-9 shrink-0 place-items-center rounded-lg", race ? "bg-rose-100 text-rose-700" : qualifying ? "bg-amber-100 text-amber-700" : "bg-blue-100 text-blue-700")}>{race ? <Flag className="h-4 w-4" /> : qualifying ? <Gauge className="h-4 w-4" /> : <BarChart3 className="h-4 w-4" />}</span>;
}

function sessionEventKey(session: AnalysisSession) {
  return `${session.session.season}:${session.session.event.trim().toLowerCase()}`;
}

function useSessionEventMetadata(sessions: AnalysisSession[]) {
  const [events, setEvents] = useState<Record<string, EventCatalogEvent>>({});
  const seasonsKey = [...new Set(sessions.map((session) => session.session.season))].sort().join(",");
  useEffect(() => {
    let active = true;
    const seasons = seasonsKey.split(",").filter(Boolean).map(Number);
    if (seasons.length === 0) {
      setEvents({});
      return () => { active = false; };
    }
    Promise.all(seasons.map((season) => api.getAnalysisEvents(season).catch(() => [])))
      .then((payloads) => {
        if (!active) return;
        const values: Record<string, EventCatalogEvent> = {};
        for (const event of payloads.flatMap((payload) => payload.flatMap((schedule) => schedule.events.map((event) => ({ ...event, season: event.season ?? schedule.season }))))) {
          for (const name of [event.event_name, event.event].filter((value): value is string => Boolean(value))) {
            values[`${event.season}:${name.trim().toLowerCase()}`] = event;
          }
        }
        setEvents(values);
      });
    return () => { active = false; };
  }, [seasonsKey]);
  return events;
}

function formatCompactDateTime(value?: string | null) {
  if (!value) return "Unavailable";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat(undefined, { month: "short", day: "numeric", year: "numeric", hour: "2-digit", minute: "2-digit" }).format(date);
}

function OverviewSection({ title, count, action, children }: { title: string; count: number; action: ReactNode; children: ReactNode }) {
  return <Panel title={`${title} · ${count}`} actions={action}>{children}</Panel>;
}

function EmptyOverviewCard({ icon, label, action, onClick, disabled = false }: { icon: ReactNode; label: string; action: string; onClick: () => void; disabled?: boolean }) {
  return <button type="button" className="grid min-h-40 w-full place-items-center rounded-lg border border-dashed border-line bg-slate-50 p-5 text-center text-muted transition hover:border-brand hover:text-brand disabled:cursor-not-allowed disabled:opacity-50" onClick={onClick} disabled={disabled}><span className="grid justify-items-center gap-2"><span className="grid h-12 w-12 place-items-center rounded-full bg-panel shadow-sm">{icon}</span><span className="font-semibold text-ink">{label}</span><span className="text-sm">{action}</span></span></button>;
}

function SessionSummaryCard({ session, event, onClick }: { session: AnalysisSession; event?: EventCatalogEvent; onClick: () => void }) {
  const drivers = session.driver_details.length > 0 ? session.driver_details.map((driver) => driver.abbreviation) : session.drivers;
  const rosterLabel = session.available_teams.length > 0 ? `${drivers.length} drivers · ${session.available_teams.length} teams` : `${drivers.length} drivers`;
  return <button type="button" className="grid min-h-40 gap-4 rounded-xl border border-line bg-panel p-4 text-left transition hover:-translate-y-0.5 hover:border-brand/60 hover:shadow-md" onClick={onClick}>
    <span className="flex items-start justify-between gap-3"><span className="flex min-w-0 items-center gap-3"><CountryFlag code={event?.country_code ?? countryCode(event?.country)} country={event?.country} /><span className="grid min-w-0 gap-0.5"><span className="truncate font-semibold text-ink">{session.session.event}</span><span className="text-sm text-muted">{session.session.season} · {session.session.session}</span></span></span><StatusBadge value={session.load_state} /></span>
    <span className="flex items-end justify-between gap-3"><span className="flex min-w-0 items-center"><span className="flex -space-x-2">{drivers.slice(0, 4).map((driver) => <DriverPortrait key={driver} driver={driver} season={session.session.season} className="h-9 w-9" />)}</span>{drivers.length > 4 && <span className="ml-2 text-xs font-semibold text-muted">+{drivers.length - 4}</span>}</span><span className="text-xs text-muted">{rosterLabel}</span></span>
  </button>;
}

function AnalysisChartCard({ chart, recipe, session, onClick, compact = false }: { chart: ChartInstance; recipe?: AnalysisView["recipes"][number]; session?: AnalysisSession; onClick: () => void; compact?: boolean }) {
  return <button type="button" className={cn("grid overflow-hidden rounded-xl border border-line bg-panel text-left transition hover:-translate-y-0.5 hover:border-brand/60 hover:shadow-md", compact ? "grid-cols-[8rem_minmax(0,1fr)]" : "grid-rows-[auto_auto]")} onClick={onClick}>
    <span className={cn("relative grid place-items-center overflow-hidden bg-slate-100", compact ? "min-h-24" : "aspect-video")}>
      {chart.image_path ? <img src={`/api/analysis/assets/${chart.image_path}`} alt="" className="h-full w-full object-cover" loading="lazy" /> : recipe ? <TemplateVisual recipe={recipe} large /> : <LineChart className="h-7 w-7 text-muted" />}
      {chart.stale && <span className="absolute inset-x-0 bottom-0 bg-amber-50/95 px-2 py-1 text-center text-[11px] font-semibold text-amber-800">Stale render</span>}
    </span>
    <span className="grid content-start gap-1 p-3"><span className="flex min-w-0 items-start justify-between gap-2"><span className="line-clamp-2 font-semibold text-ink">{chart.name}</span><StatusBadge value={chart.generation_state} /></span><span className="truncate text-xs text-muted">{recipe?.display_name ?? chart.recipe_id}</span>{session && <span className="truncate text-xs text-muted">{session.session.event} · {session.session.session}</span>}</span>
  </button>;
}

function CoverageItem({ label, value }: { label: string; value?: number | boolean }) {
  const available = typeof value === "number" ? value > 0 : value === true;
  const known = value !== undefined;
  const display = typeof value === "number" ? (value > 0 ? value.toLocaleString() : "Unavailable") : value === true ? "Available" : value === false ? "Unavailable" : "Unknown";
  return <div className="flex min-h-16 items-center gap-3 rounded-lg border border-line bg-slate-50 px-3 py-2"><span className={cn("grid h-8 w-8 shrink-0 place-items-center rounded-full", !known ? "bg-slate-200 text-muted" : available ? "bg-emerald-100 text-emerald-700" : "bg-slate-200 text-slate-500")}>{available ? <CheckCircle2 className="h-4 w-4" /> : <XCircle className="h-4 w-4" />}</span><span className="grid"><span className="text-xs font-semibold uppercase tracking-wide text-muted">{label}</span><span className="text-sm font-semibold text-ink">{display}</span></span></div>;
}

function SessionFact({ label, value }: { label: string; value: string }) {
  return <div className="grid gap-1"><dt className="text-xs font-semibold uppercase tracking-wide text-muted">{label}</dt><dd className="text-sm font-semibold text-ink">{value}</dd></div>;
}

function SessionResultPanel({ result, details, season }: { result?: SessionResult; details: AnalysisSession["driver_details"]; season: number }) {
  const rows = result?.rows ?? [];
  const kind = result?.kind ?? "session";
  if (rows.length === 0) {
    return <Panel title="Result" actions={result?.source ? <span className="text-xs text-muted">{result.source}</span> : undefined}><div className="grid min-h-28 place-items-center rounded-lg border border-dashed border-line bg-slate-50 text-sm text-muted">Session result unavailable</div></Panel>;
  }
  return <Panel title="Result" actions={<span className="text-xs text-muted">{result?.source}</span>}>
    <div className="grid gap-5">
      <div className="grid gap-3 md:grid-cols-3">{rows.slice(0, 3).map((row) => <ResultPodiumCard key={`${row.position}-${row.driver}`} row={row} rank={row.position} kind={kind} details={details} season={season} />)}</div>
      {rows.length > 3 && <div className="overflow-x-auto"><table className="w-full min-w-[44rem] border-collapse text-left text-sm"><thead><tr className="border-b border-line text-xs uppercase tracking-wide text-muted"><th className="px-3 py-2 font-semibold">Pos</th><th className="px-3 py-2 font-semibold">Driver</th><th className="px-3 py-2 font-semibold">Team</th>{kind === "race" ? <><th className="px-3 py-2 text-right font-semibold">Grid</th><th className="px-3 py-2 text-right font-semibold">Change</th><th className="px-3 py-2 font-semibold">Status</th></> : kind === "qualifying" ? <><th className="px-3 py-2 text-right font-semibold">Q1</th><th className="px-3 py-2 text-right font-semibold">Q2</th><th className="px-3 py-2 text-right font-semibold">Q3</th></> : <><th className="px-3 py-2 text-right font-semibold">Best</th><th className="px-3 py-2 text-right font-semibold">Gap</th><th className="px-3 py-2 text-right font-semibold">Laps</th></>}</tr></thead><tbody>{rows.slice(3).map((row) => <ResultTableRow key={`${row.position}-${row.driver}`} row={row} kind={kind} details={details} season={season} />)}</tbody></table></div>}
    </div>
  </Panel>;
}

function ResultPodiumCard({ row, rank, kind, details, season }: { row: SessionResultRow; rank: number; kind: SessionResult["kind"]; details: AnalysisSession["driver_details"]; season: number }) {
  const accent = row.team_color ? (row.team_color.startsWith("#") ? row.team_color : `#${row.team_color}`) : teamIdentityColor(row.team_name ?? "", details);
  return <article className="relative grid min-h-32 grid-cols-[auto_minmax(0,1fr)] items-center gap-4 overflow-hidden rounded-xl border border-line bg-slate-50 p-4" style={{ borderTopColor: accent, borderTopWidth: 3 }}><span className="absolute right-3 top-2 text-4xl font-black tabular-nums text-slate-200">{rank}</span><DriverPortrait driver={row.driver} season={season} className="h-16 w-16" /><span className="relative grid min-w-0 gap-1"><span className="truncate font-semibold text-ink">{row.full_name ?? row.driver}</span><span className="truncate text-xs text-muted">{row.team_name ?? "—"}</span><span className="mt-1 text-sm font-semibold tabular-nums text-brand">{resultPrimaryValue(row, kind)}</span><span className="text-xs text-muted">{resultSecondaryValue(row, kind)}</span></span></article>;
}

function ResultTableRow({ row, kind, details, season }: { row: SessionResultRow; kind: SessionResult["kind"]; details: AnalysisSession["driver_details"]; season: number }) {
  const detail = details.find((item) => item.abbreviation === row.driver);
  return <tr className="border-b border-line last:border-0"><td className="px-3 py-3 font-bold tabular-nums text-ink">{row.position}</td><td className="px-3 py-3"><span className="flex min-w-0 items-center gap-3"><DriverPortrait driver={row.driver} season={season} /><span className="truncate font-semibold text-ink">{row.full_name ?? detail?.full_name ?? row.driver}</span></span></td><td className="px-3 py-3 text-muted">{row.team_name ?? detail?.team_name ?? "—"}</td>{kind === "race" ? <><td className="px-3 py-3 text-right tabular-nums text-ink">{row.grid_position ?? "—"}</td><td className={cn("px-3 py-3 text-right font-semibold tabular-nums", (row.positions_gained ?? 0) > 0 ? "text-emerald-700" : (row.positions_gained ?? 0) < 0 ? "text-red-700" : "text-muted")}>{formatPositionChange(row.positions_gained)}</td><td className="px-3 py-3 text-muted">{row.status ?? "—"}</td></> : kind === "qualifying" ? ["Q1", "Q2", "Q3"].map((segment) => <td key={segment} className="px-3 py-3 text-right tabular-nums text-ink">{formatLapTime(row.segment_times?.[segment])}</td>) : <><td className="px-3 py-3 text-right tabular-nums text-ink">{formatLapTime(row.best_time_seconds)}</td><td className="px-3 py-3 text-right tabular-nums text-muted">{formatGapSeconds(row.gap_seconds, { signed: true, leaderLabel: "Leader" })}</td><td className="px-3 py-3 text-right tabular-nums text-muted">{row.lap_count ?? "—"}</td></>}</tr>;
}

function resultPrimaryValue(row: SessionResultRow, kind: SessionResult["kind"]): string {
  if (kind === "race") return row.status ?? `From P${row.grid_position ?? "—"}`;
  if (kind === "qualifying") return formatLapTime(row.segment_times?.Q3 ?? row.segment_times?.Q2 ?? row.segment_times?.Q1);
  return formatLapTime(row.best_time_seconds);
}

function resultSecondaryValue(row: SessionResultRow, kind: SessionResult["kind"]): string {
  if (kind === "race") return row.grid_position ? `Started P${row.grid_position} · ${formatPositionChange(row.positions_gained)}` : formatPositionChange(row.positions_gained);
  if (kind === "qualifying") return ["Q1", "Q2", "Q3"].filter((segment) => row.segment_times?.[segment] != null).join(" · ") || "No segment time";
  return `${formatGapSeconds(row.gap_seconds, { signed: true, leaderLabel: "Leader" })} · ${row.lap_count ?? 0} laps`;
}

function formatPositionChange(value: number | null | undefined): string {
  if (value === null || value === undefined || value === 0) return "—";
  return value > 0 ? `+${value}` : String(value);
}

function formatTemperatureRange(minimum: number | null | undefined, maximum: number | null | undefined): string {
  if (minimum == null && maximum == null) return "—";
  if (minimum == null || maximum == null || Math.abs(minimum - maximum) < 0.05) return `${(minimum ?? maximum)?.toFixed(1)}°C`;
  return `${minimum.toFixed(1)}–${maximum.toFixed(1)}°C`;
}

function StaticDriverTeamGroup({ group, details, season }: { group: DriverTeamOptionGroup; details: AnalysisSession["driver_details"]; season?: number }) {
  return <section className="grid gap-2"><header className="flex items-center justify-between gap-3 border-b border-line pb-2"><span className="flex min-w-0 items-center gap-2"><span className="h-5 w-1 rounded-full" style={{ backgroundColor: teamIdentityColor(group.team, details) }} /><span className="truncate text-sm font-semibold text-ink">{group.team}</span></span><span className="text-xs text-muted">{group.drivers.length}</span></header><div className="grid gap-2 sm:grid-cols-2">{group.drivers.map((driver) => <div key={driver} className="rounded-lg border border-line bg-panel p-3"><DriverIdentity driver={driver} details={details} season={season} /></div>)}</div></section>;
}

function recipeSupportsSession(supported: string[] | undefined, session?: string) {
  if (!session) return false;
  if (!supported || supported.length === 0) return true;
  const normalized = session.toLowerCase().replaceAll(" ", "_");
  const aliases = normalized === "r" || normalized.includes("race") ? ["r", "race"] : normalized === "q" || normalized.includes("qual") ? ["q", "qualifying"] : normalized.includes("sprint") ? ["sprint", "sprint_race", "sprint_qualifying"] : normalized.startsWith("fp") || normalized.includes("practice") ? [normalized, "practice"] : [normalized];
  return supported.some((value) => aliases.includes(value.toLowerCase().replaceAll(" ", "_")));
}

function TemplateVisual({ recipe, large = false }: { recipe: AnalysisView["recipes"][number]; large?: boolean }) {
  const preview = recipe.preview_image ?? recipe.preview_image_path ?? recipe.preview_asset;
  if (preview) return <img className={cn("object-cover", large ? "aspect-video w-full" : "h-16 w-24 rounded-md")} src={preview} alt={`Preview of ${recipe.display_name}`} />;
  const icons = { activity: Activity, timer: Timer, tyre: CircleDot, "line-chart": LineChart, "trending-up": TrendingUp, layers: Layers3, "git-compare": GitCompareArrows, repeat: Repeat2, users: Users, "list-ordered": ListOrdered, gauge: Gauge, "bar-chart": BarChart3, split: Split, "calendar-clock": CalendarClock, "chart-no-axes-combined": TrendingUp } as const;
  const Icon = icons[recipe.icon as keyof typeof icons] ?? LineChart;
  return <span className={cn("grid shrink-0 place-items-center bg-gradient-to-br from-teal-50 to-blue-100 text-brand", large ? "aspect-video w-full" : "h-16 w-24 rounded-md")}><Icon className={large ? "h-10 w-10" : "h-7 w-7"} /></span>;
}

type DriverTeamOptionGroup = { team: string; drivers: string[] };

function groupedDriverOptions(drivers: string[], details: AnalysisSession["driver_details"], filter: string): DriverTeamOptionGroup[] {
  const groups = new Map<string, string[]>();
  const normalizedFilter = filter.trim().toLowerCase();
  for (const driver of drivers) {
    const detail = details.find((item) => item.abbreviation === driver);
    const team = detail?.team_name ?? "Other drivers";
    if (normalizedFilter && !`${driver} ${detail?.full_name ?? ""} ${team}`.toLowerCase().includes(normalizedFilter)) continue;
    groups.set(team, [...(groups.get(team) ?? []), driver]);
  }
  return [...groups.entries()].map(([team, groupedDrivers]) => ({ team, drivers: groupedDrivers }));
}

function teamIdentityColor(team: string, details: AnalysisSession["driver_details"]) {
  const value = details.find((detail) => detail.team_name === team)?.team_color?.trim();
  if (!value) return "#94a3b8";
  return value.startsWith("#") ? value : `#${value}`;
}

function DriverPortrait({ driver, season, className = "h-10 w-10" }: { driver: string; season?: number; className?: string }) {
  const portraitUrl = driverPortraitUrl(season, driver);
  return <span className={cn("grid shrink-0 place-items-center overflow-hidden rounded-full border border-white/80 bg-slate-100 text-[10px] font-bold text-ink", className)}>{portraitUrl ? <img src={portraitUrl} alt="" className="h-full w-full object-cover" loading="lazy" /> : driver.slice(0, 3)}</span>;
}

function DriverTeamGroup({ group, details, season, selected, onToggle }: { group: DriverTeamOptionGroup; details: AnalysisSession["driver_details"]; season?: number; selected: string[]; onToggle: (driver: string) => void }) {
  return <section className="grid gap-2"><header className="flex items-center justify-between gap-3 border-b border-line pb-2"><span className="flex min-w-0 items-center gap-2"><span className="h-5 w-1 rounded-full" style={{ backgroundColor: teamIdentityColor(group.team, details) }} /><span className="truncate text-sm font-semibold text-ink">{group.team}</span></span><span className="text-xs text-muted">{group.drivers.length}</span></header><div className="grid gap-2 sm:grid-cols-2">{group.drivers.map((driver) => { const active = selected.includes(driver); return <button key={driver} type="button" aria-pressed={active} className={cn("flex items-center justify-between gap-3 rounded-lg border p-3 text-left transition hover:border-brand", active ? "border-brand bg-teal-50 ring-1 ring-brand/20" : "border-line bg-panel")} onClick={() => onToggle(driver)}><DriverIdentity driver={driver} details={details} season={season} /><span className={cn("grid h-5 w-5 shrink-0 place-items-center rounded-full border", active ? "border-brand bg-brand text-white" : "border-slate-300 bg-white")} aria-hidden="true">{active && <CheckCircle2 className="h-3.5 w-3.5" />}</span></button>; })}</div></section>;
}

function TeamIdentity({ team, details, season }: { team: string; details: AnalysisSession["driver_details"]; season?: number }) {
  const members = details.filter((detail) => detail.team_name === team);
  return <span className="flex min-w-0 items-center gap-3"><span className="flex w-14 shrink-0 -space-x-3">{members.length > 0 ? members.slice(0, 2).map((member) => <DriverPortrait key={member.abbreviation} driver={member.abbreviation} season={season} className="h-10 w-10" />) : <span className="grid h-10 w-10 place-items-center rounded-full bg-slate-100 text-muted"><Users className="h-4 w-4" /></span>}</span><span className="grid min-w-0"><span className="truncate font-semibold text-ink">{team}</span><span className="truncate text-xs text-muted">{members.map((member) => member.abbreviation).join(" · ") || "Team"}</span></span></span>;
}

function DriverIdentity({ driver, details, season, emptyLabel = "Unknown" }: { driver: string; details: AnalysisSession["driver_details"]; season?: number; emptyLabel?: string }) {
  const detail = details.find((item) => item.abbreviation === driver);
  if (!driver) return <span className="text-muted">{emptyLabel}</span>;
  return <span className="flex min-w-0 items-center gap-3"><DriverPortrait driver={driver} season={season} /><span className="grid min-w-0"><span className="truncate font-semibold text-ink">{detail?.full_name ?? driver}</span><span className="truncate text-xs text-muted">{detail?.team_name ?? driver}</span></span></span>;
}

function PresetPicker({ presets, selectedPresetId, filter, setFilter, onSelect, disabled = false }: { presets: ParameterPreset[]; selectedPresetId: string; filter: string; setFilter: (value: string) => void; onSelect: (presetId: string) => void; disabled?: boolean }) {
  return <div className="grid gap-2">
    {presets.length > 5 && <div className="relative"><Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" /><input className="w-full rounded-md border border-line bg-panel py-2 pl-9 pr-3 text-sm outline-none focus:border-brand" value={filter} onChange={(event) => setFilter(event.target.value)} placeholder="Search presets" /></div>}
    <div className="grid max-h-52 gap-2 overflow-y-auto sm:grid-cols-2"><button type="button" disabled={disabled} className={cn("rounded-lg border p-3 text-left", selectedPresetId === noPresetValue ? "border-brand bg-teal-50" : "border-line")} onClick={() => onSelect(noPresetValue)}><span className="font-medium text-ink">No preset</span><span className="mt-1 block text-xs text-muted">Use template defaults</span></button>{presets.map((preset) => <button key={preset.preset_id} type="button" disabled={disabled} className={cn("rounded-lg border p-3 text-left transition hover:border-brand/60", preset.preset_id === selectedPresetId ? "border-brand bg-teal-50" : "border-line bg-panel")} onClick={() => onSelect(preset.preset_id)}><span className="flex items-center justify-between gap-2"><span className="truncate font-medium text-ink">{preset.display_name}</span><span className="text-xs capitalize text-muted">{preset.scope}</span></span>{preset.notes && <span className="mt-1 line-clamp-2 block text-xs text-muted">{preset.notes}</span>}</button>)}</div>
  </div>;
}

function LoadingProgress({ label, detail }: { label: string; detail: string }) {
  return <div className="overflow-hidden rounded-lg border border-brand/20 bg-teal-50/60" role="status"><div className="flex items-center gap-3 p-3"><Loader2 className="h-4 w-4 animate-spin text-brand" /><span className="grid"><span className="text-sm font-semibold text-ink">{label}</span><span className="text-xs text-muted">{detail}</span></span></div><div className="h-1 bg-teal-100"><div className="h-full w-1/3 animate-[loading-slide_1.4s_ease-in-out_infinite] rounded-full bg-brand" /></div></div>;
}

function ReportStageHeader({ stage, description }: { stage: string; description: string }) {
  return <header className="rounded-lg border border-line bg-gradient-to-r from-slate-50 to-teal-50/60 p-4"><span className="text-xs font-semibold uppercase tracking-wider text-brand">Report workflow</span><h1 className="mt-1 text-xl font-semibold text-ink">{stage}</h1><p className="mt-1 text-sm text-muted">{description}</p></header>;
}

function LoadingBlock({ label }: { label: string }) {
  return (
    <div className="flex min-h-28 items-center justify-center rounded-md border border-line bg-slate-50 text-sm font-medium text-muted">
      <span className="inline-flex items-center gap-2">
        <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
        {label}
      </span>
    </div>
  );
}

function ErrorList({ errors }: { errors: string[] }) {
  return (
    <div className="grid gap-2">
      {errors.map((error) => (
        <div key={error} className="rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-950">
          {error}
        </div>
      ))}
    </div>
  );
}

function WarningList({ warnings }: { warnings: string[] }) {
  return (
    <div className="grid gap-2">
      {warnings.map((warning) => (
        <div key={warning} className="rounded-md border border-amber-200 bg-amber-50 p-3 text-sm text-amber-950">
          {warning}
        </div>
      ))}
    </div>
  );
}

function ParameterSections({
  fields,
  allFields,
  parameters,
  diagnostics,
  season,
  drivers,
  driverDetails,
  teams,
  renderFieldAction,
  setParameter
}: {
  fields: ParameterField[];
  allFields: ParameterField[];
  parameters: Record<string, unknown>;
  diagnostics: ParameterDiagnostics | null;
  season?: number;
  drivers: string[];
  driverDetails: AnalysisSession["driver_details"];
  teams: string[];
  renderFieldAction?: (field: ParameterField) => ReactNode;
  setParameter: (field: ParameterField, value: unknown) => void;
}) {
  const groups = groupedFields(fields);
  return (
    <div className="grid gap-3">
      {groups.map(([group, groupFields]) => (
        <section key={group} className="overflow-hidden rounded-xl border border-line bg-panel shadow-sm">
          <header className="flex items-center gap-3 border-b border-line bg-slate-50/80 px-4 py-3"><ParameterGroupIcon group={group} /><h3 className="text-sm font-semibold text-ink">{group}</h3></header>
          <div className="grid gap-4 p-4 md:grid-cols-2">
            {groupFields.map((field) => {
              const state = parameterFieldState(field, allFields, parameters, diagnostics);
              const availableStints = Array.isArray(diagnostics?.analytical_basis.available_stints)
                ? diagnostics.analytical_basis.available_stints.map(String)
                : [];
              const resolvedField = field.name === "stints" && availableStints.length > 0
                ? { ...field, options: availableStints }
                : field;
              return (
                <ParameterControl
                  key={field.name}
                  field={resolvedField}
                  value={parameterValue(parameters, field.name, field.default)}
                  season={season}
                  drivers={drivers}
                  driverDetails={driverDetails}
                  teams={teams}
                  state={state}
                  fieldAction={renderFieldAction?.(field) ?? undefined}
                  setValue={(value) => setParameter(field, value)}
                />
              );
            })}
          </div>
        </section>
      ))}
    </div>
  );
}

type TrackBounds = {
  minimum: number;
  maximum: number;
};

function trackSegmentParameters(
  current: Record<string, unknown>,
  startDistance: number,
  endDistance: number,
  payload: TrackMapPayload,
  cornerSelection?: TrackCornerSelection | null
) {
  const start = Math.min(startDistance, endDistance);
  const end = Math.max(startDistance, endDistance);
  const analysis = objectValue(current.analysis);
  const selection = objectValue(current.selection);
  const cornerMetadata = cornerSelection
    ? {
        label: cornerSelection.corner.label,
        number: cornerSelection.corner.number,
        letter: cornerSelection.corner.letter ?? null,
        distance_m: cornerSelection.corner.distance_m ?? null,
        pre_padding_m: cornerSelection.prePaddingM,
        post_padding_m: cornerSelection.postPaddingM,
        projection_status: cornerSelection.corner.projection_status,
        projection_error: cornerSelection.corner.projection_error ?? null,
        display_x: cornerSelection.corner.display_x ?? null,
        display_y: cornerSelection.corner.display_y ?? null
      }
    : null;
  const next: Record<string, unknown> = {
    ...current,
    analysis: {
      ...analysis,
      distance_range_m: { start, end }
    },
    selection: {
      ...selection,
      track_segment: {
        source: cornerMetadata ? "corner_selector" : "manual_track_selector",
        start_distance_m: start,
        end_distance_m: end,
        source_driver: payload.source_driver ?? null,
        source_lap: payload.source_lap ?? null,
        point_count: payload.point_count,
        original_sample_count: payload.original_sample_count,
        downsampled: payload.downsampled,
        start_marker: markerAtDistance(payload.points, start),
        end_marker: markerAtDistance(payload.points, end),
        corner: cornerMetadata
      }
    }
  };
  delete next.distance_range_m;
  return next;
}

function trackMapDistanceBounds(payload: TrackMapPayload): TrackBounds | null {
  const distance = objectValue(payload.bounds.distance_m);
  const minimum = typeof distance.minimum === "number" ? distance.minimum : null;
  const maximum = typeof distance.maximum === "number" ? distance.maximum : null;
  if (minimum !== null && maximum !== null && Number.isFinite(minimum) && Number.isFinite(maximum) && maximum >= minimum) {
    return { minimum, maximum };
  }
  const distances = payload.points.map((point) => point.distance_m).filter(Number.isFinite);
  if (distances.length === 0) return null;
  return { minimum: Math.min(...distances), maximum: Math.max(...distances) };
}

function clampDistance(distance: number, bounds: TrackBounds) {
  if (!Number.isFinite(distance)) return bounds.minimum;
  return Math.min(Math.max(distance, bounds.minimum), bounds.maximum);
}

function polylinePoints(points: TrackMapPoint[]) {
  return points.map((point) => `${point.display_x},${point.display_y}`).join(" ");
}

function segmentPolylinePoints(points: TrackMapPoint[], startDistance: number, endDistance: number) {
  const start = Math.min(startDistance, endDistance);
  const end = Math.max(startDistance, endDistance);
  const segment = [
    markerAtDistance(points, start),
    ...points
      .filter((point) => point.distance_m > start && point.distance_m < end)
      .sort((left, right) => left.distance_m - right.distance_m),
    markerAtDistance(points, end)
  ];
  return segment.map((point) => `${point.display_x},${point.display_y}`).join(" ");
}

type MiniSectorState = PlaybackMarker["context"]["mini_sector_states"][number];

function playbackMiniSectorTrackSegments(
  points: TrackMapPoint[],
  states: PlaybackMarker["context"]["mini_sector_states"],
  groups: PlaybackMarker["context"]["mini_sector_groups"]
) {
  if (points.length < 2 || states.length === 0) return [];
  const ordered = [...points].sort((left, right) => left.distance_m - right.distance_m);
  const minimum = 0;
  const maximum = ordered[ordered.length - 1].distance_m;
  const segmentLength = (maximum - minimum) / states.length;
  if (!Number.isFinite(segmentLength) || segmentLength <= 0) return [];
  return states.map((state, index) => {
    const startDistance = minimum + index * segmentLength;
    const endDistance = index === states.length - 1 ? maximum : minimum + (index + 1) * segmentLength;
    return {
      index,
      state,
      group: groups[index] ?? 0,
      startDistance,
      endDistance,
      points: segmentPolylinePoints(ordered, startDistance, endDistance)
    };
  });
}

function playbackOfficialSectorTrackSegments(points: TrackMapPoint[], selectedMarkers: PlaybackMarker[]) {
  if (points.length < 2 || selectedMarkers.length < 2) return [];
  const ordered = [...points].sort((left, right) => left.distance_m - right.distance_m);
  const trackLength = ordered[ordered.length - 1].distance_m;
  if (!Number.isFinite(trackLength) || trackLength <= 0) return [];
  const inferredGroups = selectedMarkers.find((marker) => marker.context.mini_sector_groups.some((group) => group > 0))?.context.mini_sector_groups ?? [];
  const boundaries = [0, 1, 2, 3].map((boundaryIndex) => {
    if (boundaryIndex === 0) return 0;
    if (boundaryIndex === 3) return trackLength;
    if (inferredGroups.length === 0) return trackLength * (boundaryIndex / 3);
    const completedSegments = inferredGroups.filter((group) => group > 0 && group <= boundaryIndex).length;
    return trackLength * (completedSegments / inferredGroups.length);
  });
  return [0, 1, 2].flatMap((sectorIndex) => {
    const winner = selectedMarkers
      .map((marker) => ({ marker, time: marker.context.last_sector_times_seconds[sectorIndex] }))
      .filter((candidate): candidate is { marker: PlaybackMarker; time: number } => candidate.time !== null && candidate.time !== undefined && Number.isFinite(candidate.time))
      .sort((left, right) => left.time - right.time)[0];
    if (!winner) return [];
    const startDistance = boundaries[sectorIndex];
    const endDistance = boundaries[sectorIndex + 1];
    return [{
      sector: sectorIndex + 1,
      driver: winner.marker.driver,
      time: winner.time,
      color: winner.marker.color ?? "#0f766e",
      startDistance,
      endDistance,
      points: segmentPolylinePoints(ordered, startDistance, endDistance)
    }];
  });
}

function miniSectorStateColor(state: MiniSectorState) {
  if (state === "fastest") return TIMING_PERFORMANCE_COLORS.fastest;
  if (state === "faster") return TIMING_PERFORMANCE_COLORS.personalBest;
  if (state === "slower") return TIMING_PERFORMANCE_COLORS.slower;
  return "#cbd5e1";
}

function markerAtDistance(points: TrackMapPoint[], distance: number) {
  const ordered = [...points].sort((left, right) => left.distance_m - right.distance_m);
  if (ordered.length === 0) {
    return { distance_m: distance, display_x: 50, display_y: 50 };
  }
  if (distance <= ordered[0].distance_m) {
    return {
      distance_m: distance,
      display_x: ordered[0].display_x,
      display_y: ordered[0].display_y
    };
  }
  const last = ordered[ordered.length - 1];
  if (distance >= last.distance_m) {
    return {
      distance_m: distance,
      display_x: last.display_x,
      display_y: last.display_y
    };
  }
  for (let index = 0; index < ordered.length - 1; index += 1) {
    const left = ordered[index];
    const right = ordered[index + 1];
    if (left.distance_m <= distance && distance <= right.distance_m) {
      const span = right.distance_m - left.distance_m;
      const ratio = span === 0 ? 0 : (distance - left.distance_m) / span;
      return {
        distance_m: distance,
        display_x: left.display_x + (right.display_x - left.display_x) * ratio,
        display_y: left.display_y + (right.display_y - left.display_y) * ratio
      };
    }
  }
  return {
    distance_m: distance,
    display_x: last.display_x,
    display_y: last.display_y
  };
}

function nearestPointDistance(points: TrackMapPoint[], x: number, y: number) {
  let nearest = points[0];
  let best = Number.POSITIVE_INFINITY;
  for (const point of points) {
    const distance = Math.hypot(point.display_x - x, point.display_y - y);
    if (distance < best) {
      best = distance;
      nearest = point;
    }
  }
  return nearest.distance_m;
}

function visibleSchemaFields(fields: ParameterField[], parameters: Record<string, unknown>, mode: "basic" | "advanced") {
  return fields
    .filter((field) => mode === "advanced" || field.mode !== "advanced")
    .filter((field) => dependenciesMatch(field.visible_when, fields, parameters));
}

function groupedFields(fields: ParameterField[]) {
  const groups = new Map<string, ParameterField[]>();
  for (const field of fields) {
    const group = parameterGroup(field);
    groups.set(group, [...(groups.get(group) ?? []), field]);
  }
  return Array.from(groups.entries()).map(([group, groupFields]) => [
    group,
    groupFields.sort((left, right) => left.order - right.order)
  ] as const);
}

function parameterGroup(field: ParameterField) {
  if (field.name === "title") return "Chart";
  if (["drivers", "driver_selection_mode", "top_n", "teams", "driver_limit", "driver_order", "custom_driver_order"].includes(field.name)) return "Drivers";
  if (["lap_number", "lap_range", "box_lap_policy"].includes(field.name)) return "Laps";
  if (field.group === "General") return "Options";
  if (field.group === "Style") return "Presentation";
  return field.group ?? "Parameters";
}

function ParameterGroupIcon({ group }: { group: string }) {
  const icons: Record<string, typeof LineChart> = {
    Chart: LineChart,
    Drivers: Users,
    Laps: ListOrdered,
    Telemetry: Activity,
    Filters: Settings2,
    Presentation: Image,
    Strategy: Layers3,
    Comparison: GitCompareArrows,
    Delta: TrendingUp,
    "Pit cycle": Repeat2,
    Battle: Users,
    Position: ListOrdered,
    "Representative laps": Timer
  };
  const Icon = icons[group] ?? Settings2;
  return <span className="grid h-8 w-8 shrink-0 place-items-center rounded-lg bg-teal-50 text-brand"><Icon className="h-4 w-4" /></span>;
}

type ParameterFieldState = {
  disabled: boolean;
  required: boolean;
  error?: string;
  warning?: string;
  minimum?: number | null;
  maximum?: number | null;
  boundsLabel?: string;
};

function parameterFieldState(
  field: ParameterField,
  fields: ParameterField[],
  parameters: Record<string, unknown>,
  diagnostics: ParameterDiagnostics | null
): ParameterFieldState {
  const enabled = !field.enabled_when || Object.keys(field.enabled_when).length === 0 || dependenciesMatch(field.enabled_when, fields, parameters);
  const required = field.required || (Object.keys(field.required_when ?? {}).length > 0 && dependenciesMatch(field.required_when, fields, parameters));
  const error = diagnostics?.errors.find((item) => item.field === field.name)?.message;
  const warning = diagnostics?.warnings.find((item) => item.field === field.name)?.message;
  const bounds = rangeBounds(field, diagnostics);
  return { disabled: !enabled, required, error, warning, ...bounds };
}

function rangeBounds(field: ParameterField, diagnostics: ParameterDiagnostics | null) {
  const coverage = objectValue(diagnostics?.coverage_bounds);
  const source = field.name === "lap_range" || field.name === "lap_number"
    ? objectValue(coverage.laps)
    : field.name === "distance_range_m"
      ? objectValue(coverage.telemetry_distance_m)
      : {};
  if (source.available !== true) {
    return {};
  }
  const minimum = typeof source.minimum === "number" ? source.minimum : null;
  const maximum = typeof source.maximum === "number" ? source.maximum : null;
  const unit = field.name === "distance_range_m" ? " m" : "";
  return {
    minimum,
    maximum,
    boundsLabel: minimum !== null && maximum !== null ? `Loaded range ${minimum}-${maximum}${unit}` : undefined
  };
}

function dependenciesMatch(dependencies: Record<string, unknown>, fields: ParameterField[], parameters: Record<string, unknown>) {
  return Object.entries(dependencies ?? {}).every(([name, expected]) => {
    const field = fields.find((item) => item.name === name);
    const actual = parameterValue(parameters, name, field?.default);
    return Array.isArray(expected) ? expected.includes(actual) : actual === expected;
  });
}

function parameterValue(parameters: Record<string, unknown>, name: string, fallback: unknown) {
  if (name in parameters) return parameters[name];
  const chart = objectValue(parameters.chart);
  const selection = objectValue(parameters.selection);
  const filters = objectValue(parameters.filters);
  const analysis = objectValue(parameters.analysis);
  const presentation = objectValue(parameters.presentation);
  if (name === "title") return chart.title ?? fallback;
  if (name === "lap_range") {
    const laps = objectValue(selection.laps);
    return laps.range ?? fallback;
  }
  if (name === "lap_number") {
    const laps = objectValue(selection.laps);
    const range = objectValue(laps.range);
    const start = range.start;
    const end = range.end;
    if (typeof start === "number" && start === end) return start;
    return typeof start === "number" ? start : fallback;
  }
  if (name === "series_colors") {
    const colors = objectValue(presentation.colors);
    return colors.overrides ?? fallback;
  }
  return selection[name] ?? filters[name] ?? analysis[name] ?? presentation[name] ?? fallback;
}

function parametersWithFieldValue(parameters: Record<string, unknown>, name: string, value: unknown) {
  const next = { ...parameters, [name]: value };
  if (name === "lap_number") {
    delete next.lap_range;
    const selection = objectValue(next.selection);
    if (typeof value === "number" && Number.isFinite(value)) {
      selection.laps = { range: { start: value, end: value } };
    } else {
      const laps = objectValue(selection.laps);
      delete laps.range;
      selection.laps = laps;
    }
    next.selection = selection;
  }
  if (name === "lap_range") {
    delete next.lap_number;
    const selection = objectValue(next.selection);
    selection.laps = { ...objectValue(selection.laps), range: value };
    next.selection = selection;
  }
  return next;
}

function resetParametersByGroup(fields: ParameterField[], parameters: Record<string, unknown>, group: string) {
  const next = { ...parameters };
  for (const field of fields) {
    if (field.reset_group === group) {
      if (field.default === undefined || field.default === null) {
        delete next[field.name];
      } else {
        next[field.name] = field.default;
      }
    }
  }
  delete next[group];
  return next;
}

function clearCustomOverrides(parameters: Record<string, unknown>) {
  const next = { ...parameters };
  delete next.series_colors;
  const presentation = objectValue(next.presentation);
  if ("colors" in presentation) {
    const colors = objectValue(presentation.colors);
    delete colors.overrides;
    presentation.colors = colors;
    next.presentation = presentation;
  }
  return next;
}

function filterPresets(presets: ParameterPreset[], query: string) {
  const normalized = query.trim().toLowerCase();
  if (!normalized) return presets;
  return presets.filter((preset) =>
    `${preset.display_name} ${preset.scope} ${preset.preset_id}`.toLowerCase().includes(normalized)
  );
}

function objectValue(value: unknown): Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value) ? { ...(value as Record<string, unknown>) } : {};
}

function numericValue(value: unknown, fallback: number) {
  return typeof value === "number" && Number.isFinite(value) ? value : fallback;
}

function clampNumber(value: number, minimum: number, maximum: number) {
  return Math.min(Math.max(value, minimum), maximum);
}

function splitDrivers(value: string) {
  const drivers = value
    .split(",")
    .map((item) => item.trim().toUpperCase())
    .filter(Boolean);
  if (drivers.some((driver) => driver === "ALL" || driver === "*")) {
    return ["*"];
  }
  return drivers;
}

function defaultParameters(fields: ParameterField[]) {
  return Object.fromEntries(fields.filter((field) => field.default !== undefined && field.default !== null).map((field) => [field.name, field.default]));
}

function numberOrNull(value: string) {
  if (value.trim() === "") return null;
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : null;
}

function isRange(value: unknown): value is { start?: number | null; end?: number | null } {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isStringMap(value: unknown): value is Record<string, string> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function sameJson(left: unknown, right: unknown) {
  return JSON.stringify(left) === JSON.stringify(right);
}

function message(error: unknown) {
  return error instanceof Error ? error.message : String(error);
}
