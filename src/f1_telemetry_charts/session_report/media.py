"""Images and videos that the analyst adds to a takeaway.

An original waits in ``UPLOADS`` next to the reports. Only the small, clean copy
made here goes into a report.
"""

from __future__ import annotations

import io
import re
import shutil
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

from f1_telemetry_charts.session_report.models import Media, ReportError, Source

UPLOADS = ".media"
MAX_UPLOAD_BYTES = 500 * 1024 * 1024
MAX_VIDEO_BYTES = 8 * 1024 * 1024
MAX_VIDEO_SECONDS = 30
MAX_VIDEO_HEIGHT = 720
MAX_IMAGE_WIDTH = 1600
MAX_IMAGE_PIXELS = 100_000_000
KEEP_UPLOADS_SECONDS = 24 * 3600
FFMPEG_TIMEOUT_SECONDS = 300
# Phones film in HDR. Without this step the colours look washed out.
HDR_TO_SDR = (
    "zscale=t=linear:npl=203,format=gbrpf32le,zscale=p=bt709,"
    "tonemap=mobius:desat=0,zscale=t=bt709:m=bt709:r=tv,"
)
UNKNOWN_FILE = "Use a JPEG, PNG or WebP image, or an MP4, MOV or WebM video."
UNREADABLE_VIDEO = "This video cannot be read. The file may be damaged."


@dataclass(frozen=True)
class Upload:
    """A received file. An image is ready at once, a video still has to be cut."""

    upload_id: str
    kind: str
    seconds: float | None = None
    ready: Prepared | None = None


@dataclass(frozen=True)
class Prepared:
    """A file that can go into a report, and what it adds to the page."""

    file: str
    added_bytes: int
    start: float | None = None
    end: float | None = None
    message: str | None = None


def new_upload(directory: Path) -> Path:
    """Where to write the next original. Old uploads are removed first."""

    directory.mkdir(parents=True, exist_ok=True)
    oldest = time.time() - KEEP_UPLOADS_SECONDS
    for path in directory.iterdir():
        if path.is_file() and path.stat().st_mtime < oldest:
            path.unlink(missing_ok=True)
    return directory / f"{_new_id()}.source"


def receive(original: Path) -> Upload:
    """Check what a file really is, whatever its name says."""

    with original.open("rb") as stream:
        head = stream.read(16)
    if _is_image(head):
        try:
            ready = _prepare_image(original)
        finally:
            original.unlink(missing_ok=True)
        return Upload(original.stem, "image", ready=ready)
    try:
        seconds = _duration(original, _container(head))
    except ReportError:
        original.unlink(missing_ok=True)
        raise
    return Upload(original.stem, "video", seconds=seconds)


def cut(directory: Path, upload_id: str, start: float, end: float) -> Prepared:
    """Keep one part of a video, small enough for a report."""

    original = directory / f"{upload_id}.source"
    if not re.fullmatch(r"[0-9a-f]{12}", upload_id) or not original.is_file():
        raise ReportError("This file is no longer here. Add it again.")
    with original.open("rb") as stream:
        container = _container(stream.read(16))
    length = _duration(original, container)
    if start < -0.05:
        raise ReportError("The video starts after the beginning of this part.")
    start = max(start, 0.0)
    if start >= length:
        raise ReportError(f"The video ends at {length:.1f} s, before this part.")
    if end <= start:
        raise ReportError("The end must come after the start.")
    message = None
    if end > length + 0.05:
        message = f"The video ends at {length:.1f} s, so the end of this part is missing."
    end = min(end, length)
    if end - start > MAX_VIDEO_SECONDS + 0.05:
        raise ReportError(
            f"This part lasts {end - start:.0f} s. Choose {MAX_VIDEO_SECONDS} s or less."
        )
    video = directory / f"{_new_id()}.mp4"
    picture = video.with_suffix(".jpg")
    try:
        _encode(original, container, start, end - start, video)
        _ffmpeg("-f", "mov", "-i", video, "-frames:v", "1", "-q:v", "4", picture)
        if not picture.is_file():
            raise ReportError(UNREADABLE_VIDEO)
        if video.stat().st_size > MAX_VIDEO_BYTES:
            raise ReportError("This part is too large for a report. Choose a shorter one.")
    except BaseException:
        video.unlink(missing_ok=True)
        picture.unlink(missing_ok=True)
        raise
    return Prepared(video.name, _added_bytes(video, picture), start, end, message)


def discard(directory: Path, name: str) -> None:
    """Remove an upload or a prepared file that is not wanted any more."""

    if re.fullmatch(r"[0-9a-f]{12}(\.(mp4|jpg))?", name):
        stem = name.partition(".")[0]
        for suffix in (".source", ".mp4", ".jpg"):
            (directory / f"{stem}{suffix}").unlink(missing_ok=True)


def collect(items: list[Media], directory: Path, uploads: Path) -> None:
    """Leave exactly the files of these takeaways in the report's media folder."""

    wanted = {name for item in items for name in _files(item)}
    for name in wanted:
        if (directory / name).is_file():
            continue
        if not (uploads / name).is_file():
            raise ReportError("The added file is no longer here. Add it again.")
        directory.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(uploads / name, directory / name)
    if directory.is_dir():
        for path in directory.iterdir():
            if path.name not in wanted:
                path.unlink()
        if not wanted:
            directory.rmdir()


def check_source(source: Source) -> None:
    if source.own:
        return
    if not source.author.strip():
        raise ReportError("Say where the file comes from: your own, or its author.")
    if source.link and not is_web_link(source.link):
        raise ReportError("The link of the source must start with https://.")


