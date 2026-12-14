from __future__ import annotations

import csv
from pathlib import Path

import pytest

from triathlon_data_platform.config import PROJECT_ROOT, Settings
from triathlon_data_platform.pipeline import run_pipeline


@pytest.fixture(scope="session")
def fixture_csv() -> Path:
    return PROJECT_ROOT / "tests" / "fixtures" / "synthetic_results.csv"


@pytest.fixture(scope="session")
def fixture_settings(tmp_path_factory: pytest.TempPathFactory) -> Settings:
    output = tmp_path_factory.mktemp("triathlon-pipeline")
    return Settings.fixture(PROJECT_ROOT / "tests" / "fixtures" / "synthetic_results.csv", output)


@pytest.fixture
def fixture_csv_factory(tmp_path: Path, fixture_csv: Path):
    def make(name: str, changes: dict[str, str]) -> Path:
        with fixture_csv.open(newline="", encoding="utf-8") as source:
            rows = list(csv.DictReader(source))
        rows[0].update(changes)
        path = tmp_path / name
        with path.open("w", newline="", encoding="utf-8") as target:
            writer = csv.DictWriter(target, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        return path

    return make


@pytest.fixture(scope="session")
def pipeline_result(fixture_settings: Settings) -> dict:
    return run_pipeline(fixture_settings)
