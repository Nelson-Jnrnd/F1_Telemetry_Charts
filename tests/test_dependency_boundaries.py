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

    def test_session_report_does_not_import_ui_network_or_language_model_code(self) -> None:
        imports: set[str] = set()
        for path in Path("src/f1_telemetry_charts/session_report").glob("*.py"):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node, ast.ImportFrom) and node.module:
                    imports.add(node.module)
                elif isinstance(node, ast.Import):
                    imports.update(alias.name for alias in node.names)
        forbidden = ("fastapi", "requests", "f1_telemetry_charts.ui", "f1_telemetry_charts.llm")
        self.assertEqual(set(), {name for name in imports if name.startswith(forbidden)})

if __name__ == "__main__":
    unittest.main()
