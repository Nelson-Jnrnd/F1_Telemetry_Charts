"""FastAPI application for local package preview."""

from __future__ import annotations

import json
import mimetypes
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from f1_telemetry_charts.analysis.observations import (
    Observation,
    ObservationReviewEntry,
    ReviewStatus,
)
from f1_telemetry_charts.analysis.investigations import (
    AnalystNotePanelView,
    Actor,
    AuthorityReference,
    IntegrityReport,
    InvestigationCollectionPage,
    InvestigationConflictError,
    InvestigationError,
    InvestigationIndex,
    InvestigationNotFoundError,
    InvestigationPage,
    InvestigationSummary,
    MutationResult,
    MutationToken,
    AnalysisPlan,
    CapabilityPage,
    PlanCurrency,
    PlanningIntegrityError,
    PlanningRequest,
    CatalogueInspection,
    CatalogueProposal,
    CatalogueSelectionRequest,
    QuestionTemplateDescriptor,
    built_in_question_catalogue,
    QuestionContent,
    RepairPreview,
    CleanupPreview,
    ExecutionAdmissionError,
    HistoricalReplayConfirmation,
    InvestigationRun,
    RunPage,
    ResultCurrency,
    CandidateSet,
    CompareStageView,
    CompatibilityOutcome,
    EvidenceComparisonBasis,
    EvidenceGap,
    EvidencePage,
    EvidenceRelationshipRevision,
    EvidenceScopeRevision,
    EvidenceScopeSelection,
    ExplainStageView,
    ExpectedObservationPredicate,
    GapProposalSet,
    GraphInspection,
    HypothesisEvaluationRevision,
    HypothesisEvaluationTarget,
    InvestigationEvidenceGraph,
    ExploreStageView,
    ExplorePlanningDraftRequest,
    QuestionStageView,
    ScopeStageView,
    ScopeConfirmationView,
    bounded_review_allows,
    workbench_mutation_action,
)
from f1_telemetry_charts.analysis.investigations.serialization import opaque_id
from f1_telemetry_charts.analysis.findings import (
    PublicationEditorial,
    PublicationPlan,
    ReportPlan,
)
from f1_telemetry_charts.analysis.report import apply_observation_review, render_markdown_draft
from f1_telemetry_charts.analysis.weekend import (
    WeekendClaimCandidate,
    WeekendEditorial,
    WeekendExpectation,
    WeekendSourceSession,
)
from f1_telemetry_charts.analysis.orchestrator import run_analysis
from f1_telemetry_charts.analysis.workspace import (
    AnalysisService,
    AnalysisView,
    ParameterDiagnosticsView,
    PlaybackPayload,
    PresetScope,
    TrackMapPayload,
    list_recipe_metadata_payloads,
)
from f1_telemetry_charts.config.loader import load_config
from f1_telemetry_charts.config.models import DataCacheConfig, ProjectConfig, SessionConfig
from f1_telemetry_charts.config.validation import (
    ConfigValidationError,
    ValidationIssue,
    validate_config,
)
from f1_telemetry_charts.data import (
    DataGatewayError,
    EventCatalog,
    FastF1EventCatalog,
    SeasonEventSchedule,
)
from f1_telemetry_charts.preview.reader import (
    PackagePreviewError,
    PackageView,
    read_package_view,
    resolve_package_asset,
)
from f1_telemetry_charts.plugins import PluginDiscoveryConfig, PluginManager, PluginStatus


class ReviewUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    review_status: ReviewStatus
    edited_text: str | None = None


class PluginValidationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool = True
    local_paths: list[Path] = Field(default_factory=list)
    entry_points_enabled: bool = False


class ConfigPathRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    path: Path


class ConfigDraftRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    config: dict


class ConfigSaveRequest(ConfigDraftRequest):
    path: Path


class ConfigValidationResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: str
    config: dict | None = None
    issues: list[dict[str, str]] = Field(default_factory=list)


class AnalysisPathRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    path: Path


class AnalysisCreateRequest(AnalysisPathRequest):
    name: str = "Untitled Analysis"


class AnalysisDirectoryPickRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    initial_path: Path | None = None


class AnalysisDirectoryPickResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["selected", "cancelled", "unavailable"]
    path: str | None = None
    message: str | None = None


class AnalysisSessionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = None
    session: SessionConfig
    drivers: list[str] = Field(min_length=1)
    data_cache: DataCacheConfig = Field(default_factory=DataCacheConfig)
    load: bool = True


class AnalysisChartRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    recipe_id: str | None = None
    template_id: str | None = None
    target_session_ids: list[str] = Field(min_length=1)
    name: str | None = None
    parameters: dict = Field(default_factory=dict)
    preset_id: str | None = None


class AnalysisChartUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = None
    target_session_ids: list[str] | None = None
    parameters: dict | None = None
    preset_id: str | None = None


class ChartGenerationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    chart_ids: list[str] | None = None


class ReportReviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    review_status: Literal["pending", "accepted", "edited", "rejected"]
    evidence_fingerprint: str = Field(min_length=1)
    edited_text: str | None = None


class ReportPlanRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    evidence_fingerprint: str = Field(min_length=1)
    plan: ReportPlan


class PublicationUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    evidence_fingerprint: str = Field(min_length=1)
    plan: PublicationPlan
    editorial: PublicationEditorial


class WeekendComposeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sources: list[WeekendSourceSession] = Field(min_length=3, max_length=5)
    candidates: list[WeekendClaimCandidate] = Field(min_length=1)
    expectations: list[WeekendExpectation] = Field(default_factory=list)
    editorial: WeekendEditorial = Field(default_factory=WeekendEditorial)
    expected_evidence_fingerprint: str | None = None


class AnalysisChartDiagnosticsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    recipe_id: str | None = None
    template_id: str | None = None
    target_session_ids: list[str] = Field(min_length=1)
    parameters: dict = Field(default_factory=dict)


class AnalysisTrackMapRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    recipe_id: str | None = None
    template_id: str | None = None
    target_session_ids: list[str] = Field(min_length=1)
    parameters: dict = Field(default_factory=dict)
    max_points: int = Field(default=500, ge=2, le=1200)


class AnalysisPlaybackRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    session_id: str = Field(min_length=1)
    mode: Literal["time", "lap"] = "lap"
    cursor: float | None = None
    start_lap: int | None = Field(default=None, ge=1)
    end_lap: int | None = Field(default=None, ge=1)
    selected_drivers: list[str] | None = None
    max_frames: int = Field(default=12, ge=1, le=60)
    max_markers: int = Field(default=30, ge=1, le=60)
    max_points: int = Field(default=500, ge=2, le=1200)
    maximum_sample_gap_seconds: float = Field(default=5.0, ge=0, le=300)
    maximum_timing_sample_age_seconds: float = Field(default=10.0, ge=0, le=300)


class PresetSaveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    recipe_id: str | None = None
    template_id: str | None = None
    display_name: str
    parameters: dict = Field(default_factory=dict)
    scope: PresetScope = "analysis"
    notes: str | None = None
    replace_existing: bool = False


class PresetUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: str | None = None
    parameters: dict | None = None
    replace_existing: bool = False


class InvestigationCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=200)
    actor_id: str = Field(min_length=1, max_length=200)
    expected_index_revision: int = Field(ge=0)
    expected_index_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    question: QuestionContent | None = None
    question_reason: str = Field(default="Initial question", min_length=1, max_length=2000)


class InvestigationMutationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    actor_id: str = Field(min_length=1, max_length=200)
    token: MutationToken
    reason: str = Field(min_length=1, max_length=2000)


class InvestigationQuestionRequest(InvestigationMutationRequest):
    content: QuestionContent
    parent_question_revision_id: str | None = None


class InvestigationQuestionSelectRequest(InvestigationMutationRequest):
    source_question_revision_id: str


class InvestigationHypothesisRequest(InvestigationMutationRequest):
    text: str
    linked_question_revision_ids: tuple[str, ...] = Field(min_length=1)


class InvestigationAnnotationRequest(InvestigationMutationRequest):
    target_kind: Literal[
        "investigation",
        "question_revision",
        "hypothesis",
        "scope_selection",
        "authority_reference",
    ]
    target_id: str
    text: str


class InvestigationAnnotationRevisionRequest(InvestigationMutationRequest):
    text: str


class InvestigationReferenceRequest(InvestigationMutationRequest):
    authority_kind: Literal["plan", "run", "evidence", "promotion"]
    record_id: str
    governing_version: str
    semantic_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    question_revision_id: str
    relative_path: str | None = None


class InvestigationRepairRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    preview: RepairPreview
    confirmed: bool = False


class InvestigationRunStartRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mode: Literal["normal", "historical_replay"] = "normal"
    historical_replay: HistoricalReplayConfirmation | None = None
    force_recompute: bool = False
    request_token: str | None = Field(default=None, min_length=1, max_length=200)


class InvestigationRunCancelRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    actor_id: str = Field(min_length=1, max_length=200)
    reason: str = Field(min_length=1, max_length=2000)


class InvestigationRunRetryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(min_length=1, max_length=2000)


class InvestigationCleanupConfirmRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    preview: CleanupPreview
    reuse_keys: tuple[str, ...]


class EvidenceGraphCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question_revision_id: str = Field(pattern=r"^qrev_[0-9a-f]{32}$")


class EvidenceRefreshRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    comparison_bases: dict[str, EvidenceComparisonBasis] = Field(default_factory=dict)


class EvaluationTargetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question_revision_id: str = Field(pattern=r"^qrev_[0-9a-f]{32}$")
    hypothesis_id: str = Field(pattern=r"^hyp_[0-9a-f]{32}$")
    hypothesis_revision_id: str = Field(pattern=r"^hrev_[0-9a-f]{32}$")
    claim_kind: Literal[
        "factual", "descriptive", "comparative", "causal", "intent", "counterfactual", "prediction"
    ]
    comparison_basis: EvidenceComparisonBasis
    expected_observations: tuple[ExpectedObservationPredicate, ...] = ()
    alternative_hypothesis_revision_ids: tuple[str, ...] = ()
    assumptions: tuple[str, ...] = ()
    known_unknowns: tuple[str, ...] = ()
    conditions: tuple[str, ...] = ()
    actor_id: str = Field(min_length=1, max_length=200)


class ManualRelationshipRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    evidence_item_id: str = Field(pattern=r"^evi-[0-9a-f]{64}$")
    target_id: str = Field(pattern=r"^target-[0-9a-f]{64}$")
    role: Literal[
        "supports", "challenges", "contradicts", "contextualizes", "confounds", "insufficient"
    ]
    materiality: Literal["material", "supplementary"]
    reason_codes: tuple[str, ...] = Field(min_length=1)
    rationale: str = Field(min_length=1, max_length=2000)
    actor_id: str = Field(min_length=1, max_length=200)
    compatibility: CompatibilityOutcome | None = None
    validator_rule_id: str | None = Field(default=None, min_length=1, max_length=200)
    validator_rule_version: int | None = Field(default=None, ge=1)
    expected_graph_revision: int = Field(ge=1)
    expected_graph_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")


class RelationshipReviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal["accepted", "rejected", "retired"]
    reason_codes: tuple[str, ...] = Field(min_length=1)
    rationale: str = Field(min_length=1, max_length=2000)
    actor_id: str = Field(min_length=1, max_length=200)
    expected_graph_revision: int = Field(ge=1)
    expected_graph_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")


class HypothesisEvaluationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    target_id: str = Field(pattern=r"^target-[0-9a-f]{64}$")
    disposition: Literal[
        "unresolved", "supported", "conditionally_supported", "weakened",
        "contradicted", "confounded", "unavailable", "not_identifiable"
    ]
    reason_codes: tuple[str, ...] = Field(min_length=1)
    rationale: str = Field(min_length=1, max_length=2000)
    conditions: tuple[str, ...] = ()
    limitations: tuple[str, ...] = ()
    actor_id: str = Field(min_length=1, max_length=200)
    expected_graph_revision: int = Field(ge=1)
    expected_graph_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")


class EvidenceScopeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    selections: tuple[EvidenceScopeSelection, ...] = Field(min_length=1)
    rationale: str = Field(min_length=1, max_length=2000)
    actor_id: str = Field(min_length=1, max_length=200)
    acknowledged_omitted_relationship_revision_ids: tuple[str, ...] = ()
    expected_graph_revision: int = Field(ge=1)
    expected_graph_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")


class EvidenceScopePreviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    selections: tuple[EvidenceScopeSelection, ...] = Field(min_length=1)


class EvidenceGapRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    evaluation_id: str = Field(pattern=r"^eval-[0-9a-f]{64}$")
    kind: Literal[
        "missing_measurement", "insufficient_coverage", "scope_mismatch",
        "unresolved_confounder", "alternative_not_discriminated", "not_identifiable"
    ]
    reason_codes: tuple[str, ...] = Field(min_length=1)
    relationship_revision_ids: tuple[str, ...] = ()


class EvidenceGapStopRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    stop_state: Literal["resolved", "analyst_stopped"]
    rationale: str = Field(min_length=1, max_length=2000)
    actor_id: str = Field(min_length=1, max_length=200)
    expected_graph_revision: int = Field(ge=1)
    expected_graph_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")


class GapProposalAcceptanceRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    actor_id: str = Field(min_length=1, max_length=200)
    rationale: str = Field(min_length=1, max_length=2000)
    expected_graph_revision: int = Field(ge=1)
    expected_graph_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")


