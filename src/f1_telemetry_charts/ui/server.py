"""FastAPI application for session reports and custom charts."""

from __future__ import annotations

import mimetypes
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Query, Response
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from f1_telemetry_charts.analysis.workspace import (
    AnalysisService,
    AnalysisView,
    ParameterDiagnosticsView,
    PlaybackPayload,
    PresetScope,
    TrackMapPayload,
    list_recipe_metadata_payloads,
)
from f1_telemetry_charts.config.models import DataCacheConfig, SessionConfig
from f1_telemetry_charts.data import (
    DataGatewayError,
    EventCatalog,
    FastF1EventCatalog,
    SeasonEventSchedule,
)
from f1_telemetry_charts.session_report.loading import DEFAULT_REPORTS, load_session
from f1_telemetry_charts.ui.reports import ReportRunner, SessionLoader, report_routes
from f1_telemetry_charts.plugins import PluginDiscoveryConfig, PluginManager, PluginStatus


class PluginValidationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool = True
    local_paths: list[Path] = Field(default_factory=list)
    entry_points_enabled: bool = False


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


def create_app(
    *,
    event_catalog: EventCatalog | None = None,
    reports_dir: Path = DEFAULT_REPORTS,
    session_loader: SessionLoader = load_session,
) -> FastAPI:
    mimetypes.add_type("image/webp", ".webp")
    app = FastAPI(title="F1 Telemetry Charts Local UI")
    state: dict[str, Path | None] = {"analysis_path": None}
    catalog = event_catalog or FastF1EventCatalog()
    app.include_router(report_routes(ReportRunner(reports_dir, session_loader)))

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

    @app.get("/api/analysis", response_model=AnalysisView)
    def get_analysis() -> AnalysisView:
        service = _require_analysis_service(state["analysis_path"])
        return service.view()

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

    @app.post("/api/analysis/default", response_model=AnalysisView)
    def open_default_analysis() -> AnalysisView:
        """Open the chart workspace without asking for a folder first."""

        path = state["analysis_path"] or Path("analyses/default")
        service = AnalysisService(path)
        if not (service.root / "analysis.json").is_file():
            service.create("My charts")
        state["analysis_path"] = service.root
        return service.view()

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
    ) -> AnalysisView:
        service = _require_analysis_service(state["analysis_path"])
        try:
            analysis = service.remove_session(
                service.open(),
                session_id,
                confirm_delete_dependents=confirm_delete_dependents,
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
    ) -> AnalysisView:
        service = _require_analysis_service(state["analysis_path"])
        try:
            analysis = service.remove_chart(
                service.open(),
                chart_id,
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

    return app


def _optional_analysis_service(analysis_path: Path | None) -> AnalysisService | None:
    return AnalysisService(analysis_path) if analysis_path is not None else None


def _require_analysis_service(analysis_path: Path | None) -> AnalysisService:
    service = _optional_analysis_service(analysis_path)
    if service is None:
        raise HTTPException(status_code=404, detail="No analysis is currently open.")
    return service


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
