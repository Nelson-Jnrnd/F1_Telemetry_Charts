export type Page = "workbench" | "plugins" | "history";
export type HealthStatus = "healthy" | "warning" | "unhealthy";
export type ReviewStatus = "accepted" | "rejected" | "edited" | "unreviewed";

export type Finding = {
  severity: "error" | "warning" | "info";
  code: string;
  message: string;
  path?: string | null;
};

export type Artifact = {
  artifact_id: string;
  recipe_id: string;
  title?: string | null;
  image_path?: string | null;
  metadata_path?: string | null;
  [key: string]: unknown;
};

export type Manifest = {
  project_id?: string;
  created_at?: string;
  artifacts: Artifact[];
  markdown_path?: string | null;
  observations_path?: string | null;
  review_path?: string | null;
  [key: string]: unknown;
};

export type Observation = {
  observation_id: string;
  review_status: ReviewStatus;
  text: string;
  edited_text?: string | null;
  confidence?: string | number | null;
  evidence?: Array<{
    artifact_id: string;
    recipe_id: string;
    image_path: string;
    metadata_path: string;
    source_fields?: string[];
  }>;
  metrics?: Array<{ name: string; value: string | number; unit?: string | null; driver?: string | null }>;
  limitations?: string[];
  [key: string]: unknown;
};

export type PackageView = {
  package_path: string;
  manifest: Manifest | null;
  health: { status: HealthStatus; findings: Finding[] };
  observations: Observation[];
  review: unknown[];
  results: Array<Record<string, unknown> & { chart_evidence?: ReportEvidence[] }>;
  assessments: ReportAssessment[];
  findings: ReportClaim[];
  report?: ReportPlan | null;
  report_review: ReportReviewEntry[];
  publication_plan?: PublicationPlan | null;
  publication_readiness?: PublicationReadiness | null;
  draft_markdown?: string | null;
};

export type ReportDisposition = "reportable" | "context_only" | "not_reportable" | "unsupported" | "unavailable";

export type ReportEvidence = {
  chart_instance_id: string;
  artifact_id?: string | null;
  title?: string | null;
  image_path?: string | null;
  metadata_path?: string | null;
};

export type ReportClaim = {
  finding_id: string;
  finding_kind: "finding" | "conclusion";
  finding_type: string;
  evidence_fingerprint: string;
  text: string;
  section: string;
  confidence: string;
  comparison_basis: Record<string, unknown>;
  limitations: string[];
  evidence: ReportEvidence[];
};

export type ReportAssessment = {
  assessment_id: string;
  result_type: string;
  report_disposition: ReportDisposition;
  reason_code: string;
  reasons: string[];
  next_action?: string | null;
  technical_details: Record<string, unknown>;
};

export type ReportReviewEntry = {
  item_id: string;
  reviewed_evidence_fingerprint: string;
  review_status: "pending" | "accepted" | "edited" | "rejected";
  edited_text?: string | null;
};

export type ReportPlanItem = {
  item_id: string;
  item_type: "claim" | "chart" | "assessment";
  reference_id: string;
  included: boolean;
};

export type ReportPlanSection = {
  section_id: string;
  title: string;
  included: boolean;
  items: ReportPlanItem[];
};

export type ReportPlan = {
  schema_version: number;
  template_version: number;
  target_session_id: string;
  sections: ReportPlanSection[];
};

export type EditorialField = {
  value: string;
  provenance: "human";
  dependency_fingerprints: string[];
  review_required: boolean;
};

export type PublicationSection = "headline" | "standfirst" | "at_a_glance" | "how_the_race_developed" | "pace_and_strategy" | "key_comparison" | "how_qualifying_unfolded" | "pole_and_cutoff_battles" | "sector_comparison" | "session_context" | "official_classification" | "relevant_runs" | "matched_long_run_comparison" | "observed_run_trend" | "conclusion" | "methods_and_evidence";

export type PublicationClaimPlacement = {
  finding_id: string;
  section: PublicationSection;
  included: boolean;
  selection_mode: "automatic" | "explicit";
  summary_reference?: string | null;
};

export type PublicationChartPlacement = {
  chart_instance_id: string;
  section: PublicationSection;
  purpose: string;
  finding_ids: string[];
  result_ids: string[];
  caption: EditorialField;
  alt_text: EditorialField;
  included: boolean;
  selection_mode: "automatic" | "explicit";
};

export type PublicationEditorial = {
  headline: EditorialField;
  standfirst: EditorialField;
  section_ledes: Record<string, EditorialField>;
  conclusion: EditorialField;
  source_urls: string[];
};

export type PublicationPlan = {
  schema_version: number;
  policy_id: string;
  policy_version: number;
  target_session_id: string;
  section_order: PublicationSection[];
  claims: PublicationClaimPlacement[];
  charts: PublicationChartPlacement[];
};

export type PublicationReadiness = {
  ready: boolean;
  state: "evidence_ready" | "editorial_work_required" | "review_required" | "publication_draft_ready" | "export_current";
  next_action: string;
  blockers: string[];
  checks: Record<string, boolean>;
  package_integrity: "valid" | "invalid" | "unchecked";
};

export type PluginRecipe = {
  recipe_id: string;
  display_name: string;
  required_dataset_fields: string[];
  factory: string;
  output_artifact_types: string[];
};

export type PluginStatus = {
  plugin_id: string;
  display_name?: string | null;
  version?: string | null;
  provider?: string | null;
  source_type: "local_path" | "entry_point";
  source_location: string;
  status: "valid" | "invalid";
  recipes: PluginRecipe[];
  warnings: string[];
  errors: string[];
};

export type HistoryItem = {
  package_path: string;
  action: string;
  [key: string]: string;
};

export type ValidationResponse = {
  status: "valid" | "invalid" | "saved";
  config?: ProjectConfigForm | null;
  issues: { path: string; message: string }[];
};

