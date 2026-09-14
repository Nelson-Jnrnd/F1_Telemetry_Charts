import type {
  AnalystNotePanelView,
  AnalysisView,
  EventCatalog,
  ExploreStageView,
  ExplorePlanView,
  ExplorePlanningDraftRequest,
  HistoryItem,
  InvestigationMutationResult,
  InvestigationCleanupPreview,
  InvestigationIntegrityReport,
  InvestigationPage,
  InvestigationRepairPreview,
  QuestionContentView,
  QuestionStageView,
  EvidenceScopeSelectionView,
  ScopeConfirmationView,
  ScopeStageView,
  CatalogueClaimKind,
  CatalogueProposalView,
  CapabilityPageView,
  CompareStageView,
  ExplainRelationshipView,
  ExplainStageView,
  GapPlanningRequest,
  PackageView,
  ParameterDiagnostics,
  PlaybackPayload,
  PluginStatus,
  ProjectConfigForm,
  ReportPlan,
  ReviewStatus,
  TrackMapPayload,
  ValidationResponse
} from "./types";
import type { WeekendSynthesis } from "./types";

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

export function getPackage() {
  return request<PackageView>("/api/package");
}

export function openPackage(path: string) {
  return request<PackageView>("/api/package/open", {
    method: "POST",
    headers: jsonHeaders,
    body: JSON.stringify({ path })
  });
}

export function updateObservationReview(observationId: string, reviewStatus: ReviewStatus, editedText?: string | null) {
  return request<PackageView>(`/api/package/observations/${observationId}/review`, {
    method: "PUT",
    headers: jsonHeaders,
    body: JSON.stringify({ review_status: reviewStatus, edited_text: editedText ?? null })
  });
}

export function regenerateDraft() {
  return request<PackageView>("/api/package/draft/regenerate", { method: "POST" });
}

export function validateConfig(config: ProjectConfigForm) {
  return request<ValidationResponse>("/api/config/validate", {
    method: "POST",
    headers: jsonHeaders,
    body: JSON.stringify({ config })
  });
}

export function saveConfig(path: string, config: ProjectConfigForm) {
  return request<ValidationResponse>("/api/config/save", {
    method: "POST",
    headers: jsonHeaders,
    body: JSON.stringify({ path, config })
  });
}

export function runConfig(config: ProjectConfigForm) {
  return request<{ status: string; output_dir: string; manifest_path: string; package: PackageView } | ValidationResponse>("/api/config/run", {
    method: "POST",
    headers: jsonHeaders,
    body: JSON.stringify({ config })
  });
}

export function validatePlugins(enabled: boolean, localPaths: string[], entryPointsEnabled: boolean) {
  return request<PluginStatus[]>("/api/plugins/validate", {
    method: "POST",
    headers: jsonHeaders,
    body: JSON.stringify({ enabled, local_paths: localPaths, entry_points_enabled: entryPointsEnabled })
  });
}

export function getHistory() {
  return request<HistoryItem[]>("/api/history");
}

export function clearHistory() {
  return request<{ status: string }>("/api/history", { method: "DELETE" });
}

export function getAnalysis() {
  return request<AnalysisView>("/api/analysis");
}

export function getInvestigations(includeArchived = false, limit = 50) {
  const params = new URLSearchParams({
    include_archived: String(includeArchived),
    limit: String(limit)
  });
  return request<InvestigationPage>(`/api/analysis/investigations?${params}`);
}

export function createInvestigation(
  payload: {
    title: string;
    actor_id: string;
    expected_index_revision: number;
    expected_index_fingerprint: string;
    question?: QuestionContentView | null;
    question_reason?: string;
  },
  mode: "desktop_authoring" | "bounded_review"
) {
  return request<InvestigationMutationResult>("/api/analysis/investigations", {
    method: "POST",
    headers: { ...jsonHeaders, "X-Workbench-Mode": mode },
    body: JSON.stringify(payload)
  });
}

