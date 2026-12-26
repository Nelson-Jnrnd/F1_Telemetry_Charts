"""Command line interface for f1-telemetry-charts."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import webbrowser
from pathlib import Path
from threading import Timer
from typing import Sequence

from f1_telemetry_charts.analysis.orchestrator import run_analysis
from f1_telemetry_charts.config.loader import load_config
from f1_telemetry_charts.config.validation import ConfigValidationError
from f1_telemetry_charts.data import DataGatewayError
from f1_telemetry_charts.session_report import ReportError, write_report
from f1_telemetry_charts.session_report.loading import (
    DEFAULT_CACHE,
    DEFAULT_REPORTS,
    load_file,
    load_session,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="f1tc",
        description="F1 session reports and charts.",
    )
    subparsers = parser.add_subparsers(dest="command")

    config_parser = subparsers.add_parser(
        "config",
        help="Configuration utilities.",
    )
    config_subparsers = config_parser.add_subparsers(dest="config_command")
    validate_parser = config_subparsers.add_parser(
        "validate",
        help="Validate a framework configuration file.",
    )
    validate_parser.add_argument("path", type=Path, help="Configuration file path.")
    validate_parser.add_argument(
        "--json",
        action="store_true",
        help="Print a machine-readable validation result.",
    )

    generate_parser = subparsers.add_parser(
        "generate",
        help="Generate a chart package from a configuration file.",
    )
    generate_parser.add_argument("path", type=Path, help="Configuration file path.")
    generate_parser.add_argument(
        "--json",
        action="store_true",
        help="Print a machine-readable generation result.",
    )

    report_parser = subparsers.add_parser(
        "report",
        help="Build a complete report for one or more sessions.",
        description="Example: f1tc report 2024 Bahrain FP2 Q R",
    )
    report_parser.add_argument("season", type=int, nargs="?", help="Season, such as 2024.")
    report_parser.add_argument("event", nargs="?", help="Event name, such as Bahrain.")
    report_parser.add_argument(
        "sessions",
        nargs="*",
        metavar="session",
        help="FP1, FP2, FP3, SQ, S, Q or R. The default is R.",
    )
    report_parser.add_argument(
        "--drivers",
        nargs="+",
        default=[],
        metavar="CODE",
        help="Drivers for the detailed comparisons, such as VER NOR. The default is the top finishers.",
    )
    report_parser.add_argument("--theme", choices=["dark", "light"], default="dark")
    report_parser.add_argument("--output", type=Path, default=DEFAULT_REPORTS)
    report_parser.add_argument("--cache-dir", type=Path, default=DEFAULT_CACHE)
    report_parser.add_argument(
        "--offline", action="store_true", help="Use only data that is already cached."
    )
    report_parser.add_argument(
        "--file", type=Path, help="Read a normalized session JSON file instead of FastF1."
    )
    report_parser.add_argument(
        "--open", action="store_true", help="Open each report in the browser."
    )
    report_parser.add_argument("--json", action="store_true", help="Print the result as JSON.")

    subparsers.add_parser(
        "login",
        help="Sign in to a Formula 1 account, which most seasons now need.",
    )

    app_parser = subparsers.add_parser("app", help="Start the local application.")
    app_parser.add_argument("--host", default="127.0.0.1", help="Bind host.")
    app_parser.add_argument("--port", type=int, default=8000, help="Bind port.")
    app_parser.add_argument("--reports", type=Path, default=DEFAULT_REPORTS)
    app_parser.add_argument(
        "--no-browser", action="store_true", help="Do not open a browser automatically."
    )

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "config" and args.config_command == "validate":
        return _validate_config_command(args.path, json_output=args.json)
    if args.command == "generate":
        return _generate_command(args.path, json_output=args.json)
    if args.command == "report":
        if args.file is None and (args.season is None or args.event is None):
            parser.error("report needs a season and an event, for example: f1tc report 2024 Bahrain R")
        return _report_command(args)
    if args.command == "login":
        return _login_command()
    if args.command == "app":
        return _app_command(args)

    parser.print_help()
    return 0


def _generate_command(path: Path, *, json_output: bool) -> int:
    try:
        config = load_config(path)
        result = run_analysis(config)
    except ConfigValidationError as exc:
        if json_output:
            print(
                json.dumps(
                    {
                        "status": "invalid",
                        "errors": [issue.to_dict() for issue in exc.issues],
                    },
                    indent=2,
                    sort_keys=True,
                )
            )
        else:
            print("Configuration is invalid.")
            for issue in exc.issues:
                print(f"- {issue.path}: {issue.message}")
        return 1
    except Exception as exc:
        if json_output:
            print(json.dumps({"status": "failed", "errors": [str(exc)]}, indent=2))
        else:
            print(f"Generation failed: {exc}")
        return 1

    payload = {
        "status": result.status,
        "output_dir": str(result.output_dir),
        "manifest_path": str(result.manifest_path),
    }
    if json_output:
        print(json.dumps(payload, indent=2, sort_keys=True))
    else:
        print(f"Generation status: {result.status}")
        print(f"Output directory: {result.output_dir}")
        print(f"Manifest: {result.manifest_path}")
    return 0 if result.status in {"succeeded", "partially_succeeded"} else 1


def _report_command(args: argparse.Namespace) -> int:
    """Build every requested session, even when one of them fails."""

    # Messages go to stderr so that --json output stays clean.
    def say(message: str) -> None:
        print(f"  {message}", file=sys.stderr)

    results: list[dict] = []
    for name in [str(args.file)] if args.file else args.sessions or ["R"]:
        label = name if args.file else f"{args.season} {args.event} {name}"
        print(label, file=sys.stderr)
        try:
            if args.file:
                dataset = load_file(args.file)
            else:
                say("Loading the session. The first time takes a minute or two.")
                dataset = load_session(
                    args.season,
                    args.event,
                    name,
                    cache_dir=args.cache_dir,
                    offline=args.offline,
                )
            written = write_report(
                dataset, args.output, focus=args.drivers, theme=args.theme, progress=say
            )
        except (DataGatewayError, ReportError) as exc:
            print(f"  Failed: {exc}", file=sys.stderr)
            results.append({"session": label, "status": "failed", "error": str(exc)})
            continue
        results.append(
            {"session": label, "status": "done", "path": str(written.html), **written.summary}
        )
        if not args.json:
            print(written.html)
        if args.open:
            webbrowser.open(written.html.resolve().as_uri())
    if args.json:
        print(json.dumps(results, indent=2, ensure_ascii=False))
    return 1 if any(item["status"] == "failed" for item in results) else 0


def _login_command() -> int:
    """Let FastF1 ask for the account. It stores a token, not the password."""

    command = [sys.executable, "-m", "fastf1", "auth", "f1tv", "--authenticate"]
    return subprocess.run(command, check=False).returncode


def _app_command(args: argparse.Namespace) -> int:
    import uvicorn

    from f1_telemetry_charts.ui.server import create_app

    url = f"http://{args.host}:{args.port}"
    print(f"F1 Telemetry Charts: {url}")
    # Without a sign-in, FastF1 would ask for a password in this window while the
    # page waits. No input makes it fail at once, and the page says what to do.
    sys.stdin = open(os.devnull, encoding="utf-8")
    if not args.no_browser:
        Timer(1.0, webbrowser.open, [url]).start()
    uvicorn.run(
        create_app(reports_dir=args.reports), host=args.host, port=args.port, log_level="warning"
    )
    return 0


def _validate_config_command(path: Path, *, json_output: bool) -> int:
    try:
        config = load_config(path)
    except ConfigValidationError as exc:
        if json_output:
            print(
                json.dumps(
                    {
                        "status": "invalid",
                        "errors": [issue.to_dict() for issue in exc.issues],
                    },
                    indent=2,
                    sort_keys=True,
                )
            )
        else:
            print("Configuration is invalid.")
            for issue in exc.issues:
                print(f"- {issue.path}: {issue.message}")
        return 1

    result = {
        "status": "valid",
        "schema_version": config.schema_version,
        "recipes": [recipe.recipe_id for recipe in config.recipes],
        "output_dir": str(config.output_dir),
    }
    if json_output:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print("Configuration is valid.")
        print(f"Schema version: {config.schema_version}")
        print(f"Recipes: {', '.join(result['recipes'])}")
        print(f"Output directory: {result['output_dir']}")
    return 0
