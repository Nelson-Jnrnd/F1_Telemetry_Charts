from __future__ import annotations

import io
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from f1_telemetry_charts import cli
from f1_telemetry_charts.data import DataGatewayError
from tests import synthetic


class CliTests(unittest.TestCase):
    def test_module_help_succeeds(self) -> None:
        completed = subprocess.run(
            [sys.executable, "-m", "f1_telemetry_charts", "--help"],
            check=False,
            capture_output=True,
            text=True,
        )

        self.assertEqual(completed.returncode, 0)
        self.assertIn("F1 session reports and charts.", completed.stdout)

    def test_config_validate_json_succeeds(self) -> None:
        completed = subprocess.run(
            [
                sys.executable,
                "-m",
                "f1_telemetry_charts",
                "config",
                "validate",
                "configs/bahrain-race.toml",
                "--json",
            ],
            check=False,
            capture_output=True,
            text=True,
        )

        self.assertEqual(completed.returncode, 0, completed.stderr)
        payload = json.loads(completed.stdout)
        self.assertEqual(payload["status"], "valid")
        self.assertEqual(payload["schema_version"], 1)
        self.assertIn("lap_time_delta", payload["recipes"])

    def test_generate_json_succeeds_with_fixture_config(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            config_path = Path(temp_dir) / "config.toml"
            config_path.write_text(
                f"""
schema_version = 1
project_id = "cli-test"
output_dir = "{Path(temp_dir).as_posix()}"

[session]
season = 2023
event = "Bahrain Grand Prix"
session = "Race"

[driver_selection]
drivers = ["VER", "PER"]

[data_cache]
fixture_path = "tests/fixtures/2023_bahrain_race_dataset.json"

[[recipes]]
recipe_id = "lap_time_delta"
""".strip(),
                encoding="utf-8",
            )

            completed = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "f1_telemetry_charts",
                    "generate",
                    str(config_path),
                    "--json",
                ],
                check=False,
                capture_output=True,
                text=True,
            )

            self.assertEqual(completed.returncode, 0, completed.stderr)
            payload = json.loads(completed.stdout)
            self.assertEqual(payload["status"], "succeeded")
            self.assertTrue(Path(payload["manifest_path"]).exists())

    def test_report_builds_a_readable_folder_from_a_session_file(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            completed = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "f1_telemetry_charts",
                    "report",
                    "--file",
                    "tests/fixtures/2023_bahrain_race_dataset.json",
                    "--output",
                    temp_dir,
                    "--json",
                ],
                check=False,
                capture_output=True,
                text=True,
            )

            self.assertEqual(completed.returncode, 0, completed.stderr)
            [result] = json.loads(completed.stdout)
            self.assertEqual(result["status"], "done")
            self.assertTrue(Path(result["path"]).is_file())

    def test_report_continues_after_a_session_that_cannot_be_loaded(self) -> None:
        def load(season, event, session, **_):
            if session == "FP2":
                raise DataGatewayError("no such session")
            return synthetic.race()

        output, errors = io.StringIO(), io.StringIO()
        with (
            tempfile.TemporaryDirectory() as temp_dir,
            patch.object(cli, "load_session", load),
            redirect_stdout(output),
            redirect_stderr(errors),
        ):
            code = cli.main(
                ["report", "2025", "Test", "FP2", "R", "--output", temp_dir, "--json"]
            )

        self.assertEqual(code, 1)
        results = json.loads(output.getvalue())
        self.assertEqual([item["status"] for item in results], ["failed", "done"])
        self.assertIn("no such session", errors.getvalue())

    def test_login_hands_over_to_the_fastf1_sign_in(self) -> None:
        with patch("f1_telemetry_charts.cli.subprocess.run") as run:
            run.return_value.returncode = 1
            self.assertEqual(cli.main(["login"]), 1)
        self.assertEqual(run.call_args.args[0][1:3], ["-m", "fastf1"])

    def test_report_without_an_event_explains_the_usage(self) -> None:
        errors = io.StringIO()
        with redirect_stderr(errors), self.assertRaises(SystemExit) as raised:
            cli.main(["report", "2025"])

        self.assertEqual(raised.exception.code, 2)
        self.assertIn("f1tc report 2024 Bahrain R", errors.getvalue())


if __name__ == "__main__":
    unittest.main()
