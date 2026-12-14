CREATE OR REPLACE TABLE mart_top_performances AS
WITH eligible AS (
    SELECT
        result_id,
        race_type,
        gender,
        age_group_normalized,
        country_display,
        source,
        race_year,
        event_name,
        overall_sec,
        split_consistent,
        plausibility_flag_count,
        swim_sec,
        t1_sec,
        bike_sec,
        t2_sec,
        run_sec,
        abs(swim_sec + t1_sec + bike_sec + t2_sec + run_sec - overall_sec) AS split_diff_sec
    FROM analytics_result
    WHERE status_key = 'FIN'
      AND gender IN ('Male', 'Female')
      AND split_consistent
      AND plausibility_flag_count = 0
)
SELECT
    *,
    row_number() OVER (
        PARTITION BY race_type, gender
        ORDER BY overall_sec, race_year, event_name, result_id
    ) AS global_rank
FROM eligible;