export type SelectedDetail =
  | { kind: "observation"; value: Observation }
  | { kind: "finding"; value: Finding }
  | { kind: "plugin"; value: PluginStatus }
  | { kind: "recipe"; value: PluginRecipe & { plugin_id?: string; source?: string } }
  | { kind: "history"; value: HistoryItem }
  | { kind: "draft"; value: { markdownPath?: string | null; reviewCount: number } };

export type ParameterField = {
  name: string;
  label: string;
  field_type: "text" | "number" | "checkbox" | "select" | "multi_select" | "driver_selector" | "lap_range" | "color" | "color_map" | "numeric_range" | "object";
  required: boolean;
  default?: unknown;
  options: string[];
  minimum?: number | null;
  maximum?: number | null;
  group?: string | null;
  order: number;
  mode: "basic" | "advanced";
  visible_when: Record<string, unknown>;
  enabled_when: Record<string, unknown>;
  required_when: Record<string, unknown>;
  reset_group?: string | null;
};

export type RecipeParameterSchema = {
  recipe_id: string;
  schema_version: number;
  fields: ParameterField[];
};

export type AnalysisSession = {
  session_id: string;
  name: string;
  session: { season: number; event: string; session: string };
  drivers: string[];
  driver_details: Array<{
    abbreviation: string;
    full_name?: string | null;
    team_name?: string | null;
    team_color?: string | null;
    headshot_url?: string | null;
    country_code?: string | null;
  }>;
  available_teams: string[];
  data_cache: { directory: string; mode: "cache-or-fetch" | "cache-only"; fixture_path: string | null };
  load_state: "not_loaded" | "loading" | "loaded" | "failed" | "stale";
  snapshot?: {
    snapshot_id: string;
    dataset_hash: string;
    dataset_path: string;
    snapshot_path: string;
    source_type?: "fixture" | "fastf1";
    cache_mode?: "cache-or-fetch" | "cache-only";
    created_at?: string;
    coverage?: { laps?: number; telemetry?: number; timing?: number; weather?: number; track_geometry?: boolean };
    session_result?: {
      kind?: "race" | "qualifying" | "practice" | "session";
      source?: string;
      status?: "available" | "partial" | "unavailable";
      rows?: Array<{
        position: number;
        driver: string;
        full_name?: string | null;
        team_name?: string | null;
        team_color?: string | null;
        grid_position?: number | null;
        positions_gained?: number | null;
        status?: string | null;
        best_time_seconds?: number | null;
        gap_seconds?: number | null;
        lap_count?: number | null;
        segment_times?: Record<string, number | null>;
      }>;
    };
    session_facts?: {
      round_number?: number | null;
      official_name?: string | null;
      track_length_km?: number | null;
      corner_count?: number | null;
      conditions?: string;
      air_temp_min_c?: number | null;
      air_temp_max_c?: number | null;
      track_temp_min_c?: number | null;
      track_temp_max_c?: number | null;
      interruptions?: string[];
    };
  } | null;
  stale: boolean;
  errors: string[];
};

export type ChartInstance = {
  chart_instance_id: string;
  recipe_id: string;
  name: string;
  target_session_ids: string[];
  enabled: boolean;
  parameters: Record<string, unknown>;
  parameter_hash: string;
  schema_version: number;
  preset_id?: string | null;
  order: number;
  generation_state: "not_generated" | "generated" | "failed" | "stale";
  artifact_id?: string | null;
  image_path?: string | null;
  metadata_path?: string | null;
  stale: boolean;
  observations_stale: boolean;
  errors: string[];
};

export type ParameterDiagnostics = {
  status: "valid" | "invalid";
  recipe_id: string;
  schema_version: number;
  parameters: Record<string, unknown>;
  errors: Array<{ field: string; message: string }>;
  warnings: Array<{ field: string; message: string }>;
  active_filter_summary: string[];
  exclusion_counts: Record<string, number>;
  effective_configuration: Record<string, unknown>;
  coverage_bounds: Record<string, unknown>;
  style_sources: Record<string, unknown>;
  analytical_basis: Record<string, unknown>;
  analytical_results: Record<string, unknown>;
};

export type TrackMapPoint = {
  distance_m: number;
  x: number;
  y: number;
  display_x: number;
  display_y: number;
};

export type TrackMapMarker = {
  distance_m: number;
  display_x: number;
  display_y: number;
};

export type TrackMapSegment = {
  start_distance_m: number;
  end_distance_m: number;
  source: string;
  start_marker: TrackMapMarker;
  end_marker: TrackMapMarker;
  corner?: Record<string, unknown> | null;
};

export type TrackMapCorner = {
  label: string;
  number: number;
  letter?: string | null;
  distance_m?: number | null;
  display_x?: number | null;
  display_y?: number | null;
  source_x: number;
  source_y: number;
  source_distance_m?: number | null;
  projection_status: "fastf1_distance" | "nearest_geometry" | "unavailable";
  projection_error?: number | null;
};

export type TrackMapPayload = {
  status: "available" | "unavailable" | "invalid";
  recipe_id: string;
  session_id?: string | null;
  selected_drivers: string[];
  source_driver?: string | null;
  source_lap?: number | null;
  geometry_metadata: {
    algorithm_version?: number;
    aggregation_method?: string;
    contributing_driver_count?: number;
    contributing_lap_count?: number;
    original_closure_gap?: number;
    closure_adjusted?: boolean;
  };
  points: TrackMapPoint[];
  corners: TrackMapCorner[];
  segment?: TrackMapSegment | null;
  bounds: Record<string, unknown>;
  point_count: number;
  original_sample_count: number;
  max_points: number;
  downsampled: boolean;
  diagnostics: Array<{ field: string; message: string }>;
};

export type PlaybackMode = "time" | "lap";

export type PlaybackModeAvailability = {
  available: boolean;
  minimum?: number | null;
  maximum?: number | null;
  default?: number | null;
  reason?: string | null;
};

