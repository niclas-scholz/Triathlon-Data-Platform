CREATE OR REPLACE TABLE mart_transitions AS
SELECT
    race_year,
    race_type,
    age_group_key,
    age_group_normalized,
    age_band,
    gender,
    country_key,
    country_display,
    source,
    is_partial_season,
    count(*) AS result_count,
    count(*) FILTER (WHERE t1_sec IS NOT NULL) AS t1_available_count,
    count(*) FILTER (WHERE t2_sec IS NOT NULL) AS t2_available_count,
    round(count(*) FILTER (WHERE t1_sec IS NOT NULL) * 1.0 / count(*), 6) AS t1_coverage,
    round(count(*) FILTER (WHERE t2_sec IS NOT NULL) * 1.0 / count(*), 6) AS t2_coverage,
    median(t1_sec) FILTER (WHERE status_key = 'FIN' AND t1_sec IS NOT NULL) AS median_t1_sec,
    median(t2_sec) FILTER (WHERE status_key = 'FIN' AND t2_sec IS NOT NULL) AS median_t2_sec,
    median((t1_sec + t2_sec) / overall_sec * 100.0)
        FILTER (WHERE status_key = 'FIN' AND t1_sec IS NOT NULL AND t2_sec IS NOT NULL AND overall_sec IS NOT NULL)
        AS median_transition_share_pct
FROM analytics_result
GROUP BY ALL;
