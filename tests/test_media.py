from __future__ import annotations

import io
import re
import subprocess
import tempfile
import unittest
from base64 import b64decode
from pathlib import Path

import imageio_ffmpeg
from PIL import Image

from f1_telemetry_charts.session_report import (
    Explorer,
    Media,
    ReportError,
    Source,
    TakeawayDraft,
    View,
    build_report,
    media,
    save_takeaways,
    write_report,
)
from tests import synthetic

FPS = 50
FIRST_GREY = 20
OWN = Source(own=True)


def ffmpeg(*arguments: object) -> str:
    done = subprocess.run(
        [imageio_ffmpeg.get_ffmpeg_exe(), "-hide_banner", "-y", *map(str, arguments)],
        capture_output=True,
        text=True,
        check=False,
    )
    return done.stderr


def film(path: Path, seconds: float = 4, size: str = "64x64", *extra: object) -> Path:
    """A video whose grey level gives the time of each frame."""

    ffmpeg(
        "-f", "lavfi", "-i", f"color=black:s={size}:r={FPS}:d={seconds},geq=lum={FIRST_GREY}+N:cb=128:cr=128",
        "-pix_fmt", "yuv420p", *extra, path,
    )  # fmt: skip
    return path


def shown_at(video: Path, last: bool = False) -> float:
    """The original time of the first or last picture of a cut video."""

    done = subprocess.run(
        [imageio_ffmpeg.get_ffmpeg_exe(), "-i", str(video), "-f", "rawvideo", "-pix_fmt", "yuv420p", "-"],
        capture_output=True,
        check=True,
    )  # fmt: skip
    frame = 64 * 64 * 3 // 2
    start = len(done.stdout) - frame if last else 0
    luma = done.stdout[start : start + 64 * 64]
    return (sum(luma) / len(luma) - FIRST_GREY) / FPS