export type LeaderLapMarker = {
  lap_number: number;
  session_time_seconds: number;
  leader_driver: string;
};

export type PlaybackCursor = {
  mode: PlaybackMode;
  session_time_seconds: number;
  leader_lap_number?: number | null;
  leader_driver?: string | null;
  lap_offset_seconds?: number | null;
};

export type PlaybackMarker = {
  driver: string;
  status: "active" | "stale" | "missing";
  reason?: string | null;
  distance_m?: number | null;
  display_x?: number | null;
  display_y?: number | null;
  color?: string | null;
  source_lap?: number | null;
  source_sample_count: number;
  interpolation_method: "exact" | "linear" | "nearest" | "missing";
  interpolation_status: "exact" | "interpolated" | "stale" | "missing";
  sample_gap_seconds?: number | null;
  context: {
    lap_number?: number | null;
    lap_time_seconds?: number | null;
    position?: number | null;
    compound?: string | null;
    stint?: number | null;
    tyre_age_laps?: number | null;
    last_lap_time_seconds?: number | null;
    best_lap_time_seconds?: number | null;
    last_sector_times_seconds: Array<number | null>;
    best_sector_times_seconds: Array<number | null>;
    mini_sector_states: Array<"fastest" | "faster" | "slower" | "unavailable">;
    mini_sector_groups: Array<0 | 1 | 2 | 3>;
    timing_app_source?: string | null;
    track_status?: string | null;
    pit_state: "pit_in" | "pit_out" | "pit_in_out" | "none";
    gap_to_leader_seconds?: number | null;
    interval_to_ahead_seconds?: number | null;
    gap_to_leader_laps?: number | null;
    interval_to_ahead_laps?: number | null;
    gap_source?: string | null;
    gap_inferred: boolean;
    timing_status: "fresh" | "stale" | "missing";
    timing_sample_age_seconds?: number | null;
    timing_position?: number | null;
  };
};

export type PlaybackFrame = {
  mode: PlaybackMode;
  cursor_value: number;
  cursor: PlaybackCursor;
  lap_number?: number | null;
  session_time_seconds: number;
  markers: PlaybackMarker[];
  context: Record<string, unknown>;
};

export type PlaybackPayload = {
  status: "available" | "unavailable" | "invalid";
  session_id?: string | null;
  mode: PlaybackMode;
  default_mode: PlaybackMode;
  available_modes: Record<string, PlaybackModeAvailability>;
  selected_drivers: string[];
  points: TrackMapPoint[];
  leader_lap_markers: LeaderLapMarker[];
  frames: PlaybackFrame[];
  bounds: Record<string, unknown>;
  metadata: Record<string, unknown>;
  diagnostics: Array<{ field: string; message: string }>;
};

export type ParameterPreset = {
  preset_id: string;
  recipe_id: string;
  schema_version: number;
  display_name: string;
  scope: "analysis" | "global";
  parameters: Record<string, unknown>;
  created_at: string;
  updated_at: string;
  notes?: string | null;
};

export type WeekendSynthesis = {
  schema_version: number;
  policy_id: string;
  policy_version: number;
  weekend_id: string;
  event: { season: number; event_id: string; event_name: string; format: "standard" | "sprint" | "ambiguous" };
  inventory: Array<{
    session_id: string;
    session_kind: "fp1" | "fp2" | "fp3" | "qualifying" | "race";
    session_time: string;
    package_id: string;
    source_status: "included" | "unavailable" | "cancelled" | "omitted";
    inclusion_reason: string;
    source_fingerprint: string;
  }>;
  claims: Array<{
    claim_id: string;
    text: string;
    subject: string;
    predicate: string;
    temporal_scope: string;
    measurement_category: "measured" | "derived" | "descriptive" | "estimated";
    quality: string;
    limitations: string[];
    source_claim_ids: string[];
    source_session_ids: string[];
    source_result_ids: string[];
    source_chart_asset_ids: string[];
    section: "practice_to_grid" | "race_outcome";
  }>;
  summary_claim_ids: string[];
  expectations: Array<{ comparison_id: string; expectation_id: string; outcome_claim_id: string; state: "aligned" | "partially_aligned" | "not_aligned" | "not_comparable" }>;
  figures: Array<{ figure_id: string; source_session_id: string; source_chart_asset_id: string; section: "practice_to_grid" | "race_outcome"; caption: string; alt_text: string }>;
  editorial: { headline: string; standfirst: string; lede: string; conclusion: string; author: string; source_result_ids: string[]; reviewed: boolean };
  section_order: string[];
  limitations: string[];
  conflicts: string[];
  evidence_fingerprint: string;
  package_hash: string;
  readiness: { ready: boolean; blockers: string[]; checks: Record<string, boolean>; next_action: string };
};

export type AnalysisWorkspace = {
  analysis_id: string;
  name: string;
  root_path: string;
  schema_version: number;
  created_at: string;
  updated_at: string;
  sessions: AnalysisSession[];
  charts: ChartInstance[];
  presets: ParameterPreset[];
  review_stale: boolean;
  report_target_session_id?: string | null;
  report_content?: {
    evidence_fingerprint: string;
    plan: ReportPlan;
    results: Array<Record<string, unknown> & { result_type: string; result_id: string; chart_evidence?: ReportEvidence[] }>;
    assessments: ReportAssessment[];
    findings: ReportClaim[];
    conclusions: ReportClaim[];
    publication_plan?: PublicationPlan | null;
    publication_editorial: PublicationEditorial;
    publication_readiness: PublicationReadiness;
  } | null;
  report_reviews: ReportReviewEntry[];
  report_freshness: {
    evidence: { status: "current" | "stale" | "missing"; input_fingerprint?: string | null };
    review: { status: "current" | "stale" | "missing"; input_fingerprint?: string | null };
    selection: { status: "current" | "stale" | "missing"; input_fingerprint?: string | null };
    editorial: { status: "current" | "stale" | "missing"; input_fingerprint?: string | null };
    publication: { status: "current" | "stale" | "missing"; input_fingerprint?: string | null };
    draft: { status: "current" | "stale" | "missing"; input_fingerprint?: string | null };
    export: { status: "current" | "stale" | "missing"; input_fingerprint?: string | null };
  };
  report_package_path?: string | null;
  exported_package_path?: string | null;
  weekend_synthesis?: WeekendSynthesis | null;
  weekend_package_path?: string | null;
  errors: string[];
};