export function changeInvestigationLifecycle(
  investigationId: string,
  action: "activate" | "complete" | "reopen" | "archive" | "restore",
  payload: {
    actor_id: string;
    reason: string;
    token: {
      expected_record_revision: number;
      expected_record_fingerprint: string;
      expected_index_revision: number;
      expected_index_fingerprint: string;
    };
  },
  mode: "desktop_authoring" | "bounded_review"
) {
  return request<InvestigationMutationResult>(
    `/api/analysis/investigations/${encodeURIComponent(investigationId)}/lifecycle/${action}`,
    {
      method: "POST",
      headers: { ...jsonHeaders, "X-Workbench-Mode": mode },
      body: JSON.stringify(payload)
    }
  );
}

export function getInvestigationIntegrity() {
  return request<InvestigationIntegrityReport>("/api/analysis/investigations/integrity");
}

export function getInvestigationRepairPreviews() {
  return request<InvestigationRepairPreview[]>("/api/analysis/investigations/repairs");
}

export function applyInvestigationRepair(
  preview: InvestigationRepairPreview,
  mode: "desktop_authoring" | "bounded_review"
) {
  return request<{ index_revision: number; index_fingerprint: string }>(
    "/api/analysis/investigations/repairs/apply",
    {
      method: "POST",
      headers: { ...jsonHeaders, "X-Workbench-Mode": mode },
      body: JSON.stringify({ preview, confirmed: true })
    }
  );
}

export function selectInvestigationQuestionRevision(
  investigationId: string,
  payload: {
    source_question_revision_id: string;
    actor_id: string;
    reason: string;
    token: {
      expected_record_revision: number;
      expected_record_fingerprint: string;
      expected_index_revision: number;
      expected_index_fingerprint: string;
    };
  },
  mode: "desktop_authoring" | "bounded_review"
) {
  return request<InvestigationMutationResult>(
    `/api/analysis/investigations/${encodeURIComponent(investigationId)}/questions/select-current`,
    {
      method: "POST",
      headers: { ...jsonHeaders, "X-Workbench-Mode": mode },
      body: JSON.stringify(payload)
    }
  );
}

export function getInvestigationQuestionStage(
  investigationId: string,
  mode: "desktop_authoring" | "bounded_review" = "desktop_authoring",
  limit = 50,
  cursor?: string
) {
  const params = new URLSearchParams({ mode, limit: String(limit) });
  if (cursor) params.set("cursor", cursor);
  return request<QuestionStageView>(
    `/api/analysis/investigations/${encodeURIComponent(investigationId)}/stages/question?${params}`
  );
}

export function getInvestigationAnalystNotes(
  investigationId: string,
  mode: "desktop_authoring" | "bounded_review" = "desktop_authoring",
  noteLimit = 50,
  noteCursor?: string,
  targetLimit = 200,
  targetCursor?: string
) {
  const params = new URLSearchParams({
    mode,
    note_limit: String(noteLimit),
    target_limit: String(targetLimit)
  });
  if (noteCursor) params.set("note_cursor", noteCursor);
  if (targetCursor) params.set("target_cursor", targetCursor);
  return request<AnalystNotePanelView>(
    `/api/analysis/investigations/${encodeURIComponent(investigationId)}/stages/analyst-notes?${params}`
  );
}

export function getAnalyticalCapabilities(limit = 200) {
  return request<CapabilityPageView>(`/api/analysis/capabilities?limit=${limit}`);
}

export function proposeQuestionTemplate(payload: {
  template_id: string;
  template_version: number;
  competitive_session_type: string;
  claim_kind: CatalogueClaimKind;
  parameter_values: Array<{
    name: string;
    value: string | number | string[];
    confirmed: boolean;
    confirmation_id: string | null;
  }>;
}) {
  return request<CatalogueProposalView>("/api/analysis/question-catalogue/proposals", {
    method: "POST",
    headers: jsonHeaders,
    body: JSON.stringify(payload)
  });
}

export function getInvestigationExploreStage(
  investigationId: string,
  mode: "desktop_authoring" | "bounded_review" = "desktop_authoring",
  page: {
    planLimit?: number;
    runLimit?: number;
    planCursor?: string;
    runCursor?: string;
  } = {}
) {
  const params = new URLSearchParams({
    mode,
    plan_limit: String(page.planLimit ?? 10),
    run_limit: String(page.runLimit ?? 10)
  });
  if (page.planCursor) params.set("plan_cursor", page.planCursor);
  if (page.runCursor) params.set("run_cursor", page.runCursor);
  return request<ExploreStageView>(
    `/api/analysis/investigations/${encodeURIComponent(investigationId)}/stages/explore?${params}`
  );
}

