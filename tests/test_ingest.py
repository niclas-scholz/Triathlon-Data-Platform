from __future__ import annotations

import csv
import json
from pathlib import Path

import polars as pl
import pytest

from triathlon_data_platform.config import SOURCE_COLUMNS, Settings
from triathlon_data_platform.ingest import build_bronze, md5_file, validate_source


def test_bronze_manifest_and_schema(fixture_csv: Path, tmp_path: Path) -> None:
    settings = Settings.fixture(fixture_csv, tmp_path)
    bronze_path, manifest = build_bronze(settings)

    assert manifest["row_count"] == 10
    assert manifest["source"]["md5"] == md5_file(fixture_csv)
    assert tuple(manifest["source"]["columns"]) == SOURCE_COLUMNS
    assert bronze_path.is_file()

    frame = pl.read_parquet(bronze_path)
    assert frame.height == 10
    assert {"source_row_number", "raw_row_hash", "ingest_run_id", "dataset_version"} <= set(
        frame.columns
    )
    assert frame["source_row_number"].min() == 2
    assert frame["source_row_number"].max() == 11


def test_schema_mismatch_is_rejected(fixture_csv: Path, tmp_path: Path) -> None:
    broken = tmp_path / "broken.csv"
    with fixture_csv.open(newline="", encoding="utf-8") as source:
        rows = list(csv.reader(source))
    rows[0] = rows[0][:-1]
    for row in rows[1:]:
        row.pop()
    with broken.open("w", newline="", encoding="utf-8") as target:
        csv.writer(target).writerows(rows)

    settings = Settings.fixture(broken, tmp_path / "output")
    with pytest.raises(ValueError, match="Schema mismatch"):
        validate_source(broken, settings)


def test_manifest_is_valid_json(fixture_csv: Path, tmp_path: Path) -> None:
    settings = Settings.fixture(fixture_csv, tmp_path)
    build_bronze(settings)
    manifest = json.loads((settings.bronze_dir / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["dataset_version"] == "fixture"
    assert manifest["doi"] == "10.5281/zenodo.23421027"
