"""Report endpoints: start a report, follow it, read it, download it."""

from __future__ import annotations

import io
import json
import os
import zipfile
from collections import OrderedDict
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from pathlib import Path
from threading import Lock
from typing import Any, Literal
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field

from f1_telemetry_charts import social
from f1_telemetry_charts.data import DataGatewayError
from f1_telemetry_charts.data.models import SessionDataset
from f1_telemetry_charts.session_report import (
    Explorer,
    ReportError,
    TakeawayDraft,
    View,
    build_report,
    list_reports,
    save_takeaways,
    write_report,
)
from f1_telemetry_charts.session_report import media as added_media

SessionLoader = Callable[[int, str, str], SessionDataset]
MAX_CACHED_SESSIONS = 2
MAX_JOBS = 50
MAX_TAKEAWAYS = 50


class ReportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    season: int = Field(ge=1950)
    event: str = Field(min_length=1)
    session: str = Field(min_length=1)
    drivers: list[str] = Field(default_factory=list)
    theme: Literal["dark", "light"] = "dark"


class TakeawayList(BaseModel):
    model_config = ConfigDict(extra="forbid")

    takeaways: list[TakeawayDraft] = Field(max_length=MAX_TAKEAWAYS)


class VideoCut(BaseModel):
    """The part of a video to keep: two times, or a start line and a best-lap view."""

    model_config = ConfigDict(extra="forbid")

    start: float | None = Field(default=None, allow_inf_nan=False)
    end: float | None = Field(default=None, allow_inf_nan=False)
    line: float | None = Field(default=None, allow_inf_nan=False)
    driver: str | None = None
    view: View | None = None