export type AnalysisRecipe = PluginRecipe & {
  template_id: string;
  description?: string | null;
  source_type: "built_in" | "plugin";
  source_label: string;
  supported_session_count: { minimum: number; maximum: number };
  parameter_schema_version: number;
  availability_status: "available" | "unavailable" | "error";
  diagnostics: string[];
  source: string;
  parameter_schema: RecipeParameterSchema;
  supported_session_types?: string[];
  preview_image?: string | null;
  preview_image_path?: string | null;
  preview_asset?: string | null;
  icon?: string | null;
  category?: string | null;
};

export type EventCatalogSession = {
  name: string;
  short_name?: string | null;
  date?: string | null;
  session_type?: string | null;
  starts_at?: string | null;
};

export type EventCatalogEvent = {
  season: number;
  event?: string;
  event_name?: string | null;
  official_name?: string | null;
  country?: string | null;
  country_code?: string | null;
  location?: string | null;
  round_number?: number | null;
  event_format?: string | null;
  date?: string | null;
  event_date?: string | null;
  sessions: Array<string | EventCatalogSession>;
};

export type EventCatalog = {
  season: number;
  events: EventCatalogEvent[];
};

export type AnalysisView = {
  analysis: AnalysisWorkspace;
  recipe_schemas: RecipeParameterSchema[];
  recipes: AnalysisRecipe[];
  global_presets: ParameterPreset[];
};

export type InvestigationStage =
  | "question"
  | "explore"
  | "compare"
  | "explain"
  | "scope"
  | "findings"
  | "story"
  | "preview"
  | "export";

export type InvestigationSummary = {
  investigation_id: string;
  title: string;
  lifecycle: "draft" | "active" | "completed" | "archived";
  current_question_revision_id: string | null;
  current_question_text: string | null;
  updated_at: string;
  record_revision: number;
  record_fingerprint: string;
  integrity_status: "valid" | "conflict" | "unsupported";
  hypothesis_count: number;
  annotation_count: number;
  active_authority_reference_count: number;
};

export type InvestigationPage = {
  items: InvestigationSummary[];
  next_cursor: string | null;
  focused_investigation_id: string | null;
  index_revision: number;
  index_fingerprint: string;
};

export type InvestigationMutationResult = {
  investigation_id: string;
  record_revision: number;
  record_fingerprint: string;
  index_revision: number;
  index_fingerprint: string;
  next_safe_action: "inspect" | "refresh" | "restore" | "review_integrity";
};

export type InvestigationIntegrityIssue = {
  code:
    | "orphan_record"
    | "missing_record"
    | "record_revision_mismatch"
    | "record_fingerprint_mismatch"
    | "record_path_mismatch"
    | "ownership_mismatch"
    | "unsupported_version"
    | "broken_reference";
  investigation_id: string | null;
  relative_path: string | null;
  detail: string;
};

export type InvestigationIntegrityReport = {
  status: "valid" | "conflict" | "unsupported";
  index_revision: number;
  index_fingerprint: string;
  issues: InvestigationIntegrityIssue[];
};

export type InvestigationRepairPreview = {
  repair_id: string;
  action: "adopt_orphan" | "refresh_index_entry" | "remove_missing_entry";
  investigation_id: string;
  relative_path: string;
  expected_index_revision: number;
  expected_index_fingerprint: string;
  candidate_record_revision: number | null;
  candidate_record_fingerprint: string | null;
  preview_fingerprint: string;
};

export type QuestionSelectionProvenance = {
  origin: "analyst" | "catalogue_default" | "deterministic_derivation";
  confirmed_by: string | null;
  confirmed_at: string | null;
  rule_id: string | null;
  rule_version: string | null;
  source_fingerprints: string[];
};

export type QuestionStatementView = {
  statement_id: string;
  text: string;
  provenance: QuestionSelectionProvenance;
};

export type QuestionContentView = {
  schema_version: 1;
  question_text: string;
  requested_answer_mode: "factual" | "descriptive" | "evaluative";
  intended_use: string;
  catalogue_template_id: string | null;
  catalogue_template_version: string | null;
  sessions: Array<{
    session_id: string;
    event_year: number;
    event_name: string;
    session_name: string;
    competitive_session_type: string;
    provenance: QuestionSelectionProvenance;
  }>;
  focal_subjects: Array<{
    subject_id: string;
    subject_kind: "driver" | "team" | "compound" | "session" | "other";
    provenance: QuestionSelectionProvenance;
  }>;
  comparison_subjects: Array<{
    subject_id: string;
    subject_kind: "driver" | "team" | "compound" | "session" | "other";
    provenance: QuestionSelectionProvenance;
  }>;
  intervals: Array<{
    interval_id: string;
    kind: "lap_range" | "distance_range" | "time_range" | "stint" | "session_phase" | "custom";
    start: string | number | null;
    end: string | number | null;
    unit: string | null;
    label: string | null;
    provenance: QuestionSelectionProvenance;
  }>;
  assumptions: QuestionStatementView[];
  known_unknowns: QuestionStatementView[];
  exclusions: QuestionStatementView[];
  constraints: QuestionStatementView[];
};

export type QuestionRevisionView = {
  question_revision_id: string;
  revision_number: number;
  parent_question_revision_id: string | null;
  author: { kind: "human" | "service"; actor_id: string };
  created_at: string;
  revision_reason: string;
  question_fingerprint: string;
  content: QuestionContentView;
};

