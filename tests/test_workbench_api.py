from __future__ import annotations

import io
import tempfile
import time
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from fastapi.testclient import TestClient
from PIL import Image

from f1_telemetry_charts import social
from f1_telemetry_charts.data import DataGatewayError
from f1_telemetry_charts.ui.server import create_app
from tests import synthetic
from tests.test_media import film


class ReportApiTests(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.loads: list[tuple[int, str, str]] = []
        self.client = TestClient(
            create_app(reports_dir=self.root / "reports", session_loader=self._load)
        )

    def _load(self, season: int, event: str, session: str):
        self.loads.append((season, event, session))
        if session == "FP1":
            raise DataGatewayError("FastF1 could not load this session.")
        return synthetic.qualifying()

    def _run(self, **changes) -> dict:
        request = {"season": 2025, "event": "Test Grand Prix", "session": "Q", **changes}
        started = self.client.post("/api/reports", json=request)
        self.assertEqual(started.status_code, 202, started.text)
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            job = self.client.get(f"/api/reports/jobs/{started.json()['job_id']}").json()
            if job["status"] != "running":
                return job
            time.sleep(0.05)
        self.fail("The report did not finish.")

    def test_report_can_be_generated_listed_read_and_downloaded(self) -> None:
        job = self._run()

        self.assertEqual(job["status"], "done", job["message"])
        report_id = job["report"]["report_id"]
        listed = self.client.get("/api/reports").json()
        self.assertEqual([item["report_id"] for item in listed], [report_id])
        page = self.client.get(f"/api/reports/{report_id}/files/report.html")
        self.assertEqual(page.status_code, 200)
        self.assertIn("Test Grand Prix 2025", page.text)
        download = self.client.get(f"/api/reports/{report_id}/download")
        names = zipfile.ZipFile(io.BytesIO(download.content)).namelist()
        self.assertIn(f"{report_id}/report.html", names)
        self.assertTrue(any(name.endswith(".png") for name in names))

    def test_second_report_of_a_session_does_not_load_it_again(self) -> None:
        self._run()
        job = self._run(drivers=["LEC", "HAM"], theme="light")

        self.assertEqual(job["status"], "done", job["message"])
        self.assertEqual(job["report"]["focus"], ["LEC", "HAM"])
        self.assertEqual(len(self.loads), 1)

    def test_failures_reach_the_user_as_a_message(self) -> None:
        self.assertEqual(self._run(session="FP1")["message"], "FastF1 could not load this session.")
        unknown = self._run(drivers=["XXX"])
        self.assertEqual(unknown["status"], "failed")
        self.assertIn("Not in this session: XXX", unknown["message"])
        self.assertEqual(self.client.get("/api/reports").json(), [])

    def test_a_takeaway_goes_from_a_view_into_the_report(self) -> None:
        report_id = self._run()["report"]["report_id"]
        address = f"/api/reports/{report_id}"
        options = self.client.get(f"{address}/explore").json()
        self.assertEqual(options["views"][0]["kind"], "lap")
        answer = self.client.post(f"{address}/explore", json={"kind": "lap"}).json()
        self.assertTrue(answer["text"])
        saved = self.client.put(
            f"{address}/takeaways",
            json={"takeaways": [{"text": "NOR was better there", "view": answer["view"]}]},
        )
        self.assertEqual(saved.status_code, 200, saved.text)
        self.assertEqual(saved.json()["takeaways"][0]["text"], "NOR was better there")
        page = self.client.get(f"{address}/files/report.html").text
        self.assertIn("NOR was better there", page)
        self.assertEqual(len(self.loads), 1)

    def test_a_view_that_cannot_be_answered_gets_a_message(self) -> None:
        address = f"/api/reports/{self._run()['report']['report_id']}"
        refused = self.client.post(f"{address}/explore", json={"kind": "pace"})
        self.assertEqual(refused.status_code, 422)
        self.assertIn("not available", refused.json()["detail"])
        self.assertEqual(self.client.get("/api/reports/missing/explore").status_code, 404)
        self.assertEqual(
            self.client.put(
                f"{address}/takeaways", json={"takeaways": [{"text": "", "view": {"kind": "lap"}}]}
            ).status_code,
            422,
        )

    def _upload(self, address: str, content: bytes, kind: str = "application/octet-stream"):
        return self.client.post(f"{address}/media", content=content, headers={"Content-Type": kind})

    def test_a_file_goes_from_the_analyst_into_the_report(self) -> None:
        address = f"/api/reports/{self._run()['report']['report_id']}"
        sent = self._upload(address, film(self.root / "film.mp4").read_bytes()).json()
        self.assertEqual((sent["kind"], sent["ready"]), ("video", None))
        cutting = f"{address}/media/{sent['upload_id']}/cut"
        by_time = self.client.post(cutting, json={"start": 1, "end": 2})
        self.assertEqual(by_time.status_code, 200, by_time.text)
        view = {"kind": "lap", "start": 60, "end": 170}
        view = self.client.post(f"{address}/explore", json=view).json()["view"]
        by_line = self.client.post(
            cutting, json={"line": 0.3, "driver": view["drivers"][0], "view": view}
        )
        self.assertEqual(by_line.status_code, 200, by_line.text)
        ready = by_line.json()
        self.assertGreater(ready["start"], 0.3)
        self.assertEqual(self.client.get(f"{address}/media/{ready['file']}").status_code, 200)
        item = {"file": ready["file"], "source": {"own": True}}
        saved = self.client.put(
            f"{address}/takeaways",
            json={"takeaways": [{"text": "Seen here", "view": view, "media": item}]},
        )
        self.assertEqual(saved.status_code, 200, saved.text)
        self.assertEqual(self.client.delete(f"{address}/media/{ready['file']}").status_code, 204)
        self.assertEqual(self.client.get(f"{address}/media/{ready['file']}").status_code, 200)
        self.assertIn("data:video/mp4", self.client.get(f"{address}/files/report.html").text)

    def test_media_problems_get_a_message(self) -> None:
        address = f"/api/reports/{self._run()['report']['report_id']}"
        refused = self._upload(address, b"text")
        self.assertEqual(refused.status_code, 422)
        self.assertIn("JPEG", refused.json()["detail"])
        self.assertEqual(self._upload(address, b"text", "text/plain").status_code, 415)
        with mock.patch("f1_telemetry_charts.session_report.media.MAX_UPLOAD_BYTES", 10):
            self.assertEqual(self._upload(address, b"x" * 11).status_code, 413)
        self.assertEqual(list((self.root / "reports" / ".media").iterdir()), [])
        gone = f"{address}/media/{'0' * 12}"
        self.assertEqual(self.client.post(f"{gone}/cut", json={"start": 0, "end": 1}).status_code, 422)
        self.assertEqual(self.client.post(f"{gone}/cut", json={}).status_code, 422)
        self.assertEqual(self.client.get(f"{gone}.mp4").status_code, 404)
        unsaved = {"file": f"{'0' * 12}.jpg", "source": {"own": True}}
        saving = self.client.put(
            f"{address}/takeaways",
            json={"takeaways": [{"text": "Words", "view": {"kind": "lap"}, "media": unsaved}]},
        )
        self.assertIn("Add it again", saving.json()["detail"])

    def test_an_image_can_be_removed_before_it_is_saved(self) -> None:
        address = f"/api/reports/{self._run()['report']['report_id']}"
        buffer = io.BytesIO()
        Image.new("RGB", (8, 8)).save(buffer, "PNG")
        name = self._upload(address, buffer.getvalue()).json()["ready"]["file"]
        self.assertEqual(self.client.get(f"{address}/media/{name}").status_code, 200)
        self.client.delete(f"{address}/media/{name}")
        self.assertEqual(self.client.get(f"{address}/media/{name}").status_code, 404)

    def test_the_networks_are_searched_for_the_session_of_the_report(self) -> None:
        address = f"/api/reports/{self._run()['report']['report_id']}"
        answer = social.Search("TestGP", [], [], [("Reddit", "https://example.org")])
        with mock.patch.object(social, "search", return_value=answer) as asked:
            reply = self.client.post(f"{address}/media/search", json={"words": None})
        self.assertEqual(reply.status_code, 200, reply.text)
        self.assertEqual(reply.json()["words"], "TestGP")
        self.assertEqual(asked.call_args.args[:2], (2025, "Test Grand Prix"))

    def test_files_outside_a_report_are_not_served(self) -> None:
        report_id = self._run()["report"]["report_id"]
        (self.root / "secret.txt").write_text("secret", encoding="utf-8")
        for path in (
            f"/api/reports/{report_id}/files/%2e%2e/%2e%2e/secret.txt",
            "/api/reports/%2e%2e/files/secret.txt",
            "/api/reports/missing/files/report.html",
        ):
            self.assertEqual(self.client.get(path).status_code, 404, path)


if __name__ == "__main__":
    unittest.main()
