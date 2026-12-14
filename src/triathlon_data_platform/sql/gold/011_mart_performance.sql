CREATE OR REPLACE TABLE mart_performance AS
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
    count(*) FILTER (WHERE status_key = 'FIN' AND overall_sec IS NOT NULL) AS finisher_count_with_time,
    median(overall_sec) FILTER (WHERE status_key = 'FIN' AND overall_sec IS NOT NULL) AS median_overall_sec,
    quantile_cont(overall_sec, 0.25) FILTER (WHERE status_key = 'FIN' AND overall_sec IS NOT NULL) AS p25_overall_sec,
    quantile_cont(overall_sec, 0.75) FILTER (WHERE status_key = 'FIN' AND overall_sec IS NOT NULL) AS p75_overall_sec,
    median(swim_sec) FILTER (WHERE status_key = 'FIN' AND swim_sec IS NOT NULL) AS median_swim_sec,
    median(bike_sec) FILTER (WHERE status_key = 'FIN' AND bike_sec IS NOT NULL) AS median_bike_sec,
    median(run_sec) FILTER (WHERE status_key = 'FIN' AND run_sec IS NOT NULL) AS median_run_sec
FROM analytics_result
GROUP BY ALL;