class MediaCase(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.uploads = self.root / media.UPLOADS

    def add(self, content: bytes) -> media.Upload:
        path = media.new_upload(self.uploads)
        path.write_bytes(content)
        return media.receive(path)

    def add_picture(self, kind: str = "JPEG", size: tuple[int, int] = (80, 60), **extra) -> media.Upload:
        buffer = io.BytesIO()
        Image.new("RGB", size, "red").save(buffer, kind, **extra)
        return self.add(buffer.getvalue())

    def add_film(self, *arguments, name: str = "film.mp4") -> media.Upload:
        return self.add(film(self.root / name, *arguments).read_bytes())


class FileTests(MediaCase):
    def test_every_image_type_becomes_a_small_jpeg(self) -> None:
        for kind in ("JPEG", "PNG", "WEBP"):
            upload = self.add_picture(kind, (2400, 1200))
            with Image.open(self.uploads / upload.ready.file) as image:
                self.assertEqual((image.format, image.size), ("JPEG", (1600, 800)), kind)

    def test_a_phone_picture_is_upright_and_loses_its_place(self) -> None:
        exif = Image.Exif()
        exif[0x0112] = 6  # turned by a quarter
        exif.get_ifd(0x8825).update({1: "N", 2: (47.0, 0.0, 0.0)})
        upload = self.add_picture(size=(80, 60), exif=exif)
        with Image.open(self.uploads / upload.ready.file) as image:
            self.assertEqual(image.size, (60, 80))
            self.assertFalse(image.getexif())

    def test_every_video_type_can_be_cut(self) -> None:
        for name, codec in (("a.mp4", "libx264"), ("a.mov", "libx264"), ("a.webm", "libvpx")):
            upload = self.add_film(1, "64x64", "-c:v", codec, name=name)
            self.assertEqual(upload.kind, "video")
            self.assertAlmostEqual(upload.seconds, 1, delta=0.1)
            ready = media.cut(self.uploads, upload.upload_id, 0, 1)
            self.assertTrue((self.uploads / ready.file).is_file(), name)

    def test_a_video_loses_its_place(self) -> None:
        upload = self.add_film(
            1, "64x64", "-metadata", "location=+47.0+007.0/", "-metadata", "title=Secret",
            "-movflags", "use_metadata_tags",
        )  # fmt: skip
        original = (self.uploads / f"{upload.upload_id}.source").read_bytes()
        self.assertIn(b"+47.0", original)
        ready = media.cut(self.uploads, upload.upload_id, 0, 1)
        result = (self.uploads / ready.file).read_bytes()
        self.assertNotIn(b"+47.0", result)
        self.assertNotIn(b"Secret", result)

    def test_a_video_turned_by_a_phone_is_upright(self) -> None:
        film(self.root / "flat.mp4", 1, "96x64")
        ffmpeg("-display_rotation", 90, "-i", self.root / "flat.mp4", "-c", "copy", self.root / "turned.mp4")
        upload = self.add((self.root / "turned.mp4").read_bytes())
        ready = media.cut(self.uploads, upload.upload_id, 0, 1)
        with Image.open(self.uploads / ready.file.replace(".mp4", ".jpg")) as picture:
            self.assertEqual(picture.size, (64, 96))

    def test_an_hdr_video_keeps_its_brightness(self) -> None:
        grey = 120
        hdr = self.root / "hdr.mp4"
        ffmpeg(
            "-f", "lavfi", "-i", f"color=0x{grey:02x}{grey:02x}{grey:02x}:s=64x64:d=0.5",
            "-vf", "format=gbrp,zscale=tin=bt709:pin=bt709:min=gbr:rin=full"
            ":t=arib-std-b67:p=bt2020:m=bt2020nc:r=tv:npl=203,format=yuv420p10le",
            "-c:v", "libx264", "-color_trc", "arib-std-b67", "-color_primaries", "bt2020",
            "-colorspace", "bt2020nc", hdr,
        )  # fmt: skip
        upload = self.add(hdr.read_bytes())
        self.assertIn("arib-std-b67", ffmpeg("-i", self.uploads / f"{upload.upload_id}.source"))
        ready = media.cut(self.uploads, upload.upload_id, 0, 0.5)
        with Image.open(self.uploads / ready.file.replace(".mp4", ".jpg")) as picture:
            self.assertAlmostEqual(picture.convert("L").getpixel((32, 32)), grey, delta=20)

    def test_large_videos_are_reduced(self) -> None:
        upload = self.add_film(0.5, "1920x1080", "-preset", "ultrafast")
        ready = media.cut(self.uploads, upload.upload_id, 0, 0.5)
        with Image.open(self.uploads / ready.file.replace(".mp4", ".jpg")) as picture:
            self.assertEqual(picture.size, (1280, 720))

    def test_a_noisy_video_of_full_length_stays_under_the_limit(self) -> None:
        noisy = self.root / "noise.mp4"
        ffmpeg(
            "-f", "lavfi", "-i", "nullsrc=s=640x360:r=30:d=31,noise=alls=100:allf=t",
            "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", noisy,
        )  # fmt: skip
        upload = self.add(noisy.read_bytes())
        ready = media.cut(self.uploads, upload.upload_id, 0, 30)
        size = (self.uploads / ready.file).stat().st_size
        self.assertLess(size, media.MAX_VIDEO_BYTES)
        self.assertGreater(ready.added_bytes, size * 4 / 3)
        with self.assertRaisesRegex(ReportError, "Choose 30 s or less"):
            media.cut(self.uploads, upload.upload_id, 0, 31)

    def test_other_files_are_refused_and_removed(self) -> None:
        for content in (
            b"just text, renamed to photo.jpg",
            b"#EXTM3U\nfile:///etc/passwd\n",
            b"\xff\xd8\xff\xe0 not a real image",
            b"\x00\x00\x00\x18ftypmp42 not a real video",
            b"",
        ):
            with self.assertRaises(ReportError):
                self.add(content)
        self.assertEqual(list(self.uploads.iterdir()), [])

    def test_a_part_outside_the_video_gets_a_message(self) -> None:
        upload = self.add_film(2)
        for start, end in ((3, 4), (1, 1), (-1, 1)):
            with self.assertRaises(ReportError):
                media.cut(self.uploads, upload.upload_id, start, end)
        self.assertIn("ends at 2.0 s", media.cut(self.uploads, upload.upload_id, 1, 9).message)
        with self.assertRaisesRegex(ReportError, "Add it again"):
            media.cut(self.uploads, "../../secret", 0, 1)


class StartLineTests(MediaCase):
    def test_the_cut_follows_the_telemetry_of_the_chosen_driver(self) -> None:
        dataset = synthetic.qualifying()
        report, _ = build_report(dataset)
        explorer = Explorer(dataset, report)
        view = explorer.answer(View(kind="lap", start=60, end=170)).view
        upload = self.add_film(4)
        times = set()
        for driver in view.drivers:
            first, last = explorer.lap_moments(view, driver)
            times.add((first, last))
            line = 0.3
            self.assertLess(line + last, 4)
            ready = media.cut(self.uploads, upload.upload_id, line + first, line + last)
            video = self.uploads / ready.file
            self.assertAlmostEqual(shown_at(video), line + first, delta=0.1)
            self.assertAlmostEqual(shown_at(video, last=True), line + last, delta=0.1)
        self.assertEqual(len(times), 2)

    def test_the_start_line_needs_a_lap_and_one_of_its_drivers(self) -> None:
        dataset = synthetic.qualifying()
        report, _ = build_report(dataset)
        explorer = Explorer(dataset, report)
        for view, driver in ((View(kind="chart"), "NOR"), (View(kind="lap"), "XXX")):
            with self.assertRaises(ReportError):
                explorer.lap_moments(view, driver)


class ReportMediaTests(MediaCase):
    def setUp(self) -> None:
        super().setUp()
        self.dataset = synthetic.qualifying()
        self.written = write_report(self.dataset, self.root)
        self.explorer = Explorer(self.dataset, build_report(self.dataset)[0])
        self.view = View(kind="chart")

    def save(self, *items: Media | None) -> dict:
        drafts = [
            TakeawayDraft(text=f"Words {index}", view=self.view, media=item)
            for index, item in enumerate(items)
        ]
        return save_takeaways(self.explorer, self.written.path, drafts)

    def names(self) -> set[str]:
        return {path.name for path in (self.written.path / "media").glob("*")}

    def test_media_is_inside_the_page_and_next_to_the_markdown(self) -> None:
        ready = media.cut(self.uploads, self.add_film(1).upload_id, 0, 1)
        self.save(
            Media(file=ready.file, source=Source(author="A <b>fan</b>", link="https://example.org/1?a=1&b=2")),
            Media(file=self.add_picture().ready.file, source=OWN),
        )
        page = self.written.html.read_text(encoding="utf-8")
        videos = re.findall(r'src="data:video/mp4;base64,([^"]+)"', page)
        self.assertEqual(len(videos), 1)
        self.assertEqual(b64decode(videos[0]), (self.uploads / ready.file).read_bytes())
        self.assertIn("A &lt;b&gt;fan&lt;/b&gt;", page)
        self.assertIn('href="https://example.org/1?a=1&amp;b=2"', page)
        self.assertIn("Source: My own", page)
        self.assertNotIn("<iframe", page)
        self.assertEqual(re.findall(r'src="(?!data:)[^"]+', page), [])
        text = (self.written.path / "report.md").read_text(encoding="utf-8")
        self.assertIn(f"(media/{ready.file})", text)
        self.assertIn(r"Source: A \<b\>fan\</b\> (<https://example.org/1?a=1&b=2>)", text)
        self.assertEqual(len(self.names()), 3)

    def test_media_is_kept_until_the_takeaway_goes(self) -> None:
        item = Media(file=self.add_picture().ready.file, source=OWN)
        cut = media.cut(self.uploads, self.add_film(2).upload_id, 0.5, 1.5)
        clip = Media(file=cut.file, source=Source(author="Fan"), start=cut.start, end=cut.end)
        self.save(item, clip)
        for path in self.uploads.iterdir():
            path.unlink()
        again = write_report(self.dataset, self.root, theme="light")
        self.assertEqual(
            [kept["media"] for kept in again.summary["takeaways"]],
            [item.model_dump(), clip.model_dump()],
        )
        self.assertIn("data:video/mp4", again.html.read_text(encoding="utf-8"))
        self.save(None, clip)
        self.assertEqual(self.names(), {cut.file, cut.file.replace(".mp4", ".jpg")})
        self.save()
        self.assertFalse((self.written.path / "media").exists())

    def test_a_lost_file_does_not_lose_the_words(self) -> None:
        self.save(Media(file=self.add_picture().ready.file, source=OWN))
        for path in (self.written.path / "media").iterdir():
            path.unlink()
        summary = write_report(self.dataset, self.root).summary
        self.assertEqual(summary["takeaways"][0]["text"], "Words 0")
        self.assertIsNone(summary["takeaways"][0]["media"])

    def test_a_source_is_needed_and_links_are_safe(self) -> None:
        name = self.add_picture().ready.file
        before = self.written.html.read_text(encoding="utf-8")
        for source in (
            Source(),
            Source(author="  "),
            Source(author="Fan", link="javascript:alert(1)"),
            Source(author="Fan", link="http://example.org"),
            Source(author="Fan", link='https://example.org/">x'),
        ):
            with self.assertRaises(ReportError):
                self.save(Media(file=name, source=source))
        self.assertEqual(self.written.html.read_text(encoding="utf-8"), before)


if __name__ == "__main__":
    unittest.main()
