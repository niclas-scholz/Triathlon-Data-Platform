"""Command-line interface for the local triathlon data platform."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .config import Settings
from .pipeline import run_pipeline


def _run(args: argparse.Namespace) -> None:
    if args.fixture:
        settings = Settings.fixture(Path(args.input), Path(args.output_dir))
    else:
        settings = Settings(
            input_path=Path(args.input).resolve() if args.input else Settings.default().input_path,
            output_root=Path(args.output_dir).resolve()
            if args.output_dir
            else Settings.default().output_root,
        )
    result = run_pipeline(settings)
    print(json.dumps(result, indent=2, sort_keys=True))


def _quality(args: argparse.Namespace) -> None:
    path = (
        Path(args.report)
        if args.report
        else Settings.default().quality_dir / "quality_report.json"
    )
    report = json.loads(path.read_text(encoding="utf-8"))
    print(json.dumps(report, indent=2, sort_keys=True))
    if report["hard_failures"]:
        raise SystemExit(1)


def _dashboard(args: argparse.Namespace) -> None:
    gold_db = Path(args.gold_db) if args.gold_db else Settings.default().gold_db_path
    if not gold_db.is_file():
        raise FileNotFoundError(f"Gold database not found: {gold_db}. Run 'tdp run' first.")
    from .dashboard import create_app

    app = create_app(gold_db)
    app.run(host=args.host, port=args.port, debug=False)


def _export_site(args: argparse.Namespace) -> None:
    from .site import export_site

    gold_db = Path(args.gold_db) if args.gold_db else Settings.default().gold_db_path
    index_path = export_site(gold_db, Path(args.output))
    print(f"Static report written to {index_path}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="tdp", description="Local triathlon data platform")
    subparsers = parser.add_subparsers(dest="command", required=True)

    run = subparsers.add_parser("run", help="Run Bronze -> Silver -> Gold")
    run.add_argument("--input", help="Input CSV path")
    run.add_argument("--output-dir", help="Generated data root")
    run.add_argument(
        "--fixture", action="store_true", help="Disable fixed source checksum/row-count checks"
    )
    run.set_defaults(func=_run)

    quality = subparsers.add_parser("quality", help="Print the latest quality report")
    quality.add_argument("--report", help="Path to quality_report.json")
    quality.set_defaults(func=_quality)

    dashboard = subparsers.add_parser("dashboard", help="Start the local Dash dashboard")
    dashboard.add_argument("--gold-db", help="Path to triathlon.duckdb")
    dashboard.add_argument("--host", default="127.0.0.1")
    dashboard.add_argument("--port", type=int, default=8050)
    dashboard.set_defaults(func=_dashboard)

    export_site = subparsers.add_parser(
        "export-site", help="Export an aggregate Plotly report for GitHub Pages"
    )
    export_site.add_argument("--gold-db", help="Path to triathlon.duckdb")
    export_site.add_argument("--output", default="site", help="Output directory")
    export_site.set_defaults(func=_export_site)
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