def create_app(
    initial_package: Path | None = None,
    *,
    event_catalog: EventCatalog | None = None,
) -> FastAPI:
    mimetypes.add_type("image/webp", ".webp")
    app = FastAPI(title="F1 Telemetry Charts Local UI")
    state = {
        "package_path": initial_package.resolve() if initial_package else None,
        "analysis_path": None,
        "history": [],
    }
    if initial_package is not None:
        _remember_history(state["history"], initial_package.resolve(), "opened")
    catalog = event_catalog or FastF1EventCatalog()

    @app.middleware("http")
    async def enforce_bounded_review_mode(request: Request, call_next):
        mode = request.headers.get("X-Workbench-Mode")
        if mode is not None and mode not in {"desktop_authoring", "bounded_review"}:
            return JSONResponse(
                status_code=422,
                content={"detail": "Unsupported Workbench mode."},
            )
        action = workbench_mutation_action(request.method, request.url.path)
        if (
            mode == "bounded_review"
            and action is not None
            and not bounded_review_allows(action)
        ):
            return JSONResponse(
                status_code=403,
                content={
                    "detail": "This action requires the desktop Workbench.",
                    "code": "unsupported_mode",
                    "action": action,
                    "next_safe_action": "desktop_action",
                },
            )
        return await call_next(request)

    @app.exception_handler(InvestigationError)
    async def investigation_error_handler(_request, exc: InvestigationError) -> JSONResponse:
        if isinstance(exc, InvestigationNotFoundError):
            status_code = 404
        elif isinstance(exc, InvestigationConflictError):
            status_code = 409
        else:
            status_code = 422
        payload = {"detail": str(exc)}
        if isinstance(exc, InvestigationConflictError):
            payload.update(
                {
                    "current_revision": exc.current_revision,
                    "current_fingerprint": exc.current_fingerprint,
                    "next_safe_action": exc.next_safe_action,
                }
            )
        return JSONResponse(status_code=status_code, content=payload)

    @app.exception_handler(PlanningIntegrityError)
    async def planning_integrity_error_handler(
        _request, exc: PlanningIntegrityError
    ) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": str(exc)})

    @app.exception_handler(ExecutionAdmissionError)
    async def execution_admission_error_handler(
        _request, exc: ExecutionAdmissionError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={
                "detail": str(exc),
                "diagnostics": [item.model_dump(mode="json") for item in exc.diagnostics],
            },
        )

    static_dir = Path(__file__).with_name("static")
    if static_dir.exists():
        app.mount("/static", StaticFiles(directory=static_dir), name="static")
        assets_dir = static_dir / "assets"
        if assets_dir.exists():
            app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")
        tyres_dir = static_dir / "tyres"
        if tyres_dir.exists():
            app.mount("/tyres", StaticFiles(directory=tyres_dir), name="tyres")
        portraits_dir = static_dir / "portraits"
        if portraits_dir.exists():
            app.mount(
                "/portraits",
                StaticFiles(directory=portraits_dir),
                name="portraits",
            )
        template_previews_dir = static_dir / "template-previews"
        if template_previews_dir.exists():
            app.mount(
                "/template-previews",
                StaticFiles(directory=template_previews_dir),
                name="template-previews",
            )

    @app.get("/", response_class=HTMLResponse)
    def index() -> str:
        index_path = static_dir / "index.html"
        if index_path.exists():
            return index_path.read_text(encoding="utf-8")
        return "<!doctype html><title>F1 Telemetry Charts</title><div id=\"root\"></div>"

    @app.get("/api/package", response_model=PackageView)
    def get_package() -> PackageView:
        package_path = state["package_path"]
        if package_path is None:
            raise HTTPException(status_code=404, detail="No package is currently open.")
        try:
            return read_package_view(package_path)
        except PackagePreviewError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/package/open", response_model=PackageView)
    def open_package(request: dict[str, str]) -> PackageView:
        raw_path = request.get("path")
        if not raw_path:
            raise HTTPException(status_code=422, detail="Package path is required.")
        try:
            view = read_package_view(raw_path)
        except PackagePreviewError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        state["package_path"] = Path(view.package_path)
        _remember_history(state["history"], Path(view.package_path), "opened")
        return view

    @app.get("/api/package/assets/{asset_path:path}")
    def get_asset(asset_path: str) -> FileResponse:
        package_path = state["package_path"]
        if package_path is None:
            raise HTTPException(status_code=404, detail="No package is currently open.")
        try:
            path = resolve_package_asset(package_path, asset_path)
        except PackagePreviewError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if not path.exists() or not path.is_file():
            raise HTTPException(status_code=404, detail="Package asset not found.")
        return FileResponse(path)

    @app.put("/api/package/observations/{observation_id}/review", response_model=PackageView)
    def update_review(observation_id: str, request: ReviewUpdateRequest) -> PackageView:
        package_path = _require_package_path(state["package_path"])
        view = read_package_view(package_path)
        if view.manifest is None or view.manifest.observations_path is None:
            raise HTTPException(status_code=400, detail="Package observations are unavailable.")

        observations_path = resolve_package_asset(package_path, view.manifest.observations_path)
        observations = _read_observations(observations_path)
        observations = apply_observation_review(
            observations,
            observation_id=observation_id,
            review_status=request.review_status,
            edited_text=request.edited_text,
        )
        _write_observations(observations_path, observations)
        if view.manifest.review_path is not None:
            review_path = resolve_package_asset(package_path, view.manifest.review_path)
            _write_review(review_path, observations)
        return read_package_view(package_path)

    @app.post("/api/package/draft/regenerate", response_model=PackageView)
    def regenerate_draft() -> PackageView:
        package_path = _require_package_path(state["package_path"])
        view = read_package_view(package_path)
        if view.manifest is None:
            raise HTTPException(status_code=400, detail="Package manifest is unavailable.")
        if view.manifest.observations_path is None or view.manifest.markdown_path is None:
            raise HTTPException(status_code=400, detail="Package draft inputs are unavailable.")

        observations_path = resolve_package_asset(package_path, view.manifest.observations_path)
        draft_path = resolve_package_asset(package_path, view.manifest.markdown_path)
        observations = _read_observations(observations_path)
        draft_path.write_text(
            render_markdown_draft(view.manifest, observations),
            encoding="utf-8",
        )
        return read_package_view(package_path)

    @app.get("/healthz")
    def healthz() -> Response:
        return Response(status_code=204)

    @app.post("/api/plugins/validate", response_model=list[PluginStatus])
    def validate_plugins(request: PluginValidationRequest) -> list[PluginStatus]:
        manager = PluginManager(
            PluginDiscoveryConfig(
                enabled=request.enabled,
                local_paths=request.local_paths,
                entry_points_enabled=request.entry_points_enabled,
            )
        )
        return manager.discover()

    @app.post("/api/config/load", response_model=ConfigValidationResponse)
    def load_config_endpoint(request: ConfigPathRequest) -> ConfigValidationResponse:
        try:
            config = load_config(request.path)
        except ConfigValidationError as exc:
            return _invalid_config_response(exc.issues)
        return ConfigValidationResponse(
            status="valid",
            config=config.model_dump(mode="json"),
        )

    @app.post("/api/config/validate", response_model=ConfigValidationResponse)
    def validate_config_endpoint(request: ConfigDraftRequest) -> ConfigValidationResponse:
        try:
            config = validate_config(request.config)
        except ConfigValidationError as exc:
            return _invalid_config_response(exc.issues)
        return ConfigValidationResponse(
            status="valid",
            config=config.model_dump(mode="json"),
        )

    @app.post("/api/config/save", response_model=ConfigValidationResponse)
    def save_config_endpoint(request: ConfigSaveRequest) -> ConfigValidationResponse:
        try:
            config = validate_config(request.config)
        except ConfigValidationError as exc:
            return _invalid_config_response(exc.issues)
        _write_config_file(request.path, config)
        return ConfigValidationResponse(
            status="saved",
            config=config.model_dump(mode="json"),
        )

    @app.post("/api/config/run")
    def run_config_endpoint(request: ConfigDraftRequest) -> dict:
        try:
            config = validate_config(request.config)
        except ConfigValidationError as exc:
            return _invalid_config_response(exc.issues).model_dump(mode="json")
        result = run_analysis(config)
        state["package_path"] = result.output_dir.resolve()
        _remember_history(state["history"], result.output_dir.resolve(), "generated")
        return {
            "status": result.status,
            "output_dir": str(result.output_dir),
            "manifest_path": str(result.manifest_path),
            "package": read_package_view(result.output_dir).model_dump(mode="json"),
        }

    @app.get("/api/analysis", response_model=AnalysisView)
    def get_analysis() -> AnalysisView:
        service = _require_analysis_service(state["analysis_path"])
        return service.view()

    @app.get("/api/analysis/investigations", response_model=InvestigationPage)
    def list_investigations(
        include_archived: bool = False,
        cursor: str | None = None,
        limit: int = Query(default=50, ge=1, le=200),
    ) -> InvestigationPage:
        return _require_analysis_service(state["analysis_path"]).investigations().list(
            include_archived=include_archived,
            cursor=cursor,
            limit=limit,
        )

    @app.get(
        "/api/analysis/investigations/{investigation_id}/stages/question",
        response_model=QuestionStageView,
    )
    def get_question_stage(
        investigation_id: str,
        mode: Literal["desktop_authoring", "bounded_review"] = Query(
            default="desktop_authoring"
        ),
        cursor: str | None = None,
        limit: int = Query(default=50, ge=1, le=200),
    ) -> QuestionStageView:
        return _require_analysis_service(
            state["analysis_path"]
        ).workbench().question_stage(
            investigation_id,
            mode=mode,
            cursor=cursor,
            limit=limit,
        )

    @app.get(
        "/api/analysis/investigations/{investigation_id}/stages/analyst-notes",
        response_model=AnalystNotePanelView,
    )
    def get_analyst_notes(
        investigation_id: str,
        mode: Literal["desktop_authoring", "bounded_review"] = Query(
            default="desktop_authoring"
        ),
        target_cursor: str | None = None,
        target_limit: int = Query(default=100, ge=1, le=200),
        note_cursor: str | None = None,
        note_limit: int = Query(default=50, ge=1, le=200),
    ) -> AnalystNotePanelView:
        return _require_analysis_service(
            state["analysis_path"]
        ).workbench().analyst_notes(
            investigation_id,
            mode=mode,
            target_cursor=target_cursor,
            target_limit=target_limit,
            note_cursor=note_cursor,
            note_limit=note_limit,
        )

    @app.get(
        "/api/analysis/investigations/{investigation_id}/stages/explore",
        response_model=ExploreStageView,
    )
    def get_explore_stage(
        investigation_id: str,
        mode: Literal["desktop_authoring", "bounded_review"] = Query(
            default="desktop_authoring"
        ),
        plan_cursor: str | None = None,
        plan_limit: int = Query(default=10, ge=1, le=200),
        run_cursor: str | None = None,
        run_limit: int = Query(default=10, ge=1, le=100),
    ) -> ExploreStageView:
        return _require_analysis_service(
            state["analysis_path"]
        ).workbench().explore_stage(
            investigation_id,
            mode=mode,
            plan_cursor=plan_cursor,
            plan_limit=plan_limit,
            run_cursor=run_cursor,
            run_limit=run_limit,
        )

    @app.get(
        "/api/analysis/investigations/{investigation_id}/stages/compare",
        response_model=CompareStageView,
    )
    def get_compare_stage(
        investigation_id: str,
        mode: Literal["desktop_authoring", "bounded_review"] = Query(
            default="desktop_authoring"
        ),
        run_id: str | None = None,
    ) -> CompareStageView:
        return _require_analysis_service(
            state["analysis_path"]
        ).workbench().compare_stage(
            investigation_id,
            mode=mode,
            run_id=run_id,
        )

    @app.get(
        "/api/analysis/investigations/{investigation_id}/stages/explain",
        response_model=ExplainStageView,
    )
    def get_explain_stage(
        investigation_id: str,
        mode: Literal["desktop_authoring", "bounded_review"] = Query(
            default="desktop_authoring"
        ),
        hypothesis_cursor: str | None = None,
        hypothesis_limit: int = Query(default=25, ge=1, le=100),
        evidence_cursor: str | None = None,
        evidence_limit: int = Query(default=25, ge=1, le=100),
        relationship_cursor: str | None = None,
        relationship_limit: int = Query(default=50, ge=1, le=100),
        gap_cursor: str | None = None,
        gap_limit: int = Query(default=25, ge=1, le=100),
        proposal_set_cursor: str | None = None,
        proposal_set_limit: int = Query(default=25, ge=1, le=100),
    ) -> ExplainStageView:
        return _require_analysis_service(
            state["analysis_path"]
        ).workbench().explain_stage(
            investigation_id,
            mode=mode,
            hypothesis_cursor=hypothesis_cursor,
            hypothesis_limit=hypothesis_limit,
            evidence_cursor=evidence_cursor,
            evidence_limit=evidence_limit,
            relationship_cursor=relationship_cursor,
            relationship_limit=relationship_limit,
            gap_cursor=gap_cursor,
            gap_limit=gap_limit,
            proposal_set_cursor=proposal_set_cursor,
            proposal_set_limit=proposal_set_limit,
        )

    @app.get(
        "/api/analysis/investigations/{investigation_id}/stages/scope",
        response_model=ScopeStageView,
    )
    def get_scope_stage(
        investigation_id: str,
        mode: Literal["desktop_authoring", "bounded_review"] = Query(
            default="desktop_authoring"
        ),
        candidate_cursor: str | None = None,
        candidate_limit: int = Query(default=25, ge=1, le=200),
        history_cursor: str | None = None,
        history_limit: int = Query(default=25, ge=1, le=100),
    ) -> ScopeStageView:
        return _require_analysis_service(
            state["analysis_path"]
        ).workbench().scope_stage(
            investigation_id,
            mode=mode,
            candidate_cursor=candidate_cursor,
            candidate_limit=candidate_limit,
            history_cursor=history_cursor,
            history_limit=history_limit,
        )

    @app.post(
        "/api/analysis/investigations/{investigation_id}/stages/scope/confirmation",
        response_model=ScopeConfirmationView,
    )
    def preview_scope_confirmation(
        investigation_id: str, request: EvidenceScopePreviewRequest
    ) -> ScopeConfirmationView:
        return _require_analysis_service(
            state["analysis_path"]
        ).workbench().scope_confirmation(investigation_id, request.selections)

    @app.post(
        "/api/analysis/investigations/{investigation_id}/planning/preflight",
        response_model=AnalysisPlan,
    )
    def preflight_current_investigation_question(
        investigation_id: str,
        request: ExplorePlanningDraftRequest,
    ) -> AnalysisPlan:
        return _require_analysis_service(
            state["analysis_path"]
        ).workbench().preflight_current_question(investigation_id, request)

    @app.get("/api/analysis/capabilities", response_model=CapabilityPage)
    def inspect_analytical_capabilities(
        cursor: str | None = None,
        limit: int = Query(default=50, ge=1, le=200),
    ) -> CapabilityPage:
        return _require_analysis_service(state["analysis_path"]).planning().inspect_capabilities(
            cursor=cursor, limit=limit
        )

    @app.get("/api/analysis/question-catalogue", response_model=CatalogueInspection)
    def inspect_question_catalogue() -> CatalogueInspection:
        """Inspect the complete bounded built-in catalogue without creating state."""
        return built_in_question_catalogue().inspect()

    @app.get(
        "/api/analysis/question-catalogue/{template_id}",
        response_model=QuestionTemplateDescriptor,
    )
    def inspect_question_template(
        template_id: str,
        template_version: int = Query(default=1, ge=1),
    ) -> QuestionTemplateDescriptor:
        try:
            return built_in_question_catalogue().get(template_id, template_version)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post(
        "/api/analysis/question-catalogue/proposals",
        response_model=CatalogueProposal,
    )
    def propose_question_template(request: CatalogueSelectionRequest) -> CatalogueProposal:
        """Validate a selection proposal without creating or executing any record."""
        return built_in_question_catalogue().propose(request)

    @app.post("/api/analysis/planning/preflight", response_model=AnalysisPlan)
    def preflight_analysis_plan(request: PlanningRequest) -> AnalysisPlan:
        return _require_analysis_service(state["analysis_path"]).planning().preflight(request)

    @app.post("/api/analysis/plans", response_model=AnalysisPlan)
    def create_analysis_plan(request: PlanningRequest) -> AnalysisPlan:
        return (
            _require_analysis_service(state["analysis_path"])
            .planning()
            .create_or_retrieve(request)
        )

    @app.get(
        "/api/analysis/investigations/{investigation_id}/plans/{plan_id}",
        response_model=AnalysisPlan,
    )
    def retrieve_analysis_plan(investigation_id: str, plan_id: str) -> AnalysisPlan:
        return (
            _require_analysis_service(state["analysis_path"])
            .planning()
            .retrieve(investigation_id, plan_id)
        )

    @app.post(
        "/api/analysis/investigations/{investigation_id}/plans/{plan_id}/currency",
        response_model=PlanCurrency,
    )
    def compare_analysis_plan_currency(
        investigation_id: str, plan_id: str, request: PlanningRequest
    ) -> PlanCurrency:
        service = _require_analysis_service(state["analysis_path"]).planning()
        plan = service.retrieve(investigation_id, plan_id)
        return service.currency(plan, request)

    @app.post(
        "/api/analysis/investigations/{investigation_id}/plans/{plan_id}/attach",
        response_model=MutationResult,
    )
    def attach_analysis_plan(
        investigation_id: str,
        plan_id: str,
        request: InvestigationMutationRequest,
    ) -> MutationResult:
        return (
            _require_analysis_service(state["analysis_path"])
            .planning()
            .attach(
                investigation_id,
                plan_id,
                actor=_human_actor(request.actor_id),
                token=request.token,
                reason=request.reason,
            )
        )

    @app.post(
        "/api/analysis/investigations/{investigation_id}/plans/{plan_id}/runs",
        response_model=InvestigationRun,
    )
    def start_investigation_run(
        investigation_id: str,
        plan_id: str,
        request: InvestigationRunStartRequest,
    ) -> InvestigationRun:
        return _require_analysis_service(state["analysis_path"]).execution().start(
            investigation_id,
            plan_id,
            mode=request.mode,
            historical_replay=request.historical_replay,
            force_recompute=request.force_recompute,
            request_token=request.request_token,
        )

    @app.get(
        "/api/analysis/investigations/{investigation_id}/runs",
        response_model=RunPage,
    )
    def list_investigation_runs(
        investigation_id: str,
        cursor: str | None = None,
        limit: int = Query(default=50, ge=1, le=100),
    ) -> RunPage:
        return _require_analysis_service(state["analysis_path"]).execution().list(
            investigation_id, cursor=cursor, limit=limit
        )

    @app.get(
        "/api/analysis/investigations/{investigation_id}/runs/{run_id}",
        response_model=InvestigationRun,
    )
    def inspect_investigation_run(
        investigation_id: str, run_id: str
    ) -> InvestigationRun:
        return _require_analysis_service(state["analysis_path"]).execution().inspect(
            investigation_id, run_id
        )

    @app.get(
        "/api/analysis/investigations/{investigation_id}/plans/{plan_id}/tasks/{task_id}/results/{reuse_key}/currency",
        response_model=ResultCurrency,
    )
    def inspect_investigation_result_currency(
        investigation_id: str,
        plan_id: str,
        task_id: str,
        reuse_key: str,
    ) -> ResultCurrency:
        analysis_service = _require_analysis_service(state["analysis_path"])
        plan = analysis_service.planning().retrieve(investigation_id, plan_id)
        node = next((item for item in plan.nodes if item.task_id == task_id), None)
        if node is None:
            raise InvestigationNotFoundError("Plan task does not exist")
        return analysis_service.execution().result_currency_for_key(node, reuse_key)

    @app.post(
        "/api/analysis/investigations/{investigation_id}/runs/{run_id}/continue",
        response_model=InvestigationRun,
    )
    def continue_investigation_run(
        investigation_id: str, run_id: str
    ) -> InvestigationRun:
        return _require_analysis_service(state["analysis_path"]).execution().continue_run(
            investigation_id, run_id
        )

    @app.post(
        "/api/analysis/investigations/{investigation_id}/runs/{run_id}/cancel",
        response_model=InvestigationRun,
    )
    def cancel_investigation_run(
        investigation_id: str,
        run_id: str,
        request: InvestigationRunCancelRequest,
    ) -> InvestigationRun:
        return _require_analysis_service(state["analysis_path"]).execution().cancel(
            investigation_id,
            run_id,
            requested_by=request.actor_id,
            reason=request.reason,
        )

    @app.post(
        "/api/analysis/investigations/{investigation_id}/runs/{run_id}/retry",
        response_model=InvestigationRun,
    )
    def retry_investigation_run(
        investigation_id: str,
        run_id: str,
        request: InvestigationRunRetryRequest,
    ) -> InvestigationRun:
        return _require_analysis_service(state["analysis_path"]).execution().retry(
            investigation_id, run_id, reason=request.reason
        )

    @app.post(
        "/api/analysis/investigations/{investigation_id}/runs/{run_id}/recover",
        response_model=InvestigationRun,
    )
    def recover_investigation_run(
        investigation_id: str, run_id: str
    ) -> InvestigationRun:
        return _require_analysis_service(state["analysis_path"]).execution().recover(
            investigation_id, run_id
        )

    @app.post(
        "/api/analysis/investigations/{investigation_id}/runs/{run_id}/attach",
        response_model=MutationResult,
    )
    def attach_investigation_run(
        investigation_id: str,
        run_id: str,
        request: InvestigationMutationRequest,
    ) -> MutationResult:
        return _require_analysis_service(state["analysis_path"]).execution().attach(
            investigation_id,
            run_id,
            actor=_human_actor(request.actor_id),
            token=request.token,
            reason=request.reason,
        )

    @app.get("/api/analysis/investigation-results/cleanup", response_model=CleanupPreview)
    def preview_investigation_result_cleanup(
        limit: int = Query(default=100, ge=1, le=100),
    ) -> CleanupPreview:
        return _require_analysis_service(state["analysis_path"]).execution().cleanup_preview(
            limit=limit
        )

    @app.post("/api/analysis/investigation-results/cleanup")
    def confirm_investigation_result_cleanup(
        request: InvestigationCleanupConfirmRequest,
    ) -> dict[str, int]:
        deleted = _require_analysis_service(state["analysis_path"]).execution().confirm_cleanup(
            request.preview, request.reuse_keys
        )
        return {"deleted": deleted}

    @app.post(
        "/api/analysis/investigations/{investigation_id}/evidence/graph",
        response_model=InvestigationEvidenceGraph,
    )
    def create_evidence_graph(
        investigation_id: str, request: EvidenceGraphCreateRequest
    ) -> InvestigationEvidenceGraph:
        return _require_analysis_service(state["analysis_path"]).evidence().create_graph(
            investigation_id, request.question_revision_id
        )

    @app.get(
        "/api/analysis/investigations/{investigation_id}/evidence",
        response_model=GraphInspection,
    )
    def inspect_evidence_graph(investigation_id: str) -> GraphInspection:
        return _require_analysis_service(state["analysis_path"]).evidence().inspect(
            investigation_id
        )

    @app.get(
        "/api/analysis/investigations/{investigation_id}/evidence/records",
        response_model=EvidencePage,
    )
    def inspect_evidence_records(
        investigation_id: str,
        record_kind: Literal[
            "item", "target", "relationship", "evaluation", "scope", "gap", "proposal_set"
        ] | None = None,
        cursor: str | None = None,
        limit: int = Query(default=50, ge=1, le=100),
    ) -> EvidencePage:
        return _require_analysis_service(state["analysis_path"]).evidence().page(
            investigation_id, record_kind=record_kind, cursor=cursor, limit=limit
        )

    @app.post(
        "/api/analysis/investigations/{investigation_id}/evidence/refresh",
        response_model=GraphInspection,
    )
    def refresh_evidence_graph(
        investigation_id: str, request: EvidenceRefreshRequest
    ) -> GraphInspection:
        service = _require_analysis_service(state["analysis_path"]).evidence()
        graph = service.refresh_attached_runs(investigation_id, request.comparison_bases)
        for target_id in graph.current_target_ids:
            service.refresh_candidates(investigation_id, target_id)
        return service.inspect(investigation_id)

    @app.post(
        "/api/analysis/investigations/{investigation_id}/evidence/targets",
        response_model=HypothesisEvaluationTarget,
    )
    def confirm_evaluation_target(
        investigation_id: str, request: EvaluationTargetRequest
    ) -> HypothesisEvaluationTarget:
        return _require_analysis_service(state["analysis_path"]).evidence().confirm_target(
            investigation_id,
            request.question_revision_id,
            request.hypothesis_id,
            request.hypothesis_revision_id,
            claim_kind=request.claim_kind,
            comparison_basis=request.comparison_basis,
            expected_observations=request.expected_observations,
            alternative_hypothesis_revision_ids=request.alternative_hypothesis_revision_ids,
            assumptions=request.assumptions,
            known_unknowns=request.known_unknowns,
            conditions=request.conditions,
            actor=_human_actor(request.actor_id),
        )

    @app.post(
        "/api/analysis/investigations/{investigation_id}/evidence/relationships/manual",
        response_model=EvidenceRelationshipRevision,
    )
    def propose_manual_evidence_relationship(
        investigation_id: str, request: ManualRelationshipRequest
    ) -> EvidenceRelationshipRevision:
        return (
            _require_analysis_service(state["analysis_path"])
            .evidence()
            .propose_manual_relationship(
                investigation_id,
                request.evidence_item_id,
                request.target_id,
                role=request.role,
                materiality=request.materiality,
                reason_codes=request.reason_codes,
                rationale=request.rationale,
                actor=_human_actor(request.actor_id),
                compatibility=request.compatibility,
                validator_rule_id=request.validator_rule_id,
                validator_rule_version=request.validator_rule_version,
                expected_graph_revision=request.expected_graph_revision,
                expected_graph_fingerprint=request.expected_graph_fingerprint,
            )
        )

    @app.post(
        "/api/analysis/investigations/{investigation_id}/evidence/targets/{target_id}/candidates/refresh",
        response_model=CandidateSet,
    )
    def refresh_evidence_candidates(
        investigation_id: str, target_id: str
    ) -> CandidateSet:
        return _require_analysis_service(state["analysis_path"]).evidence().refresh_candidates(
            investigation_id, target_id
        )

    @app.post(
        "/api/analysis/investigations/{investigation_id}/evidence/relationships/{relationship_revision_id}/review",
        response_model=EvidenceRelationshipRevision,
    )
    def review_evidence_relationship(
        investigation_id: str,
        relationship_revision_id: str,
        request: RelationshipReviewRequest,
    ) -> EvidenceRelationshipRevision:
        return _require_analysis_service(state["analysis_path"]).evidence().review_relationship(
            investigation_id,
            relationship_revision_id,
            decision=request.decision,
            reason_codes=request.reason_codes,
            rationale=request.rationale,
            actor=_human_actor(request.actor_id),
            expected_graph_revision=request.expected_graph_revision,
            expected_graph_fingerprint=request.expected_graph_fingerprint,
        )

    @app.post(
        "/api/analysis/investigations/{investigation_id}/evidence/evaluations",
        response_model=HypothesisEvaluationRevision,
    )
    def review_hypothesis_evaluation(
        investigation_id: str, request: HypothesisEvaluationRequest
    ) -> HypothesisEvaluationRevision:
        return _require_analysis_service(state["analysis_path"]).evidence().evaluate(
            investigation_id,
            request.target_id,
            disposition=request.disposition,
            reason_codes=request.reason_codes,
            rationale=request.rationale,
            conditions=request.conditions,
            limitations=request.limitations,
            actor=_human_actor(request.actor_id),
            expected_graph_revision=request.expected_graph_revision,
            expected_graph_fingerprint=request.expected_graph_fingerprint,
        )

    @app.post(
        "/api/analysis/investigations/{investigation_id}/evidence/scopes",
        response_model=EvidenceScopeRevision,
    )
    def create_evidence_scope(
        investigation_id: str, request: EvidenceScopeRequest
    ) -> EvidenceScopeRevision:
        return _require_analysis_service(state["analysis_path"]).evidence().create_scope(
            investigation_id,
            request.selections,
            rationale=request.rationale,
            actor=_human_actor(request.actor_id),
            expected_graph_revision=request.expected_graph_revision,
            expected_graph_fingerprint=request.expected_graph_fingerprint,
            acknowledged_omitted_relationship_revision_ids=(
                request.acknowledged_omitted_relationship_revision_ids
            ),
        )

    @app.post(
        "/api/analysis/investigations/{investigation_id}/evidence/gaps",
        response_model=EvidenceGap,
    )
    def create_evidence_gap(
        investigation_id: str, request: EvidenceGapRequest
    ) -> EvidenceGap:
        return _require_analysis_service(state["analysis_path"]).evidence().create_gap(
            investigation_id,
            request.evaluation_id,
            kind=request.kind,
            reason_codes=request.reason_codes,
            relationship_revision_ids=request.relationship_revision_ids,
        )

    @app.post(
        "/api/analysis/investigations/{investigation_id}/evidence/gaps/{gap_id}/stop",
        response_model=EvidenceGap,
    )
    def stop_evidence_gap(
        investigation_id: str, gap_id: str, request: EvidenceGapStopRequest
    ) -> EvidenceGap:
        return _require_analysis_service(state["analysis_path"]).evidence().stop_gap(
            investigation_id,
            gap_id,
            stop_state=request.stop_state,
            rationale=request.rationale,
            actor=_human_actor(request.actor_id),
            expected_graph_revision=request.expected_graph_revision,
            expected_graph_fingerprint=request.expected_graph_fingerprint,
        )

    @app.post(
        "/api/analysis/investigations/{investigation_id}/evidence/evaluations/{evaluation_id}/gap-proposals",
        response_model=tuple[GapProposalSet, ...],
    )
    def generate_evidence_gap_proposals(
        investigation_id: str, evaluation_id: str
    ) -> tuple[GapProposalSet, ...]:
        return _require_analysis_service(state["analysis_path"]).evidence().generate_gap_proposals(
            investigation_id, evaluation_id
        )

    @app.post(
        "/api/analysis/investigations/{investigation_id}/evidence/proposal-sets/{proposal_set_id}/proposals/{proposal_id}/accept",
        response_model=PlanningRequest,
    )
    def accept_evidence_gap_proposal(
        investigation_id: str,
        proposal_set_id: str,
        proposal_id: str,
        request: GapProposalAcceptanceRequest,
    ) -> PlanningRequest:
        return _require_analysis_service(state["analysis_path"]).evidence().accept_gap_proposal(
            investigation_id,
            proposal_set_id,
            proposal_id,
            actor=_human_actor(request.actor_id),
            rationale=request.rationale,
            expected_graph_revision=request.expected_graph_revision,
            expected_graph_fingerprint=request.expected_graph_fingerprint,
        )

    @app.post("/api/analysis/investigations", response_model=MutationResult)
    def create_investigation(request: InvestigationCreateRequest) -> MutationResult:
        return _require_analysis_service(state["analysis_path"]).investigations().create(
            title=request.title,
            actor=_human_actor(request.actor_id),
            expected_index_revision=request.expected_index_revision,
            expected_index_fingerprint=request.expected_index_fingerprint,
            question=request.question,
            question_reason=request.question_reason,
        )

    @app.get(
        "/api/analysis/investigations/integrity",
        response_model=IntegrityReport,
    )
    def inspect_investigation_integrity() -> IntegrityReport:
        return _require_analysis_service(
            state["analysis_path"]
        ).investigations().inspect_integrity()

    @app.get(
        "/api/analysis/investigations/repairs",
        response_model=list[RepairPreview],
    )
    def preview_investigation_repairs() -> list[RepairPreview]:
        return list(
            _require_analysis_service(state["analysis_path"])
            .investigations()
            .repair_previews()
        )

    @app.post(
        "/api/analysis/investigations/repairs/apply",
        response_model=InvestigationIndex,
    )
    def apply_investigation_repair(request: InvestigationRepairRequest) -> InvestigationIndex:
        return (
            _require_analysis_service(state["analysis_path"])
            .investigations()
            .apply_repair(request.preview, confirmed=request.confirmed)
        )

    @app.get(
        "/api/analysis/investigations/{investigation_id}",
        response_model=InvestigationSummary,
    )
    def inspect_investigation(investigation_id: str) -> InvestigationSummary:
        return (
            _require_analysis_service(state["analysis_path"])
            .investigations()
            .inspect_summary(investigation_id)
        )

    @app.get(
        "/api/analysis/investigations/{investigation_id}/collections/{collection}",
        response_model=InvestigationCollectionPage,
    )
    def inspect_investigation_collection(
        investigation_id: str,
        collection: Literal[
            "question_revisions", "hypotheses", "annotations", "authority_references"
        ],
        cursor: str | None = None,
        limit: int = Query(default=50, ge=1, le=200),
    ) -> InvestigationCollectionPage:
        return (
            _require_analysis_service(state["analysis_path"])
            .investigations()
            .collection_page(investigation_id, collection, cursor=cursor, limit=limit)
        )

    @app.get("/api/analysis/investigations/{investigation_id}/audit")
    def inspect_investigation_audit(
        investigation_id: str,
        cursor: int | None = Query(default=None, ge=1),
        limit: int = Query(default=50, ge=1, le=200),
    ) -> dict:
        return (
            _require_analysis_service(state["analysis_path"])
            .investigations()
            .audit_page(investigation_id, cursor=cursor, limit=limit)
        )

    @app.post(
        "/api/analysis/investigations/{investigation_id}/focus",
        response_model=MutationResult,
    )
    def focus_investigation(
        investigation_id: str, request: InvestigationMutationRequest
    ) -> MutationResult:
        return _require_analysis_service(state["analysis_path"]).investigations().focus(
            investigation_id,
            actor=_human_actor(request.actor_id),
            token=request.token,
            reason=request.reason,
        )

    @app.post(
        "/api/analysis/investigations/{investigation_id}/questions",
        response_model=MutationResult,
    )
    def revise_investigation_question(
        investigation_id: str, request: InvestigationQuestionRequest
    ) -> MutationResult:
        return (
            _require_analysis_service(state["analysis_path"])
            .investigations()
            .add_question_revision(
                investigation_id,
                content=request.content,
                actor=_human_actor(request.actor_id),
                token=request.token,
                revision_reason=request.reason,
                parent_question_revision_id=request.parent_question_revision_id,
            )
        )

    @app.post(
        "/api/analysis/investigations/{investigation_id}/questions/select-current",
        response_model=MutationResult,
    )
    def select_current_investigation_question(
        investigation_id: str, request: InvestigationQuestionSelectRequest
    ) -> MutationResult:
        return (
            _require_analysis_service(state["analysis_path"])
            .investigations()
            .select_current_question_revision(
                investigation_id,
                source_question_revision_id=request.source_question_revision_id,
                actor=_human_actor(request.actor_id),
                token=request.token,
                revision_reason=request.reason,
            )
        )

    @app.post(
        "/api/analysis/investigations/{investigation_id}/lifecycle/{action}",
        response_model=MutationResult,
    )
    def transition_investigation(
        investigation_id: str,
        action: Literal["activate", "complete", "reopen", "archive", "restore"],
        request: InvestigationMutationRequest,
    ) -> MutationResult:
        service = _require_analysis_service(state["analysis_path"]).investigations()
        return getattr(service, action)(
            investigation_id,
            actor=_human_actor(request.actor_id),
            token=request.token,
            reason=request.reason,
        )

    @app.post(
        "/api/analysis/investigations/{investigation_id}/hypotheses",
        response_model=MutationResult,
    )
    def create_investigation_hypothesis(
        investigation_id: str, request: InvestigationHypothesisRequest
    ) -> MutationResult:
        return (
            _require_analysis_service(state["analysis_path"])
            .investigations()
            .create_hypothesis(
                investigation_id,
                text=request.text,
                linked_question_revision_ids=request.linked_question_revision_ids,
                actor=_human_actor(request.actor_id),
                token=request.token,
                revision_reason=request.reason,
            )
        )

    @app.post(
        "/api/analysis/investigations/{investigation_id}/hypotheses/{hypothesis_id}",
        response_model=MutationResult,
    )
    def revise_investigation_hypothesis(
        investigation_id: str,
        hypothesis_id: str,
        request: InvestigationHypothesisRequest,
    ) -> MutationResult:
        return (
            _require_analysis_service(state["analysis_path"])
            .investigations()
            .revise_hypothesis(
                investigation_id,
                hypothesis_id,
                text=request.text,
                linked_question_revision_ids=request.linked_question_revision_ids,
                actor=_human_actor(request.actor_id),
                token=request.token,
                revision_reason=request.reason,
            )
        )

    @app.post(
        "/api/analysis/investigations/{investigation_id}/hypotheses/{hypothesis_id}/{action}",
        response_model=MutationResult,
    )
    def transition_investigation_hypothesis(
        investigation_id: str,
        hypothesis_id: str,
        action: Literal["retire", "restore"],
        request: InvestigationMutationRequest,
    ) -> MutationResult:
        return (
            _require_analysis_service(state["analysis_path"])
            .investigations()
            .set_hypothesis_lifecycle(
                investigation_id,
                hypothesis_id,
                lifecycle="retired" if action == "retire" else "active",
                actor=_human_actor(request.actor_id),
                token=request.token,
                reason=request.reason,
            )
        )

    @app.post(
        "/api/analysis/investigations/{investigation_id}/annotations",
        response_model=MutationResult,
    )
    def create_investigation_annotation(
        investigation_id: str, request: InvestigationAnnotationRequest
    ) -> MutationResult:
        return (
            _require_analysis_service(state["analysis_path"])
            .investigations()
            .create_annotation(
                investigation_id,
                target_kind=request.target_kind,
                target_id=request.target_id,
                text=request.text,
                actor=_human_actor(request.actor_id),
                token=request.token,
                revision_reason=request.reason,
            )
        )

    @app.post(
        "/api/analysis/investigations/{investigation_id}/annotations/{annotation_id}",
        response_model=MutationResult,
    )
    def revise_investigation_annotation(
        investigation_id: str,
        annotation_id: str,
        request: InvestigationAnnotationRevisionRequest,
    ) -> MutationResult:
        return (
            _require_analysis_service(state["analysis_path"])
            .investigations()
            .revise_annotation(
                investigation_id,
                annotation_id,
                text=request.text,
                actor=_human_actor(request.actor_id),
                token=request.token,
                revision_reason=request.reason,
            )
        )

    @app.post(
        "/api/analysis/investigations/{investigation_id}/annotations/{annotation_id}/{action}",
        response_model=MutationResult,
    )
    def transition_investigation_annotation(
        investigation_id: str,
        annotation_id: str,
        action: Literal["archive", "restore"],
        request: InvestigationMutationRequest,
    ) -> MutationResult:
        return (
            _require_analysis_service(state["analysis_path"])
            .investigations()
            .set_annotation_lifecycle(
                investigation_id,
                annotation_id,
                lifecycle="archived" if action == "archive" else "active",
                actor=_human_actor(request.actor_id),
                token=request.token,
                reason=request.reason,
            )
        )

    @app.post(
        "/api/analysis/investigations/{investigation_id}/references",
        response_model=MutationResult,
    )
    def attach_investigation_reference(
        investigation_id: str, request: InvestigationReferenceRequest
    ) -> MutationResult:
        actor = _human_actor(request.actor_id)
        reference = AuthorityReference(
            authority_reference_id=opaque_id("aref"),
            authority_kind=request.authority_kind,
            record_id=request.record_id,
            governing_version=request.governing_version,
            semantic_fingerprint=request.semantic_fingerprint,
            question_revision_id=request.question_revision_id,
            relative_path=request.relative_path,
            attached_at=datetime.now(timezone.utc),
            attached_by=actor,
        )
        return (
            _require_analysis_service(state["analysis_path"])
            .investigations()
            .attach_reference(
                investigation_id,
                reference=reference,
                actor=actor,
                token=request.token,
                reason=request.reason,
            )
        )

    @app.post(
        "/api/analysis/investigations/{investigation_id}/references/{reference_id}/detach",
        response_model=MutationResult,
    )
    def detach_investigation_reference(
        investigation_id: str,
        reference_id: str,
        request: InvestigationMutationRequest,
    ) -> MutationResult:
        return (
            _require_analysis_service(state["analysis_path"])
            .investigations()
            .detach_reference(
                investigation_id,
                reference_id,
                actor=_human_actor(request.actor_id),
                token=request.token,
                reason=request.reason,
            )
        )

    @app.get("/api/analysis/coverage")
    def get_analysis_coverage() -> dict:
        service = _require_analysis_service(state["analysis_path"])
        return service.coverage_bounds(service.open())

    @app.get("/api/analysis/events", response_model=list[SeasonEventSchedule])
    def list_analysis_events(
        year: list[int] = Query(min_length=1),
    ) -> list[SeasonEventSchedule]:
        invalid = [value for value in year if value < 1950 or value > 2100]
        if invalid:
            raise HTTPException(status_code=422, detail="Year must be between 1950 and 2100.")
        try:
            return [catalog.events_for_season(value) for value in dict.fromkeys(year)]
        except DataGatewayError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    @app.post("/api/analysis/create", response_model=AnalysisView)
    def create_analysis_endpoint(request: AnalysisCreateRequest) -> AnalysisView:
        service = AnalysisService(request.path)
        analysis = service.create(request.name)
        state["analysis_path"] = analysis.root_path
        return service.view(analysis)

    @app.post("/api/analysis/open", response_model=AnalysisView)
    def open_analysis_endpoint(request: AnalysisPathRequest) -> AnalysisView:
        service = AnalysisService(request.path)
        analysis = service.open()
        state["analysis_path"] = analysis.root_path
        return service.view(analysis)

    @app.post("/api/analysis/pick-directory", response_model=AnalysisDirectoryPickResponse)
    def pick_analysis_directory_endpoint(
        request: AnalysisDirectoryPickRequest,
    ) -> AnalysisDirectoryPickResponse:
        try:
            selected_path = _pick_analysis_directory(request.initial_path)
        except RuntimeError as exc:
            return AnalysisDirectoryPickResponse(
                status="unavailable",
                message=str(exc),
            )
        if selected_path is None:
            return AnalysisDirectoryPickResponse(status="cancelled")
        return AnalysisDirectoryPickResponse(
            status="selected",
            path=str(selected_path),
        )

    @app.post("/api/analysis/save", response_model=AnalysisView)
    def save_analysis_endpoint() -> AnalysisView:
        service = _require_analysis_service(state["analysis_path"])
        analysis = service.save(service.open())
        return service.view(analysis)

    @app.post("/api/analysis/sessions", response_model=AnalysisView)
    def add_analysis_session(request: AnalysisSessionRequest) -> AnalysisView:
        service = _require_analysis_service(state["analysis_path"])
        try:
            analysis = service.add_session(
                service.open(),
                session=request.session,
                drivers=request.drivers,
                data_cache=request.data_cache,
                name=request.name,
                load=request.load,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return service.view(analysis)

    @app.post("/api/analysis/sessions/{session_id}/load", response_model=AnalysisView)
    def load_analysis_session(session_id: str) -> AnalysisView:
        service = _require_analysis_service(state["analysis_path"])
        analysis = service.load_session(service.open(), session_id)
        return service.view(analysis)

    @app.delete("/api/analysis/sessions/{session_id}", response_model=AnalysisView)
    def remove_analysis_session(
        session_id: str,
        confirm_delete_dependents: bool = False,
        confirm_break_investigation_references: bool = False,
    ) -> AnalysisView:
        service = _require_analysis_service(state["analysis_path"])
        try:
            analysis = service.remove_session(
                service.open(),
                session_id,
                confirm_delete_dependents=confirm_delete_dependents,
                confirm_break_investigation_references=(
                    confirm_break_investigation_references
                ),
            )
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        return service.view(analysis)

    @app.get("/api/analysis/recipes")
    def list_analysis_recipes() -> list[dict]:
        service = _optional_analysis_service(state["analysis_path"])
        if service is None:
            return list_recipe_metadata_payloads()
        return service.view().recipes

    @app.get("/api/analysis/templates")
    def list_analysis_templates() -> list[dict]:
        service = _optional_analysis_service(state["analysis_path"])
        if service is None:
            return list_recipe_metadata_payloads()
        return service.view().recipes

    @app.post("/api/analysis/charts", response_model=AnalysisView)
    def add_analysis_chart(request: AnalysisChartRequest) -> AnalysisView:
        service = _require_analysis_service(state["analysis_path"])
        recipe_id = _request_template_id(request.recipe_id, request.template_id)
        try:
            analysis = service.add_chart(
                service.open(),
                recipe_id=recipe_id,
                target_session_ids=request.target_session_ids,
                name=request.name,
                parameters=request.parameters,
                preset_id=request.preset_id,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return service.view(analysis)

    @app.put("/api/analysis/charts/{chart_id}", response_model=AnalysisView)
    def update_analysis_chart(
        chart_id: str,
        request: AnalysisChartUpdateRequest,
    ) -> AnalysisView:
        service = _require_analysis_service(state["analysis_path"])
        preset_update = {}
        if "preset_id" in request.model_fields_set:
            preset_update["preset_id"] = request.preset_id
        try:
            analysis = service.update_chart(
                service.open(),
                chart_id,
                name=request.name,
                target_session_ids=request.target_session_ids,
                parameters=request.parameters,
                **preset_update,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return service.view(analysis)

    @app.delete("/api/analysis/charts/{chart_id}", response_model=AnalysisView)
    def remove_analysis_chart(
        chart_id: str,
        confirm_break_investigation_references: bool = False,
    ) -> AnalysisView:
        service = _require_analysis_service(state["analysis_path"])
        try:
            analysis = service.remove_chart(
                service.open(),
                chart_id,
                confirm_break_investigation_references=(
                    confirm_break_investigation_references
                ),
            )
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        return service.view(analysis)

    @app.post("/api/analysis/charts/generate", response_model=AnalysisView)
    def generate_analysis_charts(request: ChartGenerationRequest) -> AnalysisView:
        service = _require_analysis_service(state["analysis_path"])
        analysis = service.generate_charts(service.open(), request.chart_ids)
        return service.view(analysis)

    @app.post("/api/analysis/charts/diagnostics", response_model=ParameterDiagnosticsView)
    def resolve_analysis_chart_diagnostics(
        request: AnalysisChartDiagnosticsRequest,
    ) -> ParameterDiagnosticsView:
        service = _require_analysis_service(state["analysis_path"])
        recipe_id = _request_template_id(request.recipe_id, request.template_id)
        return service.resolve_chart_diagnostics(
            service.open(),
            recipe_id=recipe_id,
            target_session_ids=request.target_session_ids,
            parameters=request.parameters,
        )

    @app.post("/api/analysis/track-map", response_model=TrackMapPayload)
    def get_analysis_track_map(request: AnalysisTrackMapRequest) -> TrackMapPayload:
        service = _require_analysis_service(state["analysis_path"])
        recipe_id = _request_template_id(request.recipe_id, request.template_id)
        try:
            return service.track_map(
                service.open(),
                recipe_id=recipe_id,
                target_session_ids=request.target_session_ids,
                parameters=request.parameters,
                max_points=request.max_points,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/analysis/playback", response_model=PlaybackPayload)
    def get_analysis_playback(request: AnalysisPlaybackRequest) -> PlaybackPayload:
        service = _require_analysis_service(state["analysis_path"])
        try:
            return service.playback(
                service.open_for_playback(),
                session_id=request.session_id,
                mode=request.mode,
                cursor=request.cursor,
                start_lap=request.start_lap,
                end_lap=request.end_lap,
                selected_drivers=request.selected_drivers,
                max_frames=request.max_frames,
                max_markers=request.max_markers,
                max_points=request.max_points,
                maximum_sample_gap_seconds=request.maximum_sample_gap_seconds,
                maximum_timing_sample_age_seconds=request.maximum_timing_sample_age_seconds,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/analysis/review/refresh", response_model=AnalysisView)
    def refresh_analysis_review() -> AnalysisView:
        service = _require_analysis_service(state["analysis_path"])
        analysis = service.refresh_observations(service.open())
        state["package_path"] = Path(analysis.report_package_path).resolve() if analysis.report_package_path else None
        return service.view(analysis)

    @app.post("/api/analysis/weekend/compose", response_model=AnalysisView)
    def compose_analysis_weekend(request: WeekendComposeRequest) -> AnalysisView:
        service = _require_analysis_service(state["analysis_path"])
        try:
            analysis = service.compose_weekend(
                service.open(),
                sources=request.sources,
                candidates=request.candidates,
                expectations=request.expectations,
                editorial=request.editorial,
                expected_evidence_fingerprint=request.expected_evidence_fingerprint,
            )
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        return service.view(analysis)

    @app.get("/api/analysis/weekend")
    def inspect_analysis_weekend(claim_limit: int = 20) -> dict:
        service = _require_analysis_service(state["analysis_path"])
        try:
            return service.inspect_weekend(service.open(), claim_limit=claim_limit)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/analysis/weekend/export", response_model=AnalysisView)
    def export_analysis_weekend() -> AnalysisView:
        service = _require_analysis_service(state["analysis_path"])
        try:
            analysis = service.export_weekend(service.open())
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        return service.view(analysis)

    @app.put("/api/analysis/report/items/{item_id}/review", response_model=AnalysisView)
    def review_analysis_report_item(
        item_id: str, request: ReportReviewRequest
    ) -> AnalysisView:
        service = _require_analysis_service(state["analysis_path"])
        try:
            analysis = service.review_report_item(
                service.open(),
                item_id=item_id,
                review_status=request.review_status,
                evidence_fingerprint=request.evidence_fingerprint,
                edited_text=request.edited_text,
            )
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        return service.view(analysis)

    @app.put("/api/analysis/report/plan", response_model=AnalysisView)
    def update_analysis_report_plan(request: ReportPlanRequest) -> AnalysisView:
        service = _require_analysis_service(state["analysis_path"])
        try:
            analysis = service.update_report_plan(
                service.open(),
                plan=request.plan,
                evidence_fingerprint=request.evidence_fingerprint,
            )
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        return service.view(analysis)

    @app.post("/api/analysis/report/draft/regenerate", response_model=AnalysisView)
    def regenerate_analysis_report_draft() -> AnalysisView:
        service = _require_analysis_service(state["analysis_path"])
        try:
            analysis = service.regenerate_report_draft(service.open())
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        state["package_path"] = Path(analysis.report_package_path).resolve() if analysis.report_package_path else None
        return service.view(analysis)

    @app.put("/api/analysis/publication", response_model=AnalysisView)
    def update_analysis_publication(request: PublicationUpdateRequest) -> AnalysisView:
        service = _require_analysis_service(state["analysis_path"])
        try:
            analysis = service.update_publication(
                service.open(),
                plan=request.plan,
                editorial=request.editorial,
                evidence_fingerprint=request.evidence_fingerprint,
            )
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        return service.view(analysis)

    @app.post("/api/analysis/export", response_model=AnalysisView)
    def export_analysis() -> AnalysisView:
        service = _require_analysis_service(state["analysis_path"])
        try:
            analysis = service.export_package(service.open())
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        state["package_path"] = Path(analysis.exported_package_path).resolve() if analysis.exported_package_path else None
        if state["package_path"] is not None:
            _remember_history(state["history"], state["package_path"], "exported")
        return service.view(analysis)

    @app.post("/api/analysis/presets", response_model=AnalysisView)
    def save_analysis_preset(request: PresetSaveRequest) -> AnalysisView:
        service = _require_analysis_service(state["analysis_path"])
        recipe_id = _request_template_id(request.recipe_id, request.template_id)
        try:
            analysis, _preset = service.save_preset(
                service.open(),
                recipe_id=recipe_id,
                display_name=request.display_name,
                parameters=request.parameters,
                scope=request.scope,
                notes=request.notes,
                replace_existing=request.replace_existing,
            )
        except ValueError as exc:
            status_code = 409 if "already exists" in str(exc) else 400
            raise HTTPException(status_code=status_code, detail=str(exc)) from exc
        return service.view(analysis)

    @app.put("/api/analysis/presets/{preset_id}", response_model=AnalysisView)
    def update_analysis_preset(
        preset_id: str,
        request: PresetUpdateRequest,
    ) -> AnalysisView:
        service = _require_analysis_service(state["analysis_path"])
        try:
            analysis, _preset = service.update_preset(
                service.open(),
                preset_id,
                display_name=request.display_name,
                parameters=request.parameters,
                replace_existing=request.replace_existing,
            )
        except ValueError as exc:
            status_code = 409 if "already exists" in str(exc) else 400
            raise HTTPException(status_code=status_code, detail=str(exc)) from exc
        return service.view(analysis)

    @app.delete("/api/analysis/presets/{preset_id}", response_model=AnalysisView)
    def delete_analysis_preset(preset_id: str) -> AnalysisView:
        service = _require_analysis_service(state["analysis_path"])
        try:
            analysis = service.delete_preset(service.open(), preset_id)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return service.view(analysis)

    @app.get("/api/analysis/assets/{asset_path:path}")
    def get_analysis_asset(asset_path: str) -> FileResponse:
        service = _require_analysis_service(state["analysis_path"])
        path = _resolve_local_asset(service.root, asset_path)
        if not path.exists() or not path.is_file():
            raise HTTPException(status_code=404, detail="Analysis asset not found.")
        return FileResponse(path)

    @app.get("/api/history")
    def get_history() -> list[dict[str, str]]:
        return list(state["history"])

    @app.delete("/api/history")
    def clear_history() -> dict[str, str]:
        state["history"].clear()
        return {"status": "cleared"}

    return app


def _require_package_path(package_path: Path | None) -> Path:
    if package_path is None:
        raise HTTPException(status_code=404, detail="No package is currently open.")
    return package_path


def _require_analysis_service(analysis_path: Path | None) -> AnalysisService:
    service = _optional_analysis_service(analysis_path)
    if service is None:
        raise HTTPException(status_code=404, detail="No analysis is currently open.")
    return service


def _optional_analysis_service(analysis_path: Path | None) -> AnalysisService | None:
    if analysis_path is None:
        return None
    return AnalysisService(analysis_path)


def _human_actor(actor_id: str) -> Actor:
    return Actor(kind="human", actor_id=actor_id)


def _pick_analysis_directory(initial_path: Path | None = None) -> Path | None:
    try:
        import tkinter as tk
        from tkinter import filedialog
    except Exception as exc:  # pragma: no cover - depends on local Python build.
        raise RuntimeError("Native folder picker is unavailable.") from exc

    try:
        root = tk.Tk()
        root.withdraw()
    except Exception as exc:
        raise RuntimeError("Native folder picker is unavailable.") from exc

    try:
        root.attributes("-topmost", True)
    except tk.TclError:
        pass

    options = {
        "title": "Open Analysis",
        "mustexist": True,
        "parent": root,
    }
    initial_directory = _existing_picker_directory(initial_path)
    if initial_directory is not None:
        options["initialdir"] = str(initial_directory)

    try:
        selected = filedialog.askdirectory(**options)
    except Exception as exc:
        raise RuntimeError("Native folder picker failed.") from exc
    finally:
        root.destroy()

    return Path(selected).resolve() if selected else None


def _existing_picker_directory(path: Path | None) -> Path | None:
    if path is None:
        return None
    candidate = path.expanduser()
    if candidate.is_file():
        return candidate.parent.resolve()
    if candidate.is_dir():
        return candidate.resolve()
    for parent in candidate.parents:
        if parent.is_dir():
            return parent.resolve()
    return None


def _request_template_id(recipe_id: str | None, template_id: str | None) -> str:
    value = template_id or recipe_id
    if not value:
        raise HTTPException(status_code=422, detail="Chart template is required.")
    return value


def _resolve_local_asset(root: Path, relative_path: str) -> Path:
    path = Path(relative_path)
    if path.is_absolute():
        raise HTTPException(status_code=400, detail="Asset path must be relative.")
    resolved = (root / path).resolve()
    if resolved != root and root not in resolved.parents:
        raise HTTPException(status_code=400, detail="Asset path escapes analysis root.")
    return resolved


def _read_observations(path: Path) -> list[Observation]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    return [Observation.model_validate(item) for item in raw]


def _write_observations(path: Path, observations: list[Observation]) -> None:
    path.write_text(
        json.dumps(
            [observation.model_dump(mode="json") for observation in observations],
            indent=2,
            sort_keys=True,
        ),
        encoding="utf-8",
    )


def _write_review(path: Path, observations: list[Observation]) -> None:
    entries = [
        ObservationReviewEntry(
            observation_id=observation.observation_id,
            review_status=observation.review_status,
            edited_text=observation.edited_text,
        ).model_dump(mode="json")
        for observation in observations
    ]
    path.write_text(json.dumps(entries, indent=2, sort_keys=True), encoding="utf-8")


def _invalid_config_response(issues: list[ValidationIssue]) -> ConfigValidationResponse:
    return ConfigValidationResponse(
        status="invalid",
        issues=[issue.to_dict() for issue in issues],
    )


def _write_config_file(path: Path, config: ProjectConfig) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.suffix.lower() == ".toml":
        path.write_text(_config_to_toml(config), encoding="utf-8")
        return
    path.write_text(
        json.dumps(config.model_dump(mode="json"), indent=2, sort_keys=True),
        encoding="utf-8",
    )


def _config_to_toml(config: ProjectConfig) -> str:
    raw = config.model_dump(mode="json")
    lines = [
        f"schema_version = {raw['schema_version']}",
        f"project_id = {json.dumps(raw['project_id'])}",
        f"output_dir = {json.dumps(raw['output_dir'])}",
        "",
        "[session]",
        f"season = {raw['session']['season']}",
        f"event = {json.dumps(raw['session']['event'])}",
        f"session = {json.dumps(raw['session']['session'])}",
        "",
        "[driver_selection]",
        f"drivers = {json.dumps(raw['driver_selection']['drivers'])}",
        "",
        "[data_cache]",
        f"directory = {json.dumps(raw['data_cache']['directory'])}",
        f"mode = {json.dumps(raw['data_cache']['mode'])}",
    ]
    if raw["data_cache"].get("fixture_path"):
        lines.append(f"fixture_path = {json.dumps(raw['data_cache']['fixture_path'])}")
    lines.extend(
        [
            "",
            "[theme]",
            f"name = {json.dumps(raw['theme']['name'])}",
            f"figure_width = {raw['theme']['figure_width']}",
            f"figure_height = {raw['theme']['figure_height']}",
            f"dpi = {raw['theme']['dpi']}",
            f"background_color = {json.dumps(raw['theme']['background_color'])}",
            f"foreground_color = {json.dumps(raw['theme']['foreground_color'])}",
            f"grid = {str(raw['theme']['grid']).lower()}",
            "",
            "[exports]",
            f"formats = {json.dumps(raw['exports']['formats'])}",
            "",
            "[plugins]",
            f"enabled = {str(raw['plugins']['enabled']).lower()}",
            f"local_paths = {json.dumps(raw['plugins']['local_paths'])}",
            f"entry_points_enabled = {str(raw['plugins']['entry_points_enabled']).lower()}",
            "",
        ]
    )
    for recipe in raw["recipes"]:
        lines.append("[[recipes]]")
        lines.append(f"recipe_id = {json.dumps(recipe['recipe_id'])}")
        lines.append(f"enabled = {str(recipe['enabled']).lower()}")
        if recipe.get("title") is not None:
            lines.append(f"title = {json.dumps(recipe['title'])}")
        lines.append("")
    return "\n".join(lines)


def _remember_history(history: list[dict[str, str]], path: Path, action: str) -> None:
    value = str(path)
    history[:] = [item for item in history if item["package_path"] != value]
    history.insert(0, {"package_path": value, "action": action})
    del history[20:]
