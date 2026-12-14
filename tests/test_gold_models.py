from __future__ import annotations

import duckdb

from triathlon_data_platform.config import Settings


def test_gold_tables_and_metric_denominators(
    fixture_settings: Settings, pipeline_result: dict
) -> None:
    connection = duckdb.connect(str(fixture_settings.gold_db_path), read_only=True)
    try:
        tables = {
            row[0]
            for row in connection.execute(
                "SELECT table_name FROM information_schema.tables WHERE table_schema='main'"
            ).fetchall()
        }
        expected = {
            "dim_race",
            "dim_age_group",
            "dim_country",
            "dim_source",
            "dim_finish_status",
            "fact_result",
            "mart_participation",
            "mart_performance",
            "mart_transitions",
            "mart_finish_rates",
            "mart_data_quality",
            "mart_top_performances",
        }
        assert expected <= tables

        assert connection.execute("SELECT count(*) FROM fact_result").fetchone()[0] == 8
        assert (
            connection.execute("SELECT sum(record_count) FROM mart_data_quality").fetchone()[0]
            == 8
        )
        assert (
            connection.execute("SELECT sum(result_count) FROM mart_participation").fetchone()[0]
            == 8
        )
        assert (
            connection.execute("SELECT sum(result_count) FROM mart_finish_rates").fetchone()[0] == 7
        )

        finish_rate = connection.execute(
            """
            SELECT finish_rate
            FROM mart_participation
            WHERE race_year = 2024 AND race_type = 'IM' AND age_group_normalized = 'MPRO'
            """
        ).fetchone()[0]
        assert finish_rate == 1.0
    finally:
        connection.close()


def test_top_performance_mart_filters_and_ranks(fixture_settings: Settings) -> None:
    connection = duckdb.connect(str(fixture_settings.gold_db_path), read_only=True)
    try:
        invalid = connection.execute(
            """
            SELECT count(*)
            FROM mart_top_performances
            WHERE swim_sec <= 0 OR t1_sec <= 0 OR bike_sec <= 0
               OR t2_sec <= 0 OR run_sec <= 0 OR overall_sec <= 0
               OR abs(swim_sec + t1_sec + bike_sec + t2_sec + run_sec - overall_sec) > 1
            """
        ).fetchone()[0]
        assert invalid == 0
        assert (
            connection.execute(
                "SELECT count(*) FROM mart_top_performances "
                "WHERE NOT split_consistent OR plausibility_flag_count <> 0"
            ).fetchone()[0]
            == 0
        )

        categories = set(
            connection.execute(
                """
                SELECT DISTINCT race_type, gender
                FROM mart_top_performances
                WHERE age_group_normalized IN ('MPRO', 'FPRO')
                """
            ).fetchall()
        )
        assert ("IM", "Male") in categories
        assert ("IM", "Female") in categories
    finally:
        connection.close()