export function getInvestigationCompareStage(
  investigationId: string,
  mode: "desktop_authoring" | "bounded_review" = "desktop_authoring",
  runId?: string
) {
  const params = new URLSearchParams({ mode });
  if (runId) params.set("run_id", runId);
  return request<CompareStageView>(
    `/api/analysis/investigations/${encodeURIComponent(investigationId)}/stages/compare?${params}`
  );
}

export function getInvestigationExplainStage(
  investigationId: string,
  mode: "desktop_authoring" | "bounded_review" = "desktop_authoring",
  page: {
    evidenceCursor?: string;
    relationshipCursor?: string;
    hypothesisCursor?: string;
    gapCursor?: string;
    proposalSetCursor?: string;
    evidenceLimit?: number;
    relationshipLimit?: number;
    hypothesisLimit?: number;
    gapLimit?: number;
    proposalSetLimit?: number;
  } = {}
) {
  const params = new URLSearchParams({ mode });
  if (page.evidenceCursor) params.set("evidence_cursor", page.evidenceCursor);
  if (page.relationshipCursor) params.set("relationship_cursor", page.relationshipCursor);
  if (page.hypothesisCursor) params.set("hypothesis_cursor", page.hypothesisCursor);
  if (page.gapCursor) params.set("gap_cursor", page.gapCursor);
  if (page.proposalSetCursor) params.set("proposal_set_cursor", page.proposalSetCursor);
  if (page.evidenceLimit) params.set("evidence_limit", String(page.evidenceLimit));
  if (page.relationshipLimit) params.set("relationship_limit", String(page.relationshipLimit));
  if (page.hypothesisLimit) params.set("hypothesis_limit", String(page.hypothesisLimit));
  if (page.gapLimit) params.set("gap_limit", String(page.gapLimit));
  if (page.proposalSetLimit) params.set("proposal_set_limit", String(page.proposalSetLimit));
  return request<ExplainStageView>(
    `/api/analysis/investigations/${encodeURIComponent(investigationId)}/stages/explain?${params}`
  );
}

export function getInvestigationScopeStage(
  investigationId: string,
  mode: "desktop_authoring" | "bounded_review" = "desktop_authoring",
  page: {
    candidateLimit?: number;
    historyLimit?: number;
    candidateCursor?: string;
    historyCursor?: string;
  } = {}
) {
  const params = new URLSearchParams({
    mode,
    candidate_limit: String(page.candidateLimit ?? 25),
    history_limit: String(page.historyLimit ?? 25)
  });
  if (page.candidateCursor) params.set("candidate_cursor", page.candidateCursor);
  if (page.historyCursor) params.set("history_cursor", page.historyCursor);
  return request<ScopeStageView>(
    `/api/analysis/investigations/${encodeURIComponent(investigationId)}/stages/scope?${params}`
  );
}

export function previewInvestigationScope(
  investigationId: string,
  selections: EvidenceScopeSelectionView[],
  mode: "desktop_authoring" | "bounded_review"
) {
  return request<ScopeConfirmationView>(
    `/api/analysis/investigations/${encodeURIComponent(investigationId)}/stages/scope/confirmation`,
    {
      method: "POST",
      headers: { ...jsonHeaders, "X-Workbench-Mode": mode },
      body: JSON.stringify({ selections })
    }
  );
}

export function createInvestigationScope(
  investigationId: string,
  payload: {
    selections: EvidenceScopeSelectionView[];
    rationale: string;
    actor_id: string;
    acknowledged_omitted_relationship_revision_ids: string[];
    expected_graph_revision: number;
    expected_graph_fingerprint: string;
  },
  mode: "desktop_authoring" | "bounded_review"
) {
  return request<ScopeStageView["history"][number]["scope"]>(
    `/api/analysis/investigations/${encodeURIComponent(investigationId)}/evidence/scopes`,
    {
      method: "POST",
      headers: { ...jsonHeaders, "X-Workbench-Mode": mode },
      body: JSON.stringify(payload)
    }
  );
}

