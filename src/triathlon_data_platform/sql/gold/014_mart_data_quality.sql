CREATE OR REPLACE TABLE mart_data_quality AS
WITH base AS (
    SELECT
        source,
        race_year,
        race_type,
        age_group_normalized,
        gender,
        country_key,
        country_display,
        is_partial_season,
        count(*) AS record_count,
        count(*) FILTER (WHERE is_unattributed) AS missing_event_id_count,
        count(*) FILTER (WHERE status_key = 'UNKNOWN') AS missing_finish_status_count,
        count(*) FILTER (WHERE country_iso2 IS NULL) AS missing_country_iso2_count,
        count(*) FILTER (WHERE age_group IS NULL) AS missing_age_group_count,
        count(*) FILTER (WHERE overall_sec IS NULL) AS missing_overall_time_count,
        count(*) FILTER (WHERE t1_sec IS NULL) AS missing_t1_count,
        count(*) FILTER (WHERE t2_sec IS NULL) AS missing_t2_count,
        sum(rank_sentinel_count) AS rank_sentinel_values,
        count(*) FILTER (WHERE split_complete) AS split_complete_rows,
        count(*) FILTER (WHERE split_consistent) AS split_consistent_rows,
        count(*) FILTER (WHERE plausibility_flag_count > 0) AS plausibility_flagged_rows
    FROM silver
    WHERE is_primary
    GROUP BY ALL
)
SELECT
    *,
    round(missing_country_iso2_count * 1.0 / record_count, 6) AS missing_country_iso2_pct,
    round(missing_overall_time_count * 1.0 / record_count, 6) AS missing_overall_time_pct,
    round(missing_t1_count * 1.0 / record_count, 6) AS missing_t1_pct,
    round(missing_t2_count * 1.0 / record_count, 6) AS missing_t2_pct,
    round(split_consistent_rows * 1.0 / nullif(split_complete_rows, 0), 6) AS split_consistency_rate,
    round(plausibility_flagged_rows * 1.0 / record_count, 6) AS plausibility_flag_rate
FROM base;
