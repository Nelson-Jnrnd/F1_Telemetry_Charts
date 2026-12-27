import type { AnalysisView, EventCatalog, MediaSearch, MediaUpload, ParameterDiagnostics, PlaybackPayload, PluginStatus, PreparedMedia, ReportAnswer, ReportExploration, ReportJob, ReportRequest, ReportSummary, ReportTakeawayDraft, ReportView, TrackMapPayload, VideoCut } from "./types";

export class ApiError extends Error {
  constructor(
    message: string,
    public readonly status: number
  ) {
    super(message);
  }
}

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, init);
  const contentType = response.headers.get("content-type") ?? "";
  const payload = contentType.includes("application/json") ? await response.json() : await response.text();
  if (!response.ok) {
    const message = typeof payload === "object" && payload !== null && "detail" in payload ? String(payload.detail) : String(payload);
    throw new ApiError(message || "Request failed", response.status);
  }
  return payload as T;
}

const jsonHeaders = { "Content-Type": "application/json" };

export function validatePlugins(enabled: boolean, localPaths: string[], entryPointsEnabled: boolean) {
  return request<PluginStatus[]>("/api/plugins/validate", {
    method: "POST",
    headers: jsonHeaders,
    body: JSON.stringify({ enabled, local_paths: localPaths, entry_points_enabled: entryPointsEnabled })
  });
}

export function getReports() {
  return request<ReportSummary[]>("/api/reports");
}

export function startReport(payload: ReportRequest) {
  return request<ReportJob>("/api/reports", {
    method: "POST",
    headers: jsonHeaders,
    body: JSON.stringify(payload)
  });
}

export function getReportJob(jobId: string) {
  return request<ReportJob>(`/api/reports/jobs/${jobId}`);
}

export function getReportExploration(reportId: string) {
  return request<ReportExploration>(`/api/reports/${reportId}/explore`);
}

export function askReport(reportId: string, view: ReportView) {
  return request<ReportAnswer>(`/api/reports/${reportId}/explore`, {
    method: "POST",
    headers: jsonHeaders,
    body: JSON.stringify(view)
  });
}

export function saveTakeaways(reportId: string, takeaways: ReportTakeawayDraft[]) {
  return request<ReportSummary>(`/api/reports/${reportId}/takeaways`, {
    method: "PUT",
    headers: jsonHeaders,
    body: JSON.stringify({ takeaways: takeaways.map(({ text, view, media }) => ({ text, view, media: media ?? null })) })
  });
}

export function mediaAddress(reportId: string, file: string) {
  return `/api/reports/${reportId}/media/${file}`;
}

export function uploadMedia(reportId: string, file: File) {
  return request<MediaUpload>(`/api/reports/${reportId}/media`, {
    method: "POST",
    headers: { "Content-Type": "application/octet-stream" },
    body: file
  });
}

export function cutMedia(reportId: string, uploadId: string, cut: VideoCut) {
  return request<PreparedMedia>(`/api/reports/${reportId}/media/${uploadId}/cut`, {
    method: "POST",
    headers: jsonHeaders,
    body: JSON.stringify(cut)
  });
}

export async function discardMedia(reportId: string, name: string) {
  await request<string>(`/api/reports/${reportId}/media/${name}`, { method: "DELETE" });
}

export function searchMedia(reportId: string, words: string | null) {
  return request<MediaSearch>(`/api/reports/${reportId}/media/search`, {
    method: "POST",
    headers: jsonHeaders,
    body: JSON.stringify({ words })
  });
}

export function getAnalysisEvents(season: number) {
  return request<EventCatalog[]>(`/api/analysis/events?year=${encodeURIComponent(season)}`);
}

export function createAnalysis(path: string, name: string) {
  return request<AnalysisView>("/api/analysis/create", {
    method: "POST",
    headers: jsonHeaders,
    body: JSON.stringify({ path, name })
  });
}

export function openAnalysis(path: string) {
  return request<AnalysisView>("/api/analysis/open", {
    method: "POST",
    headers: jsonHeaders,
    body: JSON.stringify({ path })
  });
}

export function pickAnalysisDirectory(initialPath?: string | null) {
  return request<{ status: "selected" | "cancelled" | "unavailable"; path?: string | null; message?: string | null }>("/api/analysis/pick-directory", {
    method: "POST",
    headers: jsonHeaders,
    body: JSON.stringify({ initial_path: initialPath ?? null })
  });
}

