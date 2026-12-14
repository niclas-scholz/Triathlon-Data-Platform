"""DuckDB Gold model builder and reconciliation checks."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any

import duckdb

from .config import GOLD_SQL_DIR, Settings


def _scalar(connection: duckdb.DuckDBPyConnection, query: str) -> int:
    return int(connection.execute(query).fetchone()[0])


def build_gold(settings: Settings, primary_rows: int) -> dict[str, Any]:
    settings.gold_dir.mkdir(parents=True, exist_ok=True)
    sql_paths = sorted(GOLD_SQL_DIR.glob("*.sql"))
    if not sql_paths:
        raise FileNotFoundError(f"No Gold SQL models found in {GOLD_SQL_DIR}")

    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{settings.gold_db_path.stem}-", suffix=".duckdb", dir=settings.gold_dir
    )
    os.close(descriptor)
    temporary_db = Path(temporary_name)
    temporary_db.unlink()
    temporary_reconciliation = temporary_db.with_suffix(".json")
    connection: duckdb.DuckDBPyConnection | None = None
    try:
        connection = duckdb.connect(str(temporary_db))
        silver_literal = str(settings.silver_path).replace("'", "''")
        connection.execute(
            f"CREATE VIEW silver AS SELECT * FROM read_parquet('{silver_literal}')"
        )
        for sql_path in sql_paths:
            connection.execute(sql_path.read_text(encoding="utf-8"))
        connection.execute("DROP VIEW silver")

        fact_count = _scalar(connection, "SELECT count(*) FROM fact_result")
        participation_count = _scalar(
            connection, "SELECT coalesce(sum(result_count), 0) FROM mart_participation"
        )
        finish_rate_count = _scalar(
            connection, "SELECT coalesce(sum(result_count), 0) FROM mart_finish_rates"
        )
        data_quality_count = _scalar(
            connection, "SELECT coalesce(sum(record_count), 0) FROM mart_data_quality"
        )
        top_performance_count = _scalar(connection, "SELECT count(*) FROM mart_top_performances")
        eligible_performance_count = _scalar(
            connection,
            "SELECT count(*) FROM analytics_result "
            "WHERE status_key = 'FIN' AND gender IN ('Male', 'Female') "
            "AND split_consistent AND plausibility_flag_count = 0",
        )
        unattributed_count = _scalar(
            connection, "SELECT count(*) FROM fact_result WHERE is_unattributed"
        )

        checks = {
            "fact_matches_silver_primary": fact_count == primary_rows,
            "participation_matches_fact": participation_count == fact_count,
            "finish_rates_exclude_unattributed": finish_rate_count
            == fact_count - unattributed_count,
            "data_quality_matches_fact": data_quality_count == fact_count,
            "top_performances_match_eligible": top_performance_count
            == eligible_performance_count,
            "dim_race_unique": _scalar(
                connection, "SELECT count(*) = count(DISTINCT race_key) FROM dim_race"
            )
            == 1,
            "dim_age_group_unique": _scalar(
                connection, "SELECT count(*) = count(DISTINCT age_group_key) FROM dim_age_group"
            )
            == 1,
            "dim_country_unique": _scalar(
                connection, "SELECT count(*) = count(DISTINCT country_key) FROM dim_country"
            )
            == 1,
            "fact_race_referential_integrity": _scalar(
                connection,
                "SELECT count(*) FROM fact_result f "
                "LEFT JOIN dim_race d USING (race_key) WHERE d.race_key IS NULL",
            )
            == 0,
            "fact_age_group_referential_integrity": _scalar(
                connection,
                "SELECT count(*) FROM fact_result f "
                "LEFT JOIN dim_age_group d USING (age_group_key) "
                "WHERE d.age_group_key IS NULL",
            )
            == 0,
            "fact_country_referential_integrity": _scalar(
                connection,
                "SELECT count(*) FROM fact_result f "
                "LEFT JOIN dim_country d USING (country_key) WHERE d.country_key IS NULL",
            )
            == 0,
        }
        reconciliation = {
            "fact_rows": fact_count,
            "participation_rows": participation_count,
            "finish_rate_rows": finish_rate_count,
            "data_quality_rows": data_quality_count,
            "top_performance_rows": top_performance_count,
            "unattributed_rows": unattributed_count,
            "checks": checks,
        }
        if not all(checks.values()):
            failed = [name for name, passed in checks.items() if not passed]
            raise RuntimeError(f"Gold reconciliation failed: {failed}")
        connection.execute("CHECKPOINT")
        connection.close()
        connection = None

        temporary_reconciliation.write_text(
            json.dumps(reconciliation, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        os.replace(temporary_db, settings.gold_db_path)
        os.replace(temporary_reconciliation, settings.gold_dir / "reconciliation.json")
        return reconciliation
    finally:
        if connection is not None:
            connection.close()
        temporary_db.unlink(missing_ok=True)
        temporary_reconciliation.unlink(missing_ok=True)
