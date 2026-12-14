from __future__ import annotations

import json
from pathlib import Path

import pytest

import triathlon_data_platform.pipeline as pipeline_module
from triathlon_data_platform.config import Settings
from triathlon_data_platform.gold import build_gold
from triathlon_data_platform.pipeline import _promote, run_pipeline
from triathlon_data_platform.quality import DataQualityError


def test_pipeline_outputs_and_reconciliation(
    fixture_settings: Settings, pipeline_result: dict
) -> None:
    assert fixture_settings.bronze_path.is_file()
    assert fixture_settings.silver_path.is_file()
    assert fixture_settings.conflicts_path.is_file()
    assert fixture_settings.gold_db_path.is_file()
    assert pipeline_result["gold"]["fact_rows"] == 8
    assert pipeline_result["gold"]["participation_rows"] == 8
    assert pipeline_result["gold"]["finish_rate_rows"] == 7
    assert all(pipeline_result["gold"]["checks"].values())


def test_pipeline_is_idempotent(fixture_settings: Settings, pipeline_result: dict) -> None:
    second = run_pipeline(fixture_settings)
    assert second["manifest"]["row_count"] == pipeline_result["manifest"]["row_count"]
    assert second["silver"] == pipeline_result["silver"]
    assert second["gold"]["checks"] == pipeline_result["gold"]["checks"]


def test_failed_quality_run_preserves_previous_layers(
    fixture_csv: Path, fixture_csv_factory, tmp_path: Path
) -> None:
    settings = Settings.fixture(fixture_csv, tmp_path / "output")
    run_pipeline(settings)
    old_bronze = settings.bronze_path.read_bytes()
    old_silver = settings.silver_path.read_bytes()
    old_gold = settings.gold_db_path.read_bytes()

    invalid = fixture_csv_factory("invalid-rerun.csv", {"source": "invalid"})
    with pytest.raises(DataQualityError, match="source_domain"):
        run_pipeline(Settings.fixture(invalid, tmp_path / "output"))

    assert settings.bronze_path.read_bytes() == old_bronze
    assert settings.silver_path.read_bytes() == old_silver
    assert settings.gold_db_path.read_bytes() == old_gold
    report = json.loads((settings.quality_dir / "quality_report.json").read_text())
    assert "source_domain" in {rule["name"] for rule in report["hard_failures"]}


def test_failed_gold_check_preserves_previous_database(
    fixture_csv: Path, tmp_path: Path
) -> None:
    settings = Settings.fixture(fixture_csv, tmp_path / "output")
    run_pipeline(settings)
    old_database = settings.gold_db_path.read_bytes()
    old_reconciliation = (settings.gold_dir / "reconciliation.json").read_bytes()

    with pytest.raises(RuntimeError, match="Gold reconciliation failed"):
        build_gold(settings, 999_999)

    assert settings.gold_db_path.read_bytes() == old_database
    assert (settings.gold_dir / "reconciliation.json").read_bytes() == old_reconciliation


def test_gold_failure_is_written_to_quality_report(
    fixture_csv: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = Settings.fixture(fixture_csv, tmp_path / "output")
    run_pipeline(settings)
    old_database = settings.gold_db_path.read_bytes()

    def fail_gold(*args, **kwargs):
        raise RuntimeError("forced Gold failure")

    monkeypatch.setattr(pipeline_module, "build_gold", fail_gold)
    with pytest.raises(RuntimeError, match="forced Gold failure"):
        run_pipeline(settings)

    assert settings.gold_db_path.read_bytes() == old_database
    report = json.loads((settings.quality_dir / "quality_report.json").read_text())
    assert "gold_build" in {rule["name"] for rule in report["hard_failures"]}


def test_early_failure_preserves_data_and_writes_report(
    fixture_csv: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = Settings.fixture(fixture_csv, tmp_path / "output")
    run_pipeline(settings)
    old_database = settings.gold_db_path.read_bytes()

    def fail_bronze(*args, **kwargs):
        raise RuntimeError("forced Bronze failure")

    monkeypatch.setattr(pipeline_module, "build_bronze", fail_bronze)
    with pytest.raises(RuntimeError, match="forced Bronze failure"):
        run_pipeline(settings)

    assert settings.gold_db_path.read_bytes() == old_database
    report = json.loads((settings.quality_dir / "quality_report.json").read_text())
    assert "pipeline_error" in {rule["name"] for rule in report["hard_failures"]}


def test_promotion_failure_rolls_back(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    staged = tmp_path / "staged"
    output = tmp_path / "output"
    for layer in ("bronze", "silver"):
        for root, value in ((staged, "new"), (output, "old")):
            path = root / layer / "fixture" / "value.txt"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(value)

    real_replace = pipeline_module.os.replace

    def fail_silver(source, target):
        if Path(source) == staged / "silver" / "fixture":
            raise OSError("forced promotion failure")
        return real_replace(source, target)

    monkeypatch.setattr(pipeline_module.os, "replace", fail_silver)
    with pytest.raises(OSError, match="forced promotion failure"):
        _promote(staged, output, "fixture", ("bronze", "silver"))

    assert (output / "bronze" / "fixture" / "value.txt").read_text() == "old"
    assert (output / "silver" / "fixture" / "value.txt").read_text() == "old"
