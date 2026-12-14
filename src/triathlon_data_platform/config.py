"""Dataset contract and runtime configuration."""

from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
PACKAGE_ROOT = Path(__file__).resolve().parent
GOLD_SQL_DIR = PACKAGE_ROOT / "sql" / "gold"
ASSETS_DIR = PACKAGE_ROOT / "assets"
DATASET_VERSION = "4.0.0"
DATASET_DOI = "10.5281/zenodo.23421027"
DATASET_FILENAME = "ironman_dataset_deidentified.csv"
EXPECTED_MD5 = "e72f60e8412dc2dc85b81200ea338bd4"
EXPECTED_ROWS = 3_632_230

SOURCE_COLUMNS = (
    "bib",
    "country",
    "country_iso2",
    "age_group",
    "event_name",
    "event_id",
    "swim_sec",
    "t1_sec",
    "bike_sec",
    "t2_sec",
    "run_sec",
    "overall_sec",
    "finish_status",
    "rank_overall",
    "rank_gender",
    "rank_group",
    "swim_rank",
    "bike_rank",
    "run_rank",
    "awa_points",
    "swim_distance_km",
    "bike_distance_km",
    "run_distance_km",
    "total_distance_km",
    "race_type",
    "race_year",
    "source",
)

TIME_COLUMNS = ("swim_sec", "t1_sec", "bike_sec", "t2_sec", "run_sec", "overall_sec")
SPLIT_COLUMNS = ("swim_sec", "t1_sec", "bike_sec", "t2_sec", "run_sec")
RANK_COLUMNS = ("rank_overall", "rank_gender", "rank_group", "swim_rank", "bike_rank", "run_rank")
INTEGER_COLUMNS = ("bib", *TIME_COLUMNS, *RANK_COLUMNS, "awa_points", "race_year")
FLOAT_COLUMNS = ("swim_distance_km", "bike_distance_km", "run_distance_km", "total_distance_km")
STRING_COLUMNS = tuple(c for c in SOURCE_COLUMNS if c not in INTEGER_COLUMNS + FLOAT_COLUMNS)

COUNTRY_ALIASES = {
    "UK": "GB",
    "U.K.": "GB",
    "GREAT BRITAIN": "GB",
    "BRITAIN": "GB",
    "UNITED KINGDOM": "GB",
    "USA": "US",
    "U.S.": "US",
    "U.S.A.": "US",
    "UNITED STATES": "US",
    "UNITED STATES OF AMERICA": "US",
}


@dataclass(frozen=True)
class Settings:
    input_path: Path
    output_root: Path
    strict_source: bool = True
    dataset_version: str = DATASET_VERSION

    @property
    def bronze_dir(self) -> Path:
        return self.output_root / "bronze" / self.dataset_version

    @property
    def silver_dir(self) -> Path:
        return self.output_root / "silver" / self.dataset_version

    @property
    def gold_dir(self) -> Path:
        return self.output_root / "gold" / self.dataset_version

    @property
    def quality_dir(self) -> Path:
        return self.output_root / "quality" / self.dataset_version

    @property
    def bronze_path(self) -> Path:
        return self.bronze_dir / "results.parquet"

    @property
    def silver_path(self) -> Path:
        return self.silver_dir / "results.parquet"

    @property
    def conflicts_path(self) -> Path:
        return self.silver_dir / "duplicate_conflicts.parquet"

    @property
    def gold_db_path(self) -> Path:
        return self.gold_dir / "triathlon.duckdb"

    @classmethod
    def default(cls) -> "Settings":
        data_root = (
            PROJECT_ROOT / "data"
            if (PROJECT_ROOT / "pyproject.toml").is_file()
            else Path.cwd() / "data"
        )
        return cls(
            input_path=data_root / "raw" / DATASET_FILENAME,
            output_root=data_root,
        )

    @classmethod
    def fixture(cls, input_path: Path, output_root: Path) -> "Settings":
        return cls(
            input_path=input_path.resolve(),
            output_root=output_root.resolve(),
            strict_source=False,
            dataset_version="fixture",
        )