export function proposeInvestigationRelationship(
  investigationId: string,
  payload: {
    evidence_item_id: string;
    target_id: string;
    role: "supports" | "challenges" | "contradicts" | "contextualizes" | "confounds" | "insufficient";
    materiality: "material" | "supplementary";
    reason_codes: string[];
    rationale: string;
    actor_id: string;
    expected_graph_revision: number;
    expected_graph_fingerprint: string;
  },
  mode: "desktop_authoring" | "bounded_review"
) {
  return request<ExplainRelationshipView["relationship"]>(
    `/api/analysis/investigations/${encodeURIComponent(investigationId)}/evidence/relationships/manual`,
    {
      method: "POST",
      headers: { ...jsonHeaders, "X-Workbench-Mode": mode },
      body: JSON.stringify(payload)
    }
  );
}

export function reviewInvestigationRelationship(
  investigationId: string,
  relationshipRevisionId: string,
  payload: {
    decision: "accepted" | "rejected" | "retired";
    reason_codes: string[];
    rationale: string;
    actor_id: string;
    expected_graph_revision: number;
    expected_graph_fingerprint: string;
  },
  mode: "desktop_authoring" | "bounded_review"
) {
  return request<ExplainRelationshipView["relationship"]>(
    `/api/analysis/investigations/${encodeURIComponent(investigationId)}/evidence/relationships/${encodeURIComponent(relationshipRevisionId)}/review`,
    {
      method: "POST",
      headers: { ...jsonHeaders, "X-Workbench-Mode": mode },
      body: JSON.stringify(payload)
    }
  );
}

export function recordInvestigationEvaluation(
  investigationId: string,
  payload: {
    target_id: string;
    disposition: import("./types").EvaluationDisposition;
    reason_codes: string[];
    rationale: string;
    conditions: string[];
    limitations: string[];
    actor_id: string;
    expected_graph_revision: number;
    expected_graph_fingerprint: string;
  },
  mode: "desktop_authoring" | "bounded_review"
) {
  return request<NonNullable<ExplainStageView["hypotheses"][number]["evaluation"]>>(
    `/api/analysis/investigations/${encodeURIComponent(investigationId)}/evidence/evaluations`,
    {
      method: "POST",
      headers: { ...jsonHeaders, "X-Workbench-Mode": mode },
      body: JSON.stringify(payload)
    }
  );
}

export function createInvestigationGap(
  investigationId: string,
  payload: {
    evaluation_id: string;
    kind: ExplainStageView["gaps"][number]["gap"]["kind"];
    reason_codes: string[];
    relationship_revision_ids: string[];
  },
  mode: "desktop_authoring" | "bounded_review"
) {
  return request<ExplainStageView["gaps"][number]["gap"]>(
    `/api/analysis/investigations/${encodeURIComponent(investigationId)}/evidence/gaps`,
    { method: "POST", headers: { ...jsonHeaders, "X-Workbench-Mode": mode }, body: JSON.stringify(payload) }
  );
}

export function stopInvestigationGap(
  investigationId: string,
  gapId: string,
  payload: {
    stop_state: "resolved" | "analyst_stopped";
    rationale: string;
    actor_id: string;
    expected_graph_revision: number;
    expected_graph_fingerprint: string;
  },
  mode: "desktop_authoring" | "bounded_review"
) {
  return request<ExplainStageView["gaps"][number]["gap"]>(
    `/api/analysis/investigations/${encodeURIComponent(investigationId)}/evidence/gaps/${encodeURIComponent(gapId)}/stop`,
    { method: "POST", headers: { ...jsonHeaders, "X-Workbench-Mode": mode }, body: JSON.stringify(payload) }
  );
}

export function generateInvestigationGapProposals(
  investigationId: string,
  evaluationId: string,
  mode: "desktop_authoring" | "bounded_review"
) {
  return request<Array<ExplainStageView["proposal_sets"][number]["proposal_set"]>>(
    `/api/analysis/investigations/${encodeURIComponent(investigationId)}/evidence/evaluations/${encodeURIComponent(evaluationId)}/gap-proposals`,
    { method: "POST", headers: { "X-Workbench-Mode": mode } }
  );
}

export function useInvestigationGapProposal(
  investigationId: string,
  proposalSetId: string,
  proposalId: string,
  payload: {
    actor_id: string;
    rationale: string;
    expected_graph_revision: number;
    expected_graph_fingerprint: string;
  },
  mode: "desktop_authoring" | "bounded_review"
) {
  return request<GapPlanningRequest>(
    `/api/analysis/investigations/${encodeURIComponent(investigationId)}/evidence/proposal-sets/${encodeURIComponent(proposalSetId)}/proposals/${encodeURIComponent(proposalId)}/accept`,
    { method: "POST", headers: { ...jsonHeaders, "X-Workbench-Mode": mode }, body: JSON.stringify(payload) }
  );
}

