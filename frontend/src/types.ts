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