export type QuestionTemplateView = {
  template_id: string;
  template_version: number;
  order: number;
  display_name: string;
  question_text: string;
  supported_session_types: string[];
  required_goals: CatalogueGoalView[];
  optional_goals: CatalogueGoalView[];
  parameters: CatalogueParameterView[];
  target_shape: {
    allowed_claim_kinds: CatalogueClaimKind[];
    answer_fields: string[];
    measurement_categories: Array<"measured" | "derived" | "descriptive">;
    sign_convention: string | null;
    unit_conventions: string[];
  };
  limitations: string[];
  safe_answer_boundary: string;
};

export type CatalogueClaimKind = "factual" | "descriptive" | "comparative" | "causal" | "intent" | "counterfactual" | "prediction";

export type CatalogueGoalView = {
  result_type: string;
  result_schema_version: number;
  optional: boolean;
  condition: string | null;
};

export type CatalogueParameterView = {
  name: string;
  value_type: "string" | "integer" | "string_list";
  origin: "analyst_selection" | "catalogue_default" | "deterministic_derivation";
  default_class: "none" | "analytical_choice";
  default_value: string | number | string[] | null;
  confirmation_required: boolean;
  derivation_rule_id: string | null;
  derivation_rule_version: number | null;
  minimum: number | null;
  maximum: number | null;
  label: string;
};

export type CatalogueProposalView = {
  state: "ready" | "needs_input" | "unavailable" | "not_identifiable";
  template_id: string;
  template_version: number;
  required_goals: CatalogueGoalView[];
  optional_goals: CatalogueGoalView[];
  proposed_parameters: Array<{ name: string; value: string | number | string[]; confirmed: boolean; confirmation_id: string | null }>;
  diagnostics: string[];
  limitations: string[];
};

export type CapabilityParameterView = {
  name: string;
  value_type: "string" | "integer" | "number" | "boolean" | "string_list";
  unit: string | null;
  minimum: number | null;
  maximum: number | null;
  allowed_values: Array<string | number | boolean | null>;
  default_class: "none" | "safe_technical" | "analytical_choice";
  default_value: string | number | boolean | string[] | null;
};

export type CapabilityView = {
  capability_id: string;
  capability_version: number;
  source: "built_in" | "extension";
  built_in_default: boolean;
  result_type: string;
  result_schema_version: number;
  supported_session_types: string[];
  parameters: CapabilityParameterView[];
  limitations: string[];
  display_name: string | null;
  description: string | null;
  ui_order: number | null;
};

export type CapabilityPageView = {
  items: CapabilityView[];
  next_cursor: string | null;
  registry_fingerprint: string;
};

export type WorkbenchActionPermission = {
  action: string;
  allowed: boolean;
  reason: string | null;
};

export type AnalystNoteTargetView = {
  target_kind: "investigation" | "question_revision" | "hypothesis" | "scope_selection" | "authority_reference";
  target_id: string;
  label: string;
  status: string;
  question_revision_id: string | null;
};

export type AnalystNoteRevisionView = {
  annotation_revision_id: string;
  revision_number: number;
  parent_annotation_revision_id: string | null;
  author: { kind: "human" | "system"; actor_id: string };
  created_at: string;
  revision_reason: string;
  text: string;
};

export type AnalystNoteView = {
  annotation: {
    annotation_id: string;
    lifecycle: "active" | "archived";
    target_kind: AnalystNoteTargetView["target_kind"];
    target_id: string;
    current_revision_id: string;
    revisions: AnalystNoteRevisionView[];
  };
  current_revision: AnalystNoteRevisionView;
  target: AnalystNoteTargetView;
};

export type AnalystNotePanelView = {
  investigation: InvestigationSummary;
  focused: boolean;
  mode: "desktop_authoring" | "bounded_review";
  targets: AnalystNoteTargetView[];
  target_total: number;
  next_target_cursor: string | null;
  notes: AnalystNoteView[];
  note_total: number;
  next_note_cursor: string | null;
  permissions: WorkbenchActionPermission[];
};

export type QuestionStageView = {
  investigation: InvestigationSummary;
  focused: boolean;
  mode: "desktop_authoring" | "bounded_review";
  current_question: QuestionRevisionView | null;
  question_history: QuestionRevisionView[];
  question_history_total: number;
  next_cursor: string | null;
  templates: QuestionTemplateView[];
  permissions: WorkbenchActionPermission[];
};

export type ExplorePlanView = {
  plan: {
    plan_id: string;
    plan_fingerprint: string;
    question_revision_id: string;
    registry_fingerprint: string;
    planner_policy_id: string;
    planner_policy_version: number;
    planner_limits: Record<string, number>;
    outcome: "ready" | "degraded" | "needs_input" | "unavailable" | "not_identifiable";
    executable: boolean;
    planning_request: {
      goals: Array<{
        goal_id: string;
        result_type: string;
        result_schema_version: number;
        session_id: string;
        origin: "analyst_selection" | "catalogue_mapping";
        pinned_capability_id: string | null;
        pinned_capability_version: number | null;
      }>;
      parameter_inputs: Array<{
        goal_id: string;
        name: string;
        value: string | number | boolean | string[] | null;
        unit: string | null;
        origin: string;
      }>;
      snapshots: Array<{
        session_id: string;
        snapshot_id: string | null;
        dataset_hash: string | null;
        coverage: Record<string, number | boolean>;
        quality: Record<string, string | number | boolean | null>;
      }>;
    };
    nodes: Array<{
      task_id: string;
      goal_ids: string[];
      capability_id: string;
      result_type: string;
      measurement_category: "measured" | "derived" | "descriptive";
      dependency_task_ids: string[];
      feasibility: { state: "feasible" | "degraded" | "needs_input" | "unavailable" | "not_identifiable" };
      parameters: Array<{
        name: string;
        value: string | number | boolean | string[] | null;
        unit: string | null;
        origin: "analyst_selection" | "confirmed_catalogue" | "deterministic_derivation" | "safe_technical_default";
      }>;
      limitations: string[];
      resource_expectation: "small" | "medium" | "large";
    }>;
    diagnostics: Array<{
      state: string;
      reason_code: string;
      affected_path: string;
      detail: string;
      limitation: string | null;
      recovery_input: string | null;
    }>;
    diagnostic_total: number;
    diagnostics_truncated: boolean;
  };
  authority_reference: {
    authority_reference_id: string;
    attachment_state: "active" | "detached";
    attached_at: string;
    detached_at: string | null;
  } | null;
  currency: {
    status: "current" | "outdated";
    mismatch_reasons: string[];
    current_plan_id: string | null;
  };
  historical_replay_reasons: string[];
};