class MediaSearch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    words: str | None = Field(default=None, max_length=200)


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
        self._explorers: dict[str, tuple[SessionDataset, list[str], Explorer]] = {}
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

    def explore(self, folder: Path) -> dict[str, Any]:
        return self._worker.submit(lambda: self._explorer(folder).options()).result()

    def answer(self, folder: Path, view: View) -> dict[str, Any]:
        def work() -> dict[str, Any]:
            explorer = self._explorer(folder)
            answer = asdict(explorer.answer(view))
            return {**answer, "view": answer["view"].model_dump()}

        return self._worker.submit(work).result()

    def save(self, folder: Path, drafts: list[TakeawayDraft]) -> dict[str, Any]:
        return self._worker.submit(
            lambda: save_takeaways(self._explorer(folder), folder, drafts)
        ).result()

    def cut(self, folder: Path, upload_id: str, wanted: VideoCut) -> dict[str, Any]:
        start, end = wanted.start, wanted.end
        if wanted.line is not None and wanted.view and wanted.driver:
            view, driver = wanted.view, wanted.driver
            first, last = self._worker.submit(
                lambda: self._explorer(folder).lap_moments(view, driver)
            ).result()
            start, end = wanted.line + first, wanted.line + last
        if start is None or end is None:
            raise ReportError("Choose the start and the end of the video.")
        return asdict(added_media.cut(self.uploads, upload_id, start, end))

    def search(self, folder: Path, words: str | None) -> dict[str, Any]:
        meta = self._worker.submit(
            lambda: self._explorer(folder).dataset.metadata
        ).result()
        server = os.environ.get("F1TC_MASTODON_SERVER") or social.MASTODON_SERVER
        return asdict(
            social.search(meta.season, meta.event, meta.starts_at, words, server=server)
        )

    @property
    def uploads(self) -> Path:
        return self.reports_dir / added_media.UPLOADS

    def _explorer(self, folder: Path) -> Explorer:
        """The session behind a written report, loaded again when needed."""

        summary = json.loads((folder / "report.json").read_text(encoding="utf-8"))
        query, focus = summary["query"], summary["focus"]
        dataset = self._session((query["season"], query["event"], query["session"]))
        known = self._explorers.get(folder.name)
        if known and known[0] is dataset and known[1] == focus:
            return known[2]
        report, _ = build_report(dataset, focus=focus, theme=summary["theme"])
        explorer = Explorer(dataset, report)
        # Keep explorers only for the sessions that are still in memory.
        loaded = {id(item) for item in self._sessions.values()}
        self._explorers = {
            name: item for name, item in self._explorers.items() if id(item[0]) in loaded
        }
        self._explorers[folder.name] = (dataset, focus, explorer)
        return explorer

    def _dataset(self, job_id: str, request: ReportRequest) -> SessionDataset:
        key = (request.season, request.event, request.session)
        if key not in self._sessions:
            self._update(
                job_id,
                message="Loading the session. The first time takes a minute or two.",
            )
        dataset = self._session(key)
        # A written report names its session in full, so remember that name too.
        meta = dataset.metadata
        self._remember((meta.season, meta.event, meta.session), dataset)
        return dataset

    def _session(self, key: tuple[int, str, str]) -> SessionDataset:
        dataset = self._sessions.get(key) or self._load(*key)
        self._remember(key, dataset)
        return dataset

    def _remember(self, key: tuple[int, str, str], dataset: SessionDataset) -> None:
        self._sessions[key] = dataset
        self._sessions.move_to_end(key)
        while len({id(item) for item in self._sessions.values()}) > MAX_CACHED_SESSIONS:
            self._sessions.popitem(last=False)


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

    @router.get("/{report_id}/explore")
    def explore_report(report_id: str) -> dict[str, Any]:
        folder = _report_folder(runner.reports_dir, report_id)
        return _plain_errors(lambda: runner.explore(folder))

    @router.post("/{report_id}/explore")
    def answer_view(report_id: str, view: View) -> dict[str, Any]:
        folder = _report_folder(runner.reports_dir, report_id)
        return _plain_errors(lambda: runner.answer(folder, view))

    @router.put("/{report_id}/takeaways")
    def replace_takeaways(report_id: str, request: TakeawayList) -> dict[str, Any]:
        folder = _report_folder(runner.reports_dir, report_id)
        return _plain_errors(lambda: runner.save(folder, request.takeaways))

    @router.post("/{report_id}/media")
    async def add_media(report_id: str, request: Request) -> dict[str, Any]:
        _report_folder(runner.reports_dir, report_id)
        # A web page elsewhere cannot send this type without asking first.
        if request.headers.get("content-type") != "application/octet-stream":
            raise HTTPException(status_code=415, detail="Send the file as application/octet-stream.")
        original = await run_in_threadpool(added_media.new_upload, runner.uploads)
        size = 0
        try:
            with original.open("wb") as stream:
                async for part in request.stream():
                    size += len(part)
                    if size > added_media.MAX_UPLOAD_BYTES:
                        raise HTTPException(status_code=413, detail="This file is over 500 MB.")
                    await run_in_threadpool(stream.write, part)
        except BaseException:
            original.unlink(missing_ok=True)
            raise
        return await run_in_threadpool(
            _plain_errors, lambda: asdict(added_media.receive(original))
        )

    @router.post("/{report_id}/media/search")
    def search_media(report_id: str, request: MediaSearch) -> dict[str, Any]:
        folder = _report_folder(runner.reports_dir, report_id)
        return _plain_errors(lambda: runner.search(folder, request.words))

    @router.post("/{report_id}/media/{upload_id}/cut")
    def cut_media(report_id: str, upload_id: str, request: VideoCut) -> dict[str, Any]:
        folder = _report_folder(runner.reports_dir, report_id)
        return _plain_errors(lambda: runner.cut(folder, upload_id, request))

    @router.get("/{report_id}/media/{name}")
    def prepared_media(report_id: str, name: str) -> FileResponse:
        """A prepared file, before or after it is saved in the report."""

        folder = _report_folder(runner.reports_dir, report_id)
        if name.endswith((".mp4", ".jpg")):
            for place in (folder / "media", runner.uploads):
                path = (place / name).resolve()
                if path.parent == place.resolve() and path.is_file():
                    return FileResponse(path)
        raise HTTPException(status_code=404, detail="File not found.")

    @router.delete("/{report_id}/media/{name}", status_code=204)
    def discard_media(report_id: str, name: str) -> None:
        _report_folder(runner.reports_dir, report_id)
        added_media.discard(runner.uploads, name)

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


def _plain_errors(work: Callable[[], dict[str, Any]]) -> dict[str, Any]:
    try:
        return work()
    except ReportError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except DataGatewayError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


def _report_folder(root: Path, report_id: str) -> Path:
    root = root.resolve()
    folder = (root / report_id).resolve()
    if folder.parent != root or not (folder / "report.json").is_file():
        raise HTTPException(status_code=404, detail="Report not found.")
    return folder
