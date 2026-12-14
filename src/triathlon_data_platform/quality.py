"""Data-quality profiling, rule evaluation and reporting."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import polars as pl

from .config import RANK_COLUMNS, SOURCE_COLUMNS, TIME_COLUMNS, Settings


class DataQualityError(RuntimeError):
    """Raised when one or more blocking data-quality rules fail."""


def profile_bronze(bronze_path: Path) -> dict[str, Any]:
    frame = pl.scan_parquet(bronze_path)
    missing = [
        (pl.col(column).is_null() | (pl.col(column) == "")).fill_null(True).sum()
        for column in SOURCE_COLUMNS
    ]
    profile = (
        frame.select(
            pl.len().alias("row_count"),
            *[
                expr.alias(f"missing_{column}")
                for column, expr in zip(SOURCE_COLUMNS, missing, strict=True)
            ],
            *[
                (pl.col(column) == "0").fill_null(False).sum().alias(f"zero_{column}")
                for column in TIME_COLUMNS
            ],
            *[
                (pl.col(column) == "99999").fill_null(False).sum().alias(f"sentinel_{column}")
                for column in RANK_COLUMNS
            ],
        )
        .collect()
        .to_dicts()[0]
    )

    def counts(column: str) -> dict[str, int]:
        rows = frame.group_by(column).len().collect().sort(column).to_dicts()
        return {str(row[column]): int(row["len"]) for row in rows}

    year_value = pl.col("race_year").cast(pl.Int32, strict=False)
    years = (
        frame.select(
            year_value.min().alias("min"),
            year_value.max().alias("max"),
            year_value.is_null().sum().alias("invalid"),
        )
        .collect()
        .to_dicts()[0]
    )
    return {
        **profile,
        "source_counts": counts("source"),
        "race_type_counts": counts("race_type"),
        "finish_status_counts": counts("finish_status"),
        "year_min": years["min"],
        "year_max": years["max"],
        "invalid_year_count": int(years["invalid"]),
        "year_counts": counts("race_year"),
        "missing_counts": {column: int(profile[f"missing_{column}"]) for column in SOURCE_COLUMNS},
        "zero_time_counts": {column: int(profile[f"zero_{column}"]) for column in TIME_COLUMNS},
        "rank_sentinel_counts": {
            column: int(profile[f"sentinel_{column}"]) for column in RANK_COLUMNS
        },
    }


def _rule(name: str, severity: str, passed: bool, observed: Any, expected: str) -> dict[str, Any]:
    return {
        "name": name,
        "severity": severity,
        "status": "PASS" if passed else "FAIL",
        "observed": observed,
        "expected": expected,
    }


def evaluate_quality(
    settings: Settings, bronze_profile: dict[str, Any], silver_stats: dict[str, int | bool]
) -> dict[str, Any]:
    rules: list[dict[str, Any]] = []
    if settings.strict_source:
        from .config import EXPECTED_ROWS

        rules.append(
            _rule(
                "source_row_count",
                "error",
                bronze_profile["row_count"] == EXPECTED_ROWS,
                bronze_profile["row_count"],
                str(EXPECTED_ROWS),
            )
        )

    unknown_sources = sorted(set(bronze_profile["source_counts"]) - {"official", "coachcox"})
    rules.append(
        _rule(
            "source_domain",
            "error",
            not unknown_sources,
            bronze_profile["source_counts"],
            "official, coachcox",
        )
    )
    unknown_race_types = sorted(set(bronze_profile["race_type_counts"]) - {"im", "him"})
    rules.append(
        _rule(
            "race_type_domain",
            "error",
            not unknown_race_types,
            bronze_profile["race_type_counts"],
            "im, him",
        )
    )
    unknown_finish_statuses = sorted(
        status
        for status in (str(value).upper() for value in bronze_profile["finish_status_counts"])
        if status not in {"", "FIN", "DNF", "DNS", "DQ"}
    )
    rules.append(
        _rule(
            "finish_status_domain",
            "error",
            not unknown_finish_statuses,
            unknown_finish_statuses,
            "FIN, DNF, DNS, DQ or blank",
        )
    )
    valid_years = (
        bronze_profile["invalid_year_count"] == 0
        and bronze_profile["year_min"] is not None
        and bronze_profile["year_max"] is not None
        and 2002 <= bronze_profile["year_min"] <= bronze_profile["year_max"] <= 2026
    )
    rules.append(
        _rule(
            "year_range",
            "error",
            valid_years,
            [bronze_profile["year_min"], bronze_profile["year_max"]],
            "2002..2026",
        )
    )
    rules.append(
        _rule(
            "numeric_parse_errors",
            "error",
            silver_stats["numeric_parse_errors"] == 0,
            silver_stats["numeric_parse_errors"],
            "0",
        )
    )
    rules.append(
        _rule(
            "primary_result_id_uniqueness",
            "error",
            bool(silver_stats["primary_result_id_unique"]),
            silver_stats["primary_result_id_unique"],
            "unique result_id after exact deduplication",
        )
    )
    rules.append(
        _rule(
            "primary_natural_key_uniqueness",
            "error",
            bool(silver_stats["primary_natural_key_unique"]),
            silver_stats["primary_natural_key_unique"],
            "one primary row per source/event/bib",
        )
    )

    warnings = [
        ("unattributed_records", silver_stats["unattributed_rows"], "retained and reported"),
        (
            "blank_finish_status",
            bronze_profile["missing_counts"]["finish_status"],
            "retained as UNKNOWN",
        ),
        (
            "missing_country_iso2",
            bronze_profile["missing_counts"]["country_iso2"],
            "source-aware warning",
        ),
        (
            "exact_duplicates_removed",
            silver_stats["exact_duplicates_removed"],
            "deterministic removal",
        ),
        (
            "duplicate_conflicts",
            silver_stats["conflict_rows"],
            "retained in Silver, excluded from Gold",
        ),
        (
            "non_positive_time_values",
            silver_stats["non_positive_time_values"],
            "converted to null",
        ),
        (
            "rank_sentinels",
            sum(bronze_profile["rank_sentinel_counts"].values()),
            "99999 converted to null",
        ),
        ("partial_2026_rows", bronze_profile["year_counts"].get("2026", 0), "2026 is partial"),
    ]
    for name, observed, expected in warnings:
        rules.append(_rule(name, "warning", observed == 0, observed, expected))

    split_rate = (
        silver_stats["split_consistent_rows"] / silver_stats["split_complete_rows"]
        if silver_stats["split_complete_rows"]
        else 0.0
    )
    rules.append(
        _rule(
            "split_consistency",
            "warning",
            split_rate >= 0.98,
            round(split_rate, 6),
            ">=0.98 within 1 second",
        )
    )
    rules.append(
        _rule(
            "plausibility_flags",
            "warning",
            silver_stats["plausibility_flagged_rows"] == 0,
            silver_stats["plausibility_flagged_rows"],
            "review flagged rows",
        )
    )

    return {
        "dataset_version": settings.dataset_version,
        "bronze": bronze_profile,
        "silver": silver_stats,
        "rules": rules,
        "hard_failures": [
            rule for rule in rules if rule["severity"] == "error" and rule["status"] == "FAIL"
        ],
    }


def write_quality_report(report: dict[str, Any], settings: Settings) -> tuple[Path, Path]:
    settings.quality_dir.mkdir(parents=True, exist_ok=True)
    json_path = settings.quality_dir / "quality_report.json"
    markdown_path = settings.quality_dir / "quality_report.md"
    json_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    lines = [
        f"# Data Quality Report — {settings.dataset_version}",
        "",
        "| Rule | Severity | Status | Observed | Expected |",
        "|---|---|---|---:|---|",
    ]
    for rule in report["rules"]:
        lines.append(
            f"| {rule['name']} | {rule['severity']} | {rule['status']} | "
            f"{rule['observed']} | {rule['expected']} |"
        )
    markdown_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return json_path, markdown_path


def enforce_quality(report: dict[str, Any], report_path: Path) -> None:
    if report["hard_failures"]:
        names = ", ".join(rule["name"] for rule in report["hard_failures"])
        raise DataQualityError(f"Blocking data-quality failures: {names}. See {report_path}")