export type ExplorePlanningDraftRequest = {
  goals: Array<{
    goal_id: string;
    result_type: string;
    result_schema_version: number;
    session_id: string;
    origin: "analyst_selection" | "catalogue_mapping";
    claim_class?: string | null;
    catalogue_template_id?: string | null;
    catalogue_template_version?: string | null;
    catalogue_confirmed?: boolean;
    catalogue_confirmation_id?: string | null;
    pinned_capability_id?: string | null;
    pinned_capability_version?: number | null;
  }>;
  parameter_inputs?: Array<{
    goal_id: string;
    name: string;
    value: string | number | boolean | string[] | null;
    unit?: string | null;
    origin: "analyst_selection" | "confirmed_catalogue";
    confirmed: true;
    confirmation_id: string;
  }>;
};

export type ExploreRunView = {
  run: {
    run_id: string;
    question_revision_id: string;
    plan_id: string;
    plan_fingerprint: string;
    mode: "normal" | "historical_replay";
    historical_replay: {
      confirmed_by: string;
      confirmed_at: string;
      reason: string;
      outdated_reasons: string[];
    } | null;
    force_recompute: boolean;
    lifecycle: "queued" | "running" | "cancelling" | "succeeded" | "partially_succeeded" | "failed" | "cancelled";
    retry_of_run_id: string | null;
    retry_reason: string | null;
    cancellation: {
      requested_by: string;
      requested_at: string;
      reason: string;
    } | null;
    created_at: string;
    updated_at: string;
    record_revision: number;
    retained_goal_result_ids: string[];
    terminal_fingerprint: string | null;
  };
  authority_reference: {
    authority_reference_id: string;
    attachment_state: "active" | "detached";
    attached_at: string;
    detached_at: string | null;
  } | null;
  currency: "current" | "outdated";
  outdated_reasons: string[];
  progress: {
    total: number;
    current_task_id: string | null;
    pending: number;
    completed: number;
    reused: number;
    failed: number;
    blocked: number;
    cancelled: number;
    retained_results: number;
  };
};

export type InvestigationCleanupPreview = {
  preview_id: string;
  unreferenced_reuse_keys: string[];
  total_unreferenced: number;
  truncated: boolean;
  preview_fingerprint: string;
};

export type ExploreStageView = {
  investigation: InvestigationSummary;
  focused: boolean;
  mode: "desktop_authoring" | "bounded_review";
  current_question: QuestionRevisionView | null;
  plans: ExplorePlanView[];
  plan_total: number;
  next_plan_cursor: string | null;
  runs: ExploreRunView[];
  run_total: number;
  next_run_cursor: string | null;
  permissions: WorkbenchActionPermission[];
};

export type CompareResultView = {
  task_id: string;
  task_index: number;
  capability_id: string;
  capability_version: number;
  result_type: string;
  result_schema_version: number;
  measurement_category: "measured" | "derived" | "descriptive";
  task_state: string;
  result_id: string | null;
  result_fingerprint: string | null;
  envelope: {
    reuse_key: string;
    analysis_provider_id: string;
    analysis_provider_version: number;
    method_id: string;
    method_version: number;
    policy_id: string;
    policy_version: number;
    session_id: string;
    snapshot_id: string;
    dataset_hash: string;
    parameters: Array<{
      name: string;
      value: string | number | boolean | string[] | null;
      unit: string | null;
      origin: string;
    }>;
    result_id: string;
    result_fingerprint: string;
    result: {
      result_id: string;
      result_type: string;
      result_schema_version: number;
      target_session_id: string;
      result_fingerprint: string;
      analytical_status: string;
      value_category: string | null;
      measurement_category: "measured" | "derived" | "descriptive" | "estimated";
      subjects: string[];
      boundaries: Record<string, unknown>;
      provenance: Record<string, unknown>;
      coverage: Record<string, unknown>;
      quality: Record<string, unknown>;
      payload: Record<string, unknown>;
      analytical_basis: Record<string, unknown>;
      warnings: string[];
      limitations: string[];
      chart_evidence: Array<{
        chart_instance_id: string;
        artifact_id: string | null;
        title: string | null;
        image_path: string | null;
        metadata_path: string | null;
      }>;
    };
  } | null;
  limitations: string[];
  failure_code: string | null;
  blocked_by_task_ids: string[];
  load_error: string | null;
};

export type CompareStageView = {
  investigation: InvestigationSummary;
  focused: boolean;
  mode: "desktop_authoring" | "bounded_review";
  current_question: QuestionRevisionView | null;
  run_options: Array<{
    run_id: string;
    plan_id: string;
    lifecycle: string;
    currency: "current" | "outdated";
    attached: boolean;
    created_at: string;
  }>;
  selected_run_id: string | null;
  selected_run_kind: "current" | "historical" | null;
  selected_run: ExploreRunView | null;
  selected_plan: ExplorePlanView["plan"] | null;
  goal_groups: Array<{
    goal: ExplorePlanView["plan"]["planning_request"]["goals"][number];
    goal_index: number;
    results: CompareResultView[];
  }>;
  evidence: {
    expected_item_count: number;
    normalized_item_count: number;
    normalized_source_ids: string[];
    missing_source_ids: string[];
    complete: boolean;
    review_available: boolean;
  };
  permissions: WorkbenchActionPermission[];
};