def is_web_link(link: str) -> bool:
    if re.search(r"[\s<>\"]", link):
        return False
    try:
        parts = urlsplit(link)
    except ValueError:
        return False
    return parts.scheme == "https" and bool(parts.hostname)


def _files(item: Media) -> set[str]:
    return {item.file, f"{Path(item.file).stem}.jpg"}


def _new_id() -> str:
    return uuid4().hex[:12]


def _added_bytes(*paths: Path) -> int:
    # Base64 writes three bytes as four characters.
    return sum((path.stat().st_size + 2) // 3 * 4 for path in paths)


def _is_image(head: bytes) -> bool:
    return (
        head.startswith((b"\xff\xd8\xff", b"\x89PNG\r\n\x1a\n"))
        or head[:4] == b"RIFF"
        and head[8:12] == b"WEBP"
    )


def _container(head: bytes) -> str:
    """The ffmpeg reader for a file. Naming it stops ffmpeg from guessing a
    playlist, which could open other files."""

    if head[4:8] in (b"ftyp", b"moov", b"mdat", b"wide", b"free", b"skip"):
        return "mov"
    if head.startswith(b"\x1a\x45\xdf\xa3"):
        return "matroska"
    raise ReportError(UNKNOWN_FILE)


def _prepare_image(original: Path) -> Prepared:
    from PIL import Image, ImageCms, ImageOps

    try:
        with Image.open(original, formats=["JPEG", "PNG", "WEBP"]) as opened:
            if opened.width * opened.height > MAX_IMAGE_PIXELS:
                raise ReportError("This image is too large.")
            profile = opened.info.get("icc_profile")
            image = ImageOps.exif_transpose(opened)
            if image.mode in ("RGBA", "LA", "PA") or "transparency" in image.info:
                image = image.convert("RGBA")
                paper = Image.new("RGBA", image.size, "white")
                image = Image.alpha_composite(paper, image)
                image = image.convert("RGB")
            elif image.mode != "RGB":
                image, profile = image.convert("RGB"), None
            if profile:
                try:
                    image = ImageCms.profileToProfile(
                        image,
                        ImageCms.ImageCmsProfile(io.BytesIO(profile)),
                        ImageCms.createProfile("sRGB"),
                    )
                except (ImageCms.PyCMSError, OSError):
                    pass  # A broken profile only shifts the colours a little.
            if image.width > MAX_IMAGE_WIDTH:
                height = max(1, round(image.height * MAX_IMAGE_WIDTH / image.width))
                image = image.resize((MAX_IMAGE_WIDTH, height), Image.Resampling.LANCZOS)
            # A new image holds the pixels only, so no metadata can follow.
            clean = Image.new("RGB", image.size)
            clean.paste(image)
    except ReportError:
        raise
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as exc:
        raise ReportError("This image cannot be read. The file may be damaged.") from exc
    path = original.with_suffix(".jpg")
    clean.save(path, "JPEG", quality=85)
    return Prepared(path.name, _added_bytes(path))


def _encode(original: Path, container: str, start: float, seconds: float, video: Path) -> None:
    about = _ffmpeg("-f", container, "-i", original, check=False)
    hdr = HDR_TO_SDR if re.search(r"Video:.*(arib-std-b67|smpte2084)", about) else ""
    _ffmpeg(
        "-ss", f"{start:.3f}", "-t", f"{seconds:.3f}",
        "-f", container, "-i", original,
        "-map", "0:v:0", "-map", "0:a:0?", "-map_metadata", "-1", "-map_chapters", "-1",
        "-vf", f"{hdr}scale=-2:'min({MAX_VIDEO_HEIGHT},trunc(ih/2)*2)',format=yuv420p",
        "-fpsmax", "30",
        "-c:v", "libx264", "-preset", "medium", "-crf", "24",
        "-maxrate", "1800k", "-bufsize", "1800k",
        "-c:a", "aac", "-b:a", "96k", "-ac", "2",
        "-movflags", "+faststart", video,
    )  # fmt: skip


def _duration(original: Path, container: str) -> float:
    about = _ffmpeg("-f", container, "-i", original, check=False)
    if "Video:" not in about:
        raise ReportError(UNREADABLE_VIDEO)
    found = re.search(r"Duration: (\d+):(\d+):([\d.]+)", about)
    if not found:
        # Browsers record WebM without a length, so read the file to its end.
        about = _ffmpeg("-f", container, "-i", original, "-map", "0:v:0", "-c", "copy", "-f", "null", "-")
        times = re.findall(r"time=(\d+):(\d+):([\d.]+)", about)
        if not times:
            raise ReportError(UNREADABLE_VIDEO)
        hours, minutes, seconds = times[-1]
    else:
        hours, minutes, seconds = found.groups()
    return int(hours) * 3600 + int(minutes) * 60 + float(seconds)


def _ffmpeg(*arguments: object, check: bool = True) -> str:
    import imageio_ffmpeg

    command = [imageio_ffmpeg.get_ffmpeg_exe(), "-hide_banner", "-nostdin", "-y"]
    words = [str(item) for item in arguments]
    # Every input may read local files only.
    for index in reversed([i for i, word in enumerate(words) if word == "-i"]):
        words[index:index] = ["-protocol_whitelist", "file"]
    try:
        done = subprocess.run(
            [*command, *words],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=FFMPEG_TIMEOUT_SECONDS,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise ReportError("This video takes too long to prepare. Try a shorter file.") from exc
    text = done.stderr.decode("utf-8", "replace")
    if check and done.returncode:
        raise ReportError(UNREADABLE_VIDEO)
    return text
