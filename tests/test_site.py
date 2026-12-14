from __future__ import annotations

from pathlib import Path

from triathlon_data_platform.cli import build_parser
from triathlon_data_platform.config import Settings
from triathlon_data_platform.site import export_site


def test_export_site_is_interactive_and_aggregate_only(
    fixture_settings: Settings, pipeline_result: dict, tmp_path: Path
) -> None:
    index_path = export_site(fixture_settings.gold_db_path, tmp_path / "site")
    document = index_path.read_text(encoding="utf-8")

    assert "Interactive Triathlon Report" in document
    assert "Median finish · IM" in document
    assert "Median finish · HIM" in document
    assert 'id="chart-0"' in document
    assert document.count("plotly-graph-div") == 11
    assert '<script src="https://cdn.plot.ly' not in document
    assert "Top Stats" not in document
    assert "2024 IRONMAN Fixture" not in document
    assert "result_id" not in document


def test_export_site_cli() -> None:
    args = build_parser().parse_args(["export-site", "--output", "site"])
    assert args.command == "export-site"
    assert args.output == "site"
