CREATE OR REPLACE TABLE mart_participation AS
WITH base AS (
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
        race_key,
        is_unattributed,
        status_key
    FROM analytics_result
)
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
    count(DISTINCT race_key) FILTER (WHERE NOT is_unattributed) AS race_count,
    count(*) FILTER (WHERE status_key <> 'UNKNOWN') AS status_known_count,
    count(*) FILTER (WHERE status_key = 'FIN') AS finisher_count,
    count(*) FILTER (WHERE status_key = 'DNF') AS dnf_count,
    count(*) FILTER (WHERE status_key = 'DNS') AS dns_count,
    count(*) FILTER (WHERE status_key = 'DQ') AS dq_count,
    count(*) FILTER (WHERE status_key = 'UNKNOWN') AS unknown_status_count,
    round(
        count(*) FILTER (WHERE status_key = 'FIN') * 1.0
        / nullif(count(*) FILTER (WHERE status_key <> 'UNKNOWN'), 0),
        6
    ) AS finish_rate,
    round(
        count(*) FILTER (WHERE status_key = 'DNF') * 1.0
        / nullif(count(*) FILTER (WHERE status_key <> 'UNKNOWN'), 0),
        6
    ) AS dnf_rate
FROM base
GROUP BY ALL;