export type EvidenceComparisonBasisView = {
  session_ids: string[];
  subject_ids: string[];
  comparator_ids: string[];
  interval_ids: string[];
  method_basis: string;
  direction: "same" | "opposite" | "not_applicable";
};

export type EvidenceItemView = {
  evidence_item_id: string;
  question_revision_id: string;
  item_kind: "analytical_result" | "availability_record" | "operational_record";
  availability: "available" | "partial" | "unavailable" | "not_identifiable" | "operationally_missing";
  source: {
    source_type: string;
    source_id: string;
    source_fingerprint: string;
    source_schema_version: number;
    source_status: string;
    source_reason_codes: string[];
    relative_path: string;
  };
  comparison_basis: EvidenceComparisonBasisView;
  measurement_category: "measured" | "derived" | "descriptive" | "not_applicable";
  limitations: string[];
  item_fingerprint: string;
};

export type EvaluationTargetView = {
  target_id: string;
  question_revision_id: string;
  hypothesis_id: string;
  hypothesis_revision_id: string;
  claim_kind: string;
  comparison_basis: EvidenceComparisonBasisView;
  expected_observations: Array<Record<string, unknown>>;
  alternative_hypothesis_revision_ids: string[];
  assumptions: string[];
  known_unknowns: string[];
  conditions: string[];
  target_fingerprint: string;
};

export type EvaluationDisposition =
  | "unresolved"
  | "supported"
  | "conditionally_supported"
  | "weakened"
  | "contradicted"
  | "confounded"
  | "unavailable"
  | "not_identifiable";

export type EvidenceRelationshipView = {
  relationship_id: string;
  relationship_revision_id: string;
  parent_relationship_revision_id: string | null;
  revision_number: number;
  evidence_item_id: string;
  target_id: string;
  role: "supports" | "challenges" | "contradicts" | "contextualizes" | "confounds" | "insufficient";
  materiality: "material" | "supplementary";
  origin: "deterministic_rule" | "analyst";
  analyst_rationale: string | null;
  comparison_basis: EvidenceComparisonBasisView;
  compatibility: { compatible: boolean; reason_codes: string[] };
  limitations: string[];
  reason_codes: string[];
  review_status: "proposed" | "accepted" | "rejected" | "retired";
  review: { reviewer_id: string; reviewed_at: string; reason_codes: string[]; rationale: string } | null;
  dependency_fingerprint: string;
  revision_fingerprint: string;
};

export type ExplainRelationshipView = {
  relationship: EvidenceRelationshipView;
  evidence_item: EvidenceItemView;
  target: EvaluationTargetView;
  hypothesis_id: string;
  current: boolean;
  freshness: "current" | "outdated" | "missing" | "invalid";
};

export type ExplainStageView = {
  investigation: InvestigationSummary;
  focused: boolean;
  mode: "desktop_authoring" | "bounded_review";
  current_question: QuestionRevisionView | null;
  graph: {
    available: boolean;
    question_revision_id: string | null;
    question_fingerprint: string | null;
    record_revision: number | null;
    graph_fingerprint: string | null;
    readiness: "needs_review" | "ready_for_scope" | "stale";
    integrity_status: "valid" | "orphaned_children" | "missing_children" | "unsupported";
    integrity_diagnostics: string[];
    total_record_count: number;
    candidate_count: number;
  };
  hypotheses: Array<{
    hypothesis: {
      hypothesis_id: string;
      lifecycle: "active" | "retired";
      current_revision_id: string;
      revisions: Array<{
        hypothesis_revision_id: string;
        revision_number: number;
        created_at: string;
        revision_reason: string;
        text: string;
        linked_question_revision_ids: string[];
      }>;
    };
    current_revision: {
      hypothesis_revision_id: string;
      revision_number: number;
      created_at: string;
      revision_reason: string;
      text: string;
      linked_question_revision_ids: string[];
    };
    target: EvaluationTargetView | null;
    target_current: boolean;
    candidate_set: {
      target_id: string;
      entries: Array<{ evidence_item_id: string; relationship_revision_id: string | null; materiality: "material" | "supplementary"; accounting_status: string; reason_codes: string[] }>;
      candidate_set_fingerprint: string;
    } | null;
    evaluation: {
      evaluation_id: string;
      target_id: string;
      disposition: EvaluationDisposition;
      reviewed_at: string;
      reason_codes: string[];
      rationale: string;
      accepted_relationship_revision_ids: string[];
      considered_material_relationship_revision_ids: string[];
      unresolved_supplementary_relationship_revision_ids: string[];
      conditions: string[];
      limitations: string[];
    } | null;
    evaluation_freshness: "current" | "outdated" | "missing" | "invalid" | null;
    evaluation_options: Array<{
      disposition: EvaluationDisposition;
      eligible: boolean;
      structural_blockers: string[];
    }>;
    readiness: "needs_review" | "ready_for_scope" | "stale";
  }>;
  hypothesis_total: number;
  next_hypothesis_cursor: string | null;
  evidence_rows: Array<{
    evidence_item: EvidenceItemView;
    freshness: "current" | "outdated" | "missing" | "invalid";
    relationships: ExplainRelationshipView[];
  }>;
  evidence_total: number;
  next_evidence_cursor: string | null;
  relationship_history: ExplainRelationshipView[];
  relationship_total: number;
  next_relationship_cursor: string | null;
  gaps: Array<{
    gap: {
      gap_id: string;
      target_id: string;
      evaluation_id: string;
      relationship_revision_ids: string[];
      kind: "missing_measurement" | "insufficient_coverage" | "scope_mismatch" | "unresolved_confounder" | "alternative_not_discriminated" | "not_identifiable";
      reason_codes: string[];
      stop_state: "awaiting_human" | "resolved" | "no_registered_capability" | "not_identifiable" | "analyst_stopped" | "proposal_limit_reached";
      stopped_by: string | null;
      stopped_at: string | null;
      stop_rationale: string | null;
      dependency_fingerprint: string;
      gap_fingerprint: string;
    };
    evaluation: ExplainStageView["hypotheses"][number]["evaluation"];
    evaluation_freshness: "current" | "outdated" | "missing" | "invalid";
    current: boolean;
    active: boolean;
  }>;
  gap_total: number;
  active_gap_count: number;
  active_gap_counts_by_evaluation: Record<string, number>;
  next_gap_cursor: string | null;
  proposal_sets: Array<{
    proposal_set: {
      proposal_set_id: string;
      gap_id: string;
      evaluation_id: string;
      proposals: Array<{
        proposal_id: string;
        gap_id: string;
        affected_alternative_hypothesis_revision_ids: string[];
        goal_id: string;
        result_type: string;
        result_schema_version: number;
        capability_id: string;
        capability_version: number;
        session_id: string;
        required_inputs: string[];
        expected_observations: string[];
        directional_bearing: string[];
        resource_expectation: "small" | "medium" | "large";
        limitations: string[];
        proposal_rule_id: string;
        proposal_rule_version: number;
        proposal_fingerprint: string;
      }>;
      eligible_total: number;
      truncated: boolean;
      policy_id: "gap-policy-v1";
      policy_version: 1;
      generated_at: string;
      accepted: Array<{
        proposal_id: string;
        accepted_by: string;
        accepted_at: string;
        rationale: string;
        planning_request_fingerprint: string;
      }>;
      proposal_set_fingerprint: string;
    };
    current: boolean;
  }>;
  proposal_set_total: number;
  next_proposal_set_cursor: string | null;
  gap_policy: {
    policy_id: "gap-policy-v1";
    policy_version: 1;
    maximum_active_gaps: 5;
    maximum_proposals_per_gap: 3;
    maximum_proposals_per_evaluation: 8;
  };
  permissions: WorkbenchActionPermission[];
};

