"""Report endpoints: start a report, follow it, read it, download it."""

from __future__ import annotations

import io
import zipfile
from collections import OrderedDict
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Lock
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field

from f1_telemetry_charts.data import DataGatewayError
from f1_telemetry_charts.data.models import SessionDataset
from f1_telemetry_charts.session_report import ReportError, list_reports, write_report

SessionLoader = Callable[[int, str, str], SessionDataset]
MAX_CACHED_SESSIONS = 2
MAX_JOBS = 50


class ReportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    season: int = Field(ge=1950)
    event: str = Field(min_length=1)
    session: str = Field(min_length=1)
    drivers: list[str] = Field(default_factory=list)
    theme: Literal["dark", "light"] = "dark"


class ReportJob(BaseModel):
    job_id: str
    status: Literal["running", "done", "failed"] = "running"
    message: str = "Waiting for the previous report"
    report: dict | None = None


class ReportRunner:
    """Runs one report at a time and remembers the last sessions it loaded.

    One worker is enough for a local application, and FastF1 and Matplotlib both
    keep global state that does not tolerate parallel runs.
    """

    def __init__(self, reports_dir: Path, load: SessionLoader):
        self.reports_dir = reports_dir
        self._load = load
        self._jobs: OrderedDict[str, ReportJob] = OrderedDict()
        self._sessions: OrderedDict[tuple[int, str, str], SessionDataset] = OrderedDict()
        self._lock = Lock()
        self._worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="report")

    def start(self, request: ReportRequest) -> ReportJob:
        job = ReportJob(job_id=uuid4().hex)
        with self._lock:
            self._jobs[job.job_id] = job
            for old in list(self._jobs)[:-MAX_JOBS]:
                if self._jobs[old].status != "running":
                    del self._jobs[old]
        self._worker.submit(self._run, job.job_id, request)
        return job

    def job(self, job_id: str) -> ReportJob | None:
        with self._lock:
            return self._jobs.get(job_id)

    def _update(self, job_id: str, **changes: object) -> None:
        with self._lock:
            self._jobs[job_id] = self._jobs[job_id].model_copy(update=changes)

    def _run(self, job_id: str, request: ReportRequest) -> None:
        try:
            dataset = self._dataset(job_id, request)
            written = write_report(
                dataset,
                self.reports_dir,
                focus=request.drivers,
                theme=request.theme,
                progress=lambda message: self._update(job_id, message=message),
            )
        except (DataGatewayError, ReportError) as exc:
            self._update(job_id, status="failed", message=str(exc))
        except Exception as exc:
            self._update(
                job_id,
                status="failed",
                message=f"The report could not be built ({type(exc).__name__}: {exc}).",
            )
        else:
            self._update(job_id, status="done", message="Done", report=written.summary)

    def _dataset(self, job_id: str, request: ReportRequest) -> SessionDataset:
        key = (request.season, request.event, request.session)
        if key in self._sessions:
            self._sessions.move_to_end(key)
            return self._sessions[key]
        self._update(
            job_id,
            message="Loading the session. The first time takes a minute or two.",
        )
        dataset = self._load(*key)
        self._sessions[key] = dataset
        while len(self._sessions) > MAX_CACHED_SESSIONS:
            self._sessions.popitem(last=False)
        return dataset


def report_routes(runner: ReportRunner) -> APIRouter:
    router = APIRouter(prefix="/api/reports")

    @router.get("")
    def reports() -> list[dict]:
        return list_reports(runner.reports_dir)

    @router.post("", response_model=ReportJob, status_code=202)
    def start_report(request: ReportRequest) -> ReportJob:
        return runner.start(request)

    @router.get("/jobs/{job_id}", response_model=ReportJob)
    def report_job(job_id: str) -> ReportJob:
        job = runner.job(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="This report run no longer exists.")
        return job

    @router.get("/{report_id}/download")
    def download_report(report_id: str) -> Response:
        folder = _report_folder(runner.reports_dir, report_id)
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
            for path in sorted(folder.rglob("*")):
                if path.is_file():
                    archive.write(path, f"{folder.name}/{path.relative_to(folder).as_posix()}")
        return Response(
            buffer.getvalue(),
            media_type="application/zip",
            headers={"Content-Disposition": f'attachment; filename="{folder.name}.zip"'},
        )

    @router.get("/{report_id}/files/{file_path:path}")
    def report_file(report_id: str, file_path: str) -> FileResponse:
        folder = _report_folder(runner.reports_dir, report_id)
        path = (folder / file_path).resolve()
        if not path.is_relative_to(folder) or not path.is_file():
            raise HTTPException(status_code=404, detail="File not found.")
        # A report keeps its address when it is built again.
        return FileResponse(path, headers={"Cache-Control": "no-cache"})

    return router


def _report_folder(root: Path, report_id: str) -> Path:
    root = root.resolve()
    folder = (root / report_id).resolve()
    if folder.parent != root or not (folder / "report.json").is_file():
        raise HTTPException(status_code=404, detail="Report not found.")
    return folder
