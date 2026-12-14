CREATE OR REPLACE TABLE mart_finish_rates AS
SELECT
    race_key,
    race_year,
    race_type,
    event_name,
    source,
    is_partial_season,
    count(*) AS result_count,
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
FROM analytics_result
WHERE NOT is_unattributed
GROUP BY ALL;