type InvestigationHypothesisMutationPayload = {
  actor_id: string;
  reason: string;
  token: {
    expected_record_revision: number;
    expected_record_fingerprint: string;
    expected_index_revision: number;
    expected_index_fingerprint: string;
  };
};

export function createInvestigationHypothesis(
  investigationId: string,
  payload: InvestigationHypothesisMutationPayload & {
    text: string;
    linked_question_revision_ids: string[];
  },
  mode: "desktop_authoring" | "bounded_review"
) {
  return request<InvestigationMutationResult>(
    `/api/analysis/investigations/${encodeURIComponent(investigationId)}/hypotheses`,
    {
      method: "POST",
      headers: { ...jsonHeaders, "X-Workbench-Mode": mode },
      body: JSON.stringify(payload)
    }
  );
}

export function reviseInvestigationHypothesis(
  investigationId: string,
  hypothesisId: string,
  payload: InvestigationHypothesisMutationPayload & {
    text: string;
    linked_question_revision_ids: string[];
  },
  mode: "desktop_authoring" | "bounded_review"
) {
  return request<InvestigationMutationResult>(
    `/api/analysis/investigations/${encodeURIComponent(investigationId)}/hypotheses/${encodeURIComponent(hypothesisId)}`,
    {
      method: "POST",
      headers: { ...jsonHeaders, "X-Workbench-Mode": mode },
      body: JSON.stringify(payload)
    }
  );
}

export function changeInvestigationHypothesisLifecycle(
  investigationId: string,
  hypothesisId: string,
  action: "retire" | "restore",
  payload: InvestigationHypothesisMutationPayload,
  mode: "desktop_authoring" | "bounded_review"
) {
  return request<InvestigationMutationResult>(
    `/api/analysis/investigations/${encodeURIComponent(investigationId)}/hypotheses/${encodeURIComponent(hypothesisId)}/${action}`,
    {
      method: "POST",
      headers: { ...jsonHeaders, "X-Workbench-Mode": mode },
      body: JSON.stringify(payload)
    }
  );
}

export function createInvestigationAnalystNote(
  investigationId: string,
  payload: InvestigationHypothesisMutationPayload & {
    target_kind: AnalystNotePanelView["targets"][number]["target_kind"];
    target_id: string;
    text: string;
  },
  mode: "desktop_authoring" | "bounded_review"
) {
  return request<InvestigationMutationResult>(
    `/api/analysis/investigations/${encodeURIComponent(investigationId)}/annotations`,
    {
      method: "POST",
      headers: { ...jsonHeaders, "X-Workbench-Mode": mode },
      body: JSON.stringify(payload)
    }
  );
}

export function reviseInvestigationAnalystNote(
  investigationId: string,
  annotationId: string,
  payload: InvestigationHypothesisMutationPayload & { text: string },
  mode: "desktop_authoring" | "bounded_review"
) {
  return request<InvestigationMutationResult>(
    `/api/analysis/investigations/${encodeURIComponent(investigationId)}/annotations/${encodeURIComponent(annotationId)}`,
    {
      method: "POST",
      headers: { ...jsonHeaders, "X-Workbench-Mode": mode },
      body: JSON.stringify(payload)
    }
  );
}

export function changeInvestigationAnalystNoteLifecycle(
  investigationId: string,
  annotationId: string,
  action: "archive" | "restore",
  payload: InvestigationHypothesisMutationPayload,
  mode: "desktop_authoring" | "bounded_review"
) {
  return request<InvestigationMutationResult>(
    `/api/analysis/investigations/${encodeURIComponent(investigationId)}/annotations/${encodeURIComponent(annotationId)}/${action}`,
    {
      method: "POST",
      headers: { ...jsonHeaders, "X-Workbench-Mode": mode },
      body: JSON.stringify(payload)
    }
  );
}

