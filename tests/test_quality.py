from __future__ import annotations

import json
from pathlib import Path

import polars as pl
import pytest

from triathlon_data_platform.config import Settings
from triathlon_data_platform.pipeline import run_pipeline
from triathlon_data_platform.quality import DataQualityError


def test_quality_report_and_duplicate_policy(
    fixture_settings: Settings, pipeline_result: dict
) -> None:
    assert pipeline_result["silver"]["input_rows"] == 10
    assert pipeline_result["silver"]["exact_duplicates_removed"] == 1
    assert pipeline_result["silver"]["conflict_rows"] == 1
    assert pipeline_result["silver"]["primary_rows"] == 8
    assert pipeline_result["silver"]["primary_result_id_unique"] is True
    assert pipeline_result["silver"]["primary_natural_key_unique"] is True

    report = json.loads(
        (fixture_settings.quality_dir / "quality_report.json").read_text(encoding="utf-8")
    )
    assert report["hard_failures"] == []
    assert all(pipeline_result["gold"]["checks"].values())


def test_country_names_resolve_to_iso_codes(
    fixture_settings: Settings, pipeline_result: dict
) -> None:
    silver = pl.read_parquet(fixture_settings.silver_path)
    us = silver.filter(pl.col("country") == "United States")
    uk = silver.filter(pl.col("country") == "UK")

    assert set(us["country_display"]) == {"US"}
    assert set(us["country_key"]) == {"US"}
    assert set(uk["country_display"]) == {"GB"}
    assert set(uk["country_key"]) == {"GB"}
    assert all(
        len(value) == 2 or value == "Unknown"
        for value in silver["country_display"].unique().to_list()
    )


def test_invalid_source_domain_blocks_pipeline(fixture_csv_factory, tmp_path: Path) -> None:
    invalid = fixture_csv_factory("invalid.csv", {"source": "invalid"})
    settings = Settings.fixture(invalid, tmp_path / "output")
    with pytest.raises(DataQualityError, match="source_domain"):
        run_pipeline(settings)


def test_negative_times_become_null(fixture_csv_factory, tmp_path: Path) -> None:
    source = fixture_csv_factory(
        "negative.csv", {"t1_sec": "-288338", "t2_sec": "-4619000"}
    )
    settings = Settings.fixture(source, tmp_path / "output")
    result = run_pipeline(settings)
    assert result["silver"]["non_positive_time_values"] >= 2

    silver = pl.read_parquet(settings.silver_path)
    bad = silver.filter(pl.col("source_row_number") == 2)
    assert bad["t1_sec"].item() is None
    assert bad["t2_sec"].item() is None
    assert not bad["has_t1"].item()
    assert not bad["split_complete"].item()
    assert silver.filter(pl.col("source_row_number") == 3)["is_primary"].item()


@pytest.mark.parametrize(
    ("column", "value"),
    [("overall_sec", "3000000000"), ("swim_distance_km", "1e100")],
)
def test_out_of_range_numbers_block_pipeline(
    fixture_csv_factory, tmp_path: Path, column: str, value: str
) -> None:
    source = fixture_csv_factory("overflow.csv", {column: value})
    settings = Settings.fixture(source, tmp_path / "output")
    with pytest.raises(DataQualityError, match="numeric_parse_errors"):
        run_pipeline(settings)


@pytest.mark.parametrize("value", ["not-a-year", ""])
def test_invalid_year_is_reported(fixture_csv_factory, tmp_path: Path, value: str) -> None:
    source = fixture_csv_factory("bad-year.csv", {"race_year": value})
    settings = Settings.fixture(source, tmp_path / "output")
    with pytest.raises(DataQualityError, match="year_range"):
        run_pipeline(settings)


def test_unknown_finish_status_blocks_pipeline(fixture_csv_factory, tmp_path: Path) -> None:
    source = fixture_csv_factory("bad-status.csv", {"finish_status": "FINISHED"})
    settings = Settings.fixture(source, tmp_path / "output")
    with pytest.raises(DataQualityError, match="finish_status_domain"):
        run_pipeline(settings)