export function saveAnalysis() {
  return request<AnalysisView>("/api/analysis/save", { method: "POST" });
}

export function addAnalysisSession(payload: {
  name?: string | null;
  session: { season: number; event: string; session: string };
  drivers: string[];
  data_cache: { directory?: string; mode?: "cache-or-fetch" | "cache-only"; fixture_path?: string | null };
  load?: boolean;
}) {
  return request<AnalysisView>("/api/analysis/sessions", {
    method: "POST",
    headers: jsonHeaders,
    body: JSON.stringify(payload)
  });
}

export function loadAnalysisSession(sessionId: string) {
  return request<AnalysisView>(`/api/analysis/sessions/${sessionId}/load`, { method: "POST" });
}

export function removeAnalysisSession(sessionId: string, confirmDeleteDependents: boolean) {
  return request<AnalysisView>(`/api/analysis/sessions/${sessionId}?confirm_delete_dependents=${confirmDeleteDependents}`, { method: "DELETE" });
}

export function addAnalysisChart(payload: { template_id: string; recipe_id?: string; target_session_ids: string[]; name?: string | null; parameters?: Record<string, unknown>; preset_id?: string | null }) {
  return request<AnalysisView>("/api/analysis/charts", {
    method: "POST",
    headers: jsonHeaders,
    body: JSON.stringify(payload)
  });
}

export function updateAnalysisChart(chartId: string, payload: { name?: string | null; target_session_ids?: string[]; parameters?: Record<string, unknown>; preset_id?: string | null }) {
  return request<AnalysisView>(`/api/analysis/charts/${chartId}`, {
    method: "PUT",
    headers: jsonHeaders,
    body: JSON.stringify(payload)
  });
}

export function removeAnalysisChart(chartId: string) {
  return request<AnalysisView>(`/api/analysis/charts/${chartId}`, { method: "DELETE" });
}

export function generateAnalysisCharts(chartIds?: string[]) {
  return request<AnalysisView>("/api/analysis/charts/generate", {
    method: "POST",
    headers: jsonHeaders,
    body: JSON.stringify({ chart_ids: chartIds ?? null })
  });
}

export function resolveAnalysisChartDiagnostics(payload: { template_id: string; recipe_id?: string; target_session_ids: string[]; parameters?: Record<string, unknown> }) {
  return request<ParameterDiagnostics>("/api/analysis/charts/diagnostics", {
    method: "POST",
    headers: jsonHeaders,
    body: JSON.stringify(payload)
  });
}

export function getAnalysisTrackMap(payload: { template_id: string; recipe_id?: string; target_session_ids: string[]; parameters?: Record<string, unknown>; max_points?: number }) {
  return request<TrackMapPayload>("/api/analysis/track-map", {
    method: "POST",
    headers: jsonHeaders,
    body: JSON.stringify(payload)
  });
}

export function saveAnalysisPreset(payload: { template_id: string; recipe_id?: string; display_name: string; parameters: Record<string, unknown>; scope: "analysis" | "global"; notes?: string | null; replace_existing?: boolean }) {
  return request<AnalysisView>("/api/analysis/presets", {
    method: "POST",
    headers: jsonHeaders,
    body: JSON.stringify(payload)
  });
}

export function updateAnalysisPreset(presetId: string, payload: { display_name?: string | null; parameters?: Record<string, unknown> | null; replace_existing?: boolean }) {
  return request<AnalysisView>(`/api/analysis/presets/${presetId}`, {
    method: "PUT",
    headers: jsonHeaders,
    body: JSON.stringify(payload)
  });
}

export function deleteAnalysisPreset(presetId: string) {
  return request<AnalysisView>(`/api/analysis/presets/${presetId}`, { method: "DELETE" });
}

export function getAnalysisPlayback(payload: {
  session_id: string;
  mode?: "time" | "lap";
  cursor?: number | null;
  start_lap?: number | null;
  end_lap?: number | null;
  selected_drivers?: string[] | null;
  max_frames?: number;
  max_markers?: number;
  max_points?: number;
  maximum_sample_gap_seconds?: number;
  maximum_timing_sample_age_seconds?: number;
}, signal?: AbortSignal) {
  return request<PlaybackPayload>("/api/analysis/playback", {
    method: "POST",
    headers: jsonHeaders,
    body: JSON.stringify(payload),
    signal
  });
}

export function openDefaultAnalysis() {
  return request<AnalysisView>("/api/analysis/default", { method: "POST" });
}