export function preflightInvestigationPlan(
  investigationId: string,
  payload: ExplorePlanningDraftRequest,
  mode: "desktop_authoring" | "bounded_review"
) {
  return request<ExplorePlanView["plan"]>(
    `/api/analysis/investigations/${encodeURIComponent(investigationId)}/planning/preflight`,
    {
      method: "POST",
      headers: { ...jsonHeaders, "X-Workbench-Mode": mode },
      body: JSON.stringify(payload)
    }
  );
}

export function createInvestigationPlan(
  payload: ExplorePlanView["plan"]["planning_request"],
  mode: "desktop_authoring" | "bounded_review"
) {
  return request<ExplorePlanView["plan"]>("/api/analysis/plans", {
    method: "POST",
    headers: { ...jsonHeaders, "X-Workbench-Mode": mode },
    body: JSON.stringify(payload)
  });
}

export function attachInvestigationPlan(
  investigationId: string,
  planId: string,
  payload: {
    actor_id: string;
    reason: string;
    token: {
      expected_record_revision: number;
      expected_record_fingerprint: string;
      expected_index_revision: number;
      expected_index_fingerprint: string;
    };
  },
  mode: "desktop_authoring" | "bounded_review"
) {
  return request<InvestigationMutationResult>(
    `/api/analysis/investigations/${encodeURIComponent(investigationId)}/plans/${encodeURIComponent(planId)}/attach`,
    {
      method: "POST",
      headers: { ...jsonHeaders, "X-Workbench-Mode": mode },
      body: JSON.stringify(payload)
    }
  );
}

export function startInvestigationRun(
  investigationId: string,
  planId: string,
  requestToken: string,
  mode: "desktop_authoring" | "bounded_review",
  options?: {
    executionMode?: "normal" | "historical_replay";
    historicalReplay?: {
      confirmed_by: string;
      confirmed_at: string;
      reason: string;
      outdated_reasons: string[];
    } | null;
    forceRecompute?: boolean;
  }
) {
  return request<ExploreStageView["runs"][number]["run"]>(
    `/api/analysis/investigations/${encodeURIComponent(investigationId)}/plans/${encodeURIComponent(planId)}/runs`,
    {
      method: "POST",
      headers: { ...jsonHeaders, "X-Workbench-Mode": mode },
      body: JSON.stringify({
        mode: options?.executionMode ?? "normal",
        historical_replay: options?.historicalReplay ?? null,
        force_recompute: options?.forceRecompute ?? false,
        request_token: requestToken
      })
    }
  );
}

export function cancelInvestigationRun(investigationId: string, runId: string, reason: string, mode: "desktop_authoring" | "bounded_review") {
  return request<ExploreStageView["runs"][number]["run"]>(
    `/api/analysis/investigations/${encodeURIComponent(investigationId)}/runs/${encodeURIComponent(runId)}/cancel`,
    {
      method: "POST",
      headers: { ...jsonHeaders, "X-Workbench-Mode": mode },
      body: JSON.stringify({ actor_id: "local-analyst", reason })
    }
  );
}

export function retryInvestigationRun(investigationId: string, runId: string, reason: string, mode: "desktop_authoring" | "bounded_review") {
  return request<ExploreStageView["runs"][number]["run"]>(
    `/api/analysis/investigations/${encodeURIComponent(investigationId)}/runs/${encodeURIComponent(runId)}/retry`,
    {
      method: "POST",
      headers: { ...jsonHeaders, "X-Workbench-Mode": mode },
      body: JSON.stringify({ reason })
    }
  );
}

export function recoverInvestigationRun(investigationId: string, runId: string, mode: "desktop_authoring" | "bounded_review") {
  return request<ExploreStageView["runs"][number]["run"]>(
    `/api/analysis/investigations/${encodeURIComponent(investigationId)}/runs/${encodeURIComponent(runId)}/recover`,
    { method: "POST", headers: { ...jsonHeaders, "X-Workbench-Mode": mode } }
  );
}

export function attachInvestigationRun(
  investigationId: string,
  runId: string,
  payload: {
    actor_id: string;
    reason: string;
    token: {
      expected_record_revision: number;
      expected_record_fingerprint: string;
      expected_index_revision: number;
      expected_index_fingerprint: string;
    };
  },
  mode: "desktop_authoring" | "bounded_review"
) {
  return request<InvestigationMutationResult>(
    `/api/analysis/investigations/${encodeURIComponent(investigationId)}/runs/${encodeURIComponent(runId)}/attach`,
    {
      method: "POST",
      headers: { ...jsonHeaders, "X-Workbench-Mode": mode },
      body: JSON.stringify(payload)
    }
  );
}

