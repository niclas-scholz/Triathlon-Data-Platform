CREATE OR REPLACE TABLE fact_result AS
SELECT
    result_id,
    race_key,
    age_group_normalized AS age_group_key,
    country_key,
    source_key,
    status_key,
    bib,
    swim_sec,
    t1_sec,
    bike_sec,
    t2_sec,
    run_sec,
    overall_sec,
    split_consistent,
    plausibility_flag_count,
    rank_overall,
    rank_gender,
    rank_group,
    swim_rank,
    bike_rank,
    run_rank,
    awa_points,
    swim_distance_km,
    bike_distance_km,
    run_distance_km,
    total_distance_km,
    is_unattributed,
    is_partial_season,
    dataset_version,
    ingest_run_id
FROM silver
WHERE is_primary;

CREATE OR REPLACE VIEW analytics_result AS
SELECT
    f.*,
    r.race_year,
    r.race_type,
    r.event_name,
    a.age_group_example AS age_group_raw,
    a.age_group_key AS age_group_normalized,
    a.age_band,
    a.gender,
    a.age_group_category,
    c.country_iso2,
    c.country_display,
    c.country_mapping_type,
    s.source_name AS source,
    st.status_label,
    st.is_finisher,
    st.is_known
FROM fact_result f
JOIN dim_race r USING (race_key)
JOIN dim_age_group a USING (age_group_key)
JOIN dim_country c USING (country_key)
JOIN dim_source s USING (source_key)
JOIN dim_finish_status st USING (status_key);
