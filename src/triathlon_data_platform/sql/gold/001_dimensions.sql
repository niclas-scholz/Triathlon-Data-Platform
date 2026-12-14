CREATE OR REPLACE TABLE dim_race AS
SELECT DISTINCT
    race_key,
    source_key AS source,
    source_event_id,
    event_name,
    race_year,
    race_type,
    is_unattributed,
    is_partial_season
FROM silver
WHERE is_primary;

CREATE OR REPLACE TABLE dim_age_group AS
SELECT
    age_group_normalized AS age_group_key,
    min(age_group) AS age_group_example,
    age_band,
    gender,
    age_group_category
FROM silver
WHERE is_primary
GROUP BY ALL;

CREATE OR REPLACE TABLE dim_country AS
SELECT
    country_key,
    min(country_code_resolved) AS country_iso2,
    min(country_display) AS country_display,
    min(country_mapping_type) AS country_mapping_type
FROM silver
WHERE is_primary
GROUP BY ALL;

CREATE OR REPLACE TABLE dim_source AS
SELECT DISTINCT source_key, source_key AS source_name
FROM silver
WHERE is_primary;

CREATE OR REPLACE TABLE dim_finish_status AS
SELECT DISTINCT
    status_key,
    status_label,
    is_finisher,
    status_key <> 'UNKNOWN' AS is_known
FROM silver
WHERE is_primary;