export function previewInvestigationResultCleanup() {
  return request<InvestigationCleanupPreview>("/api/analysis/investigation-results/cleanup");
}

export function confirmInvestigationResultCleanup(preview: InvestigationCleanupPreview, reuseKeys: string[], mode: "desktop_authoring" | "bounded_review") {
  return request<{ deleted: number }>("/api/analysis/investigation-results/cleanup", {
    method: "POST",
    headers: { ...jsonHeaders, "X-Workbench-Mode": mode },
    body: JSON.stringify({ preview, reuse_keys: reuseKeys })
  });
}

export function focusInvestigation(
  investigationId: string,
  payload: {
    actor_id: string;
    reason: string;
    token: {
      expected_record_revision: number;
      expected_record_fingerprint: string;
      expected_index_revision: number;
      expected_index_fingerprint: string;
    };
  }
) {
  return request<InvestigationMutationResult>(`/api/analysis/investigations/${encodeURIComponent(investigationId)}/focus`, {
    method: "POST",
    headers: jsonHeaders,
    body: JSON.stringify(payload)
  });
}

export function reviseInvestigationQuestion(
  investigationId: string,
  payload: {
    actor_id: string;
    reason: string;
    content: QuestionContentView;
    parent_question_revision_id: string | null;
    token: {
      expected_record_revision: number;
      expected_record_fingerprint: string;
      expected_index_revision: number;
      expected_index_fingerprint: string;
    };
  },
  mode: "desktop_authoring" | "bounded_review"
) {
  return request<InvestigationMutationResult>(
    `/api/analysis/investigations/${encodeURIComponent(investigationId)}/questions`,
    {
      method: "POST",
      headers: { ...jsonHeaders, "X-Workbench-Mode": mode },
      body: JSON.stringify(payload)
    }
  );
}

export function getAnalysisCoverage() {
  return request<Record<string, unknown>>("/api/analysis/coverage");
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

export function refreshAnalysisReview() {
  return request<AnalysisView>("/api/analysis/review/refresh", { method: "POST" });
}

export function composeAnalysisWeekend(payload: Record<string, unknown>) {
  return request<AnalysisView>("/api/analysis/weekend/compose", {
    method: "POST",
    headers: jsonHeaders,
    body: JSON.stringify(payload)
  });
}

export function getAnalysisWeekend(claimLimit = 20) {
  return request<WeekendSynthesis & { claim_count: number }>(`/api/analysis/weekend?claim_limit=${claimLimit}`);
}

export function exportAnalysisWeekend() {
  return request<AnalysisView>("/api/analysis/weekend/export", { method: "POST" });
}

export function reviewAnalysisReportItem(
  itemId: string,
  payload: {
    review_status: "pending" | "accepted" | "edited" | "rejected";
    evidence_fingerprint: string;
    edited_text?: string | null;
  }
) {
  return request<AnalysisView>(`/api/analysis/report/items/${encodeURIComponent(itemId)}/review`, {
    method: "PUT",
    headers: jsonHeaders,
    body: JSON.stringify(payload)
  });
}

export function updateAnalysisReportPlan(plan: ReportPlan, evidenceFingerprint: string) {
  return request<AnalysisView>("/api/analysis/report/plan", {
    method: "PUT",
    headers: jsonHeaders,
    body: JSON.stringify({ plan, evidence_fingerprint: evidenceFingerprint })
  });
}

export function updateAnalysisPublication(
  plan: import("./types").PublicationPlan,
  editorial: import("./types").PublicationEditorial,
  evidenceFingerprint: string
) {
  return request<AnalysisView>("/api/analysis/publication", {
    method: "PUT",
    headers: jsonHeaders,
    body: JSON.stringify({ plan, editorial, evidence_fingerprint: evidenceFingerprint })
  });
}

export function regenerateAnalysisReportDraft() {
  return request<AnalysisView>("/api/analysis/report/draft/regenerate", { method: "POST" });
}

export function exportAnalysis() {
  return request<AnalysisView>("/api/analysis/export", { method: "POST" });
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
