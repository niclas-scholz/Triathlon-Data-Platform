# Data Dictionary

## Source fields

| Field | Logical type | Description | Silver treatment |
|---|---|---|---|
| `bib` | integer | Bib number | nullable integer; part of natural key when event ID exists |
| `country` | string | Athlete country of representation, free text | trimmed; used when ISO code is absent |
| `country_iso2` | string | ISO 3166-1 alpha-2 country code | uppercased; official-only field |
| `age_group` | string | Age group or category such as `M35-39`, `FPRO`, `PC` | trimmed; normalized copy derived |
| `event_name` | string | Event name including year | trimmed |
| `event_id` | string | Source event identifier | preserved; UUID for official, numeric for CoachCox |
| `swim_sec` | integer | Swim split in seconds | non-positive becomes null |
| `t1_sec` | integer | Swim-to-bike transition in seconds | non-positive becomes null |
| `bike_sec` | integer | Bike split in seconds | non-positive becomes null |
| `t2_sec` | integer | Bike-to-run transition in seconds | non-positive becomes null |
| `run_sec` | integer | Run split in seconds | non-positive becomes null |
| `overall_sec` | integer | Overall time in seconds | non-positive becomes null |
| `finish_status` | string | `FIN`, `DNF`, `DNS`, `DQ` or blank | uppercased; blank becomes `UNKNOWN` |
| `rank_overall` | integer | Overall finish rank | `99999` becomes null |
| `rank_gender` | integer | Rank within gender | `99999` becomes null |
| `rank_group` | integer | Rank within age group | `99999` becomes null |
| `swim_rank` | integer | Swim split rank | `99999` becomes null |
| `bike_rank` | integer | Bike split rank | `99999` becomes null |
| `run_rank` | integer | Run split rank | `99999` becomes null |
| `awa_points` | integer | All World Athlete qualification points | nullable integer; official-only field |
| `swim_distance_km` | float | Completed swim distance | nullable float; official-only field |
| `bike_distance_km` | float | Completed bike distance | nullable float; official-only field |
| `run_distance_km` | float | Completed run distance | nullable float; official-only field |
| `total_distance_km` | float | Completed total distance | nullable float; official-only field |
| `race_type` | string | `im` full distance or `him` half distance | uppercased to `IM`/`HIM` |
| `race_year` | integer | Race year | 2002–2026; 2026 flagged partial |
| `source` | string | `official` or `coachcox` | uppercased |

## Derived Silver fields

| Field | Description |
|---|---|
| `source_row_number` | Original CSV line number, including the header offset |
| `raw_row_hash` | Deterministic hash of all 27 raw values |
| `result_id` | String form of the raw row hash |
| `ingest_run_id` | Dataset version plus source checksum prefix |
| `race_key` | `SOURCE:EVENT_ID`; unattributed rows use year/type bucket |
| `source_event_id` | Original event ID |
| `natural_key` | `SOURCE|EVENT_ID|BIB`, null when event or bib is absent |
| `age_group_normalized` | Uppercased age group with minor formatting normalization |
| `age_band` | Numeric band, `70+`, `PRO` or `UNKNOWN` |
| `gender` | `Male`, `Female` or `Unknown`, derived conservatively |
| `age_group_category` | `AGE`, `PRO`, `SPECIAL` or `UNKNOWN` |
| `country_name_key` | Uppercased country name with aliases such as `United States → US` and `UK → GB` |
| `country_code_resolved` | Source ISO code, data-derived ISO mapping, two-letter alias or null |
| `country_key` | Resolved ISO code or `UNKNOWN` |
| `country_display` | Resolved ISO code or `Unknown` |
| `country_mapping_type` | `ISO`, `MAPPED`, `UNMAPPED` or `UNKNOWN` |
| `status_key` | Finish status or `UNKNOWN` |
| `is_finisher` | `finish_status = FIN` |
| `has_t1`, `has_t2` | Positive transition time available |
| `is_unattributed` | Event ID absent |
| `is_partial_season` | Race year is 2026 |
| `completeness_score` | Count of non-null core source fields |
| `duplicate_seq` | Deterministic order within a natural-key group |
| `duplicate_group_size` | Number of rows in the natural-key group |
| `is_primary` | Row selected for Gold |
| `duplicate_conflict` | Non-primary row in a natural-key group |
| `split_complete` | All five splits and overall time are present |
| `split_sum_sec` | Sum of the five splits when complete |
| `split_diff_sec` | Split sum minus overall time |
| `split_consistent` | Absolute difference is at most one second |
| `plausibility_flag_count` | Number of distance-specific bound violations |

## Gold tables

### Dimensions

- `dim_race`: one row per attributed edition or unattributed year/type bucket.
- `dim_age_group`: one row per normalized age-group key.
- `dim_country`: one row per country key.
- `dim_source`: one row per source.
- `dim_finish_status`: one row per known or unknown status.

### Fact

`fact_result` has one row per primary athlete-race result. It contains keys, bib, times, consistency and plausibility flags, ranks, points, distances and provenance fields.

### Marts

| Mart | Grain |
|---|---|
| `mart_participation` | year × race type × age group × gender × country × source |
| `mart_performance` | year × race type × age group × gender × country × source |
| `mart_transitions` | year × race type × age group × gender × country × source |
| `mart_finish_rates` | attributed race edition × source |
| `mart_data_quality` | year × race type × age group × gender × country × source |
| `mart_top_performances` | one eligible, complete and plausible finisher with global rank by race type and gender |
