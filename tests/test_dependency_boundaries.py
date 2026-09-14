from __future__ import annotations

import json
import ast
from pathlib import Path
import subprocess
import sys
import unittest


class DependencyBoundaryTests(unittest.TestCase):
    def test_core_import_does_not_import_fastapi(self) -> None:
        completed = subprocess.run(
            [
                sys.executable,
                "-c",
                (
                    "import json, sys; import f1_telemetry_charts; "
                    "print(json.dumps({'fastapi': 'fastapi' in sys.modules, "
                    "'ui': 'f1_telemetry_charts.ui.server' in sys.modules}))"
                ),
            ],
            check=False,
            capture_output=True,
            text=True,
        )

        self.assertEqual(completed.returncode, 0, completed.stderr)
        payload = json.loads(completed.stdout)
        self.assertFalse(payload["fastapi"])
        self.assertFalse(payload["ui"])

    def test_weekend_composer_does_not_import_source_data_or_analytics(self) -> None:
        source = Path("src/f1_telemetry_charts/analysis/weekend.py").read_text(encoding="utf-8")
        imports = {
            node.module
            for node in ast.walk(ast.parse(source))
            if isinstance(node, ast.ImportFrom) and node.module
        }
        forbidden = {
            value
            for value in imports
            if value.startswith("f1_telemetry_charts.data")
            or value.startswith("f1_telemetry_charts.recipes")
            or value in {
                "f1_telemetry_charts.analysis.practice",
                "f1_telemetry_charts.analysis.qualifying",
                "f1_telemetry_charts.analysis.publication",
            }
        }
        self.assertEqual(set(), forbidden)

    def test_investigation_core_does_not_import_ui_llm_data_or_recipes(self) -> None:
        root = Path("src/f1_telemetry_charts/analysis/investigations")
        imports: set[str] = set()
        for path in root.glob("*.py"):
            source = path.read_text(encoding="utf-8")
            imports.update(
                node.module
                for node in ast.walk(ast.parse(source))
                if isinstance(node, ast.ImportFrom) and node.module
            )
        forbidden_prefixes = (
            "fastapi",
            "f1_telemetry_charts.ui",
            "f1_telemetry_charts.llm",
            "f1_telemetry_charts.data",
            "f1_telemetry_charts.recipes",
        )
        self.assertEqual(
            set(),
            {value for value in imports if value.startswith(forbidden_prefixes)},
        )

    def test_planning_does_not_import_network_fastf1_ui_llm_or_renderers(self) -> None:
        root = Path("src/f1_telemetry_charts/analysis/investigations")
        imports: set[str] = set()
        for name in (
            "planning_models.py",
            "capabilities.py",
            "planner.py",
            "plan_persistence.py",
        ):
            source = (root / name).read_text(encoding="utf-8")
            tree = ast.parse(source)
            imports.update(
                node.module
                for node in ast.walk(tree)
                if isinstance(node, ast.ImportFrom) and node.module
            )
            imports.update(
                alias.name
                for node in ast.walk(tree)
                if isinstance(node, ast.Import)
                for alias in node.names
            )
        forbidden_prefixes = (
            "fastf1",
            "requests",
            "httpx",
            "fastapi",
            "f1_telemetry_charts.ui",
            "f1_telemetry_charts.llm",
            "f1_telemetry_charts.recipes",
            "f1_telemetry_charts.renderers",
            "f1_telemetry_charts.data",
        )
        self.assertEqual(
            set(),
            {value for value in imports if value.startswith(forbidden_prefixes)},
        )


if __name__ == "__main__":
    unittest.main()