export type EvidenceScopeSelectionView = {
  evidence_item_id: string;
  relationship_revision_id: string;
  evaluation_id: string | null;
  inclusion_role: "candidate_finding" | "context" | "limitation";
  retained_conditions: string[];
  retained_limitations: string[];
};

export type ScopeStageView = {
  investigation: InvestigationSummary;
  focused: boolean;
  mode: "desktop_authoring" | "bounded_review";
  current_question: QuestionRevisionView | null;
  graph: {
    available: boolean;
    question_revision_id: string | null;
    record_revision: number | null;
    graph_fingerprint: string | null;
    readiness: "needs_review" | "ready_for_scope" | "stale";
    integrity_status: "valid" | "orphaned_children" | "missing_children" | "unsupported";
    integrity_diagnostics: string[];
    current_scope_revision_id: string | null;
  };
  candidates: Array<{
    candidate_id: string;
    evidence_item: EvidenceItemView;
    item_freshness: "current" | "outdated" | "missing" | "invalid";
    relationship: EvidenceRelationshipView | null;
    relationship_current: boolean;
    relationship_freshness: "current" | "outdated" | "missing" | "invalid" | null;
    target: EvaluationTargetView | null;
    hypothesis_id: string | null;
    target_readiness: "needs_review" | "ready_for_scope" | "stale" | null;
    evaluation: ExplainStageView["hypotheses"][number]["evaluation"];
    evaluation_freshness: "current" | "outdated" | "missing" | "invalid" | null;
    eligible: boolean;
    ineligibility_reasons: string[];
  }>;
  candidate_total: number;
  eligible_candidate_count: number;
  next_candidate_cursor: string | null;
  history: Array<{
    scope: {
      scope_revision_id: string;
      analysis_id: string;
      investigation_id: string;
      question_revision_id: string;
      selections: EvidenceScopeSelectionView[];
      confirmed_by: string;
      confirmed_at: string;
      rationale: string;
      acknowledged_omitted_relationship_revision_ids: string[];
      dependency_fingerprint: string;
      scope_fingerprint: string;
    };
    current: boolean;
    freshness: "current" | "outdated" | "missing" | "invalid";
  }>;
  history_total: number;
  next_history_cursor: string | null;
  inclusion_roles: Array<"candidate_finding" | "context" | "limitation">;
  permissions: WorkbenchActionPermission[];
};

export type ScopeConfirmationView = {
  confirmation: {
    investigation_id: string;
    question_revision_id: string;
    selections: EvidenceScopeSelectionView[];
    omitted_adverse_relationship_revision_ids: string[];
    dependency_fingerprint: string;
    eligible: boolean;
    ineligibility_reasons: string[];
  };
  selected_candidates: ScopeStageView["candidates"];
  omitted_adverse_candidates: ScopeStageView["candidates"];
};

export type GapPlanningRequest = {
  analysis_id: string;
  investigation_id: string;
  question_revision_id: string;
  question_fingerprint: string;
  goals: ExplorePlanningDraftRequest["goals"];
};

export type ProjectConfigForm = {
  schema_version: 1;
  project_id: string;
  output_dir: string;
  session: {
    season: number;
    event: string;
    session: string;
  };
  driver_selection: {
    drivers: string[];
  };
  data_cache: {
    directory: string;
    mode: "cache-or-fetch" | "cache-only";
    fixture_path: string | null;
  };
  recipes: {
    recipe_id: string;
    enabled: boolean;
    title: string | null;
  }[];
  theme: {
    name: string;
    figure_width: number;
    figure_height: number;
    dpi: number;
    background_color: string;
    foreground_color: string;
    grid: boolean;
  };
  exports: {
    formats: ("png" | "json")[];
  };
  plugins: {
    enabled: boolean;
    local_paths: string[];
    entry_points_enabled: boolean;
  };
};
