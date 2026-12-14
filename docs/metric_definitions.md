# Metric Definitions

## General rules

- A **result record** is one primary athlete-race row, not a unique athlete.
- Rates involving finish status use only rows with a known status.
- Unknown status is reported separately and never treated as DNF.
- Time medians use finishers with a valid positive value for the relevant field. IM and HIM medians are never combined; T1/T2 coverage may be combined.
- Transition coverage uses all result records in the selected slice.
- Cards, tables and chart tooltips display times as `hh:mm`; chart axes use an hour scale. Silver and Gold retain seconds.
- 2026 is partial and must not be compared as a complete season.
- Cross-race performance comparisons are descriptive because course, weather and elevation are unavailable.

## Overview KPIs

| Metric | Definition |
|---|---|
| Result records | Count of primary `fact_result` rows |
| Race editions | Distinct attributed `race_key` values |
| Finisher share | `FIN / status_known_count` |
| Median finish | Median `overall_sec` for finishers with a value |
| DNF rate | `DNF / status_known_count` |
| T1 coverage | Rows with non-null `t1_sec` / all rows |
| T2 coverage | Rows with non-null `t2_sec` / all rows |

## `mart_participation`

| Column | Definition |
|---|---|
| `result_count` | Count of result records |
| `race_count` | Distinct attributed race keys |
| `status_known_count` | `FIN + DNF + DNS + DQ` |
| `finisher_count` | `FIN` rows |
| `dnf_count`, `dns_count`, `dq_count` | Corresponding status rows |
| `unknown_status_count` | Blank source status |
| `finish_rate` | `finisher_count / status_known_count` |
| `dnf_rate` | `dnf_count / status_known_count` |

## `mart_performance`

| Column | Definition |
|---|---|
| `finisher_count_with_time` | Finishers with non-null overall time |
| `median_overall_sec` | Median overall time for those finishers |
| `p25_overall_sec`, `p75_overall_sec` | 25th and 75th percentiles |
| `median_swim_sec` | Median swim split for finishers with a value |
| `median_bike_sec` | Median bike split for finishers with a value |
| `median_run_sec` | Median run split for finishers with a value |

## `mart_transitions`

| Column | Definition |
|---|---|
| `result_count` | All primary rows in the group |
| `t1_available_count` | Rows with non-null T1 |
| `t2_available_count` | Rows with non-null T2 |
| `t1_coverage` | `t1_available_count / result_count` |
| `t2_coverage` | `t2_available_count / result_count` |
| `median_t1_sec` | Median T1 for finishers with T1 |
| `median_t2_sec` | Median T2 for finishers with T2 |
| `median_transition_share_pct` | Median of `(T1 + T2) / overall × 100` for finishers with all three values |

## `mart_top_performances`

Only finishers with complete, plausible and internally consistent times are eligible.

| Column | Definition |
|---|---|
| `global_rank` | Rank by overall time within race type and gender |
| `split_diff_sec` | Absolute difference between split sum and overall time; must be at most one second |
| `overall_sec` and splits | Positive values inside distance-specific plausibility bounds |

The Top Stats table shows one best eligible result for each IM/HIM × Male/Female category. Year, age group, country and source filters apply; race type and gender filters are ignored for this table. PRO record cards additionally restrict age groups to `MPRO` and `FPRO`.

These are **dataset-best performances**, not verified official world records. Athlete names are unavailable in the source.

## `mart_finish_rates`

Same status definitions as participation, grouped by attributed race edition. Unattributed rows are excluded.

## `mart_data_quality`

| Column | Definition |
|---|---|
| `record_count` | Primary rows in the group |
| `missing_event_id_count` | Unattributed rows |
| `missing_finish_status_count` | Unknown status rows |
| `missing_country_iso2_count` | Null ISO code |
| `missing_overall_time_count` | Null normalized overall time |
| `missing_t1_count`, `missing_t2_count` | Null normalized transition time |
| `rank_sentinel_values` | Number of source rank values equal to `99999` |
| `split_complete_rows` | Rows with all splits and overall time |
| `split_consistent_rows` | Complete rows within one second |
| `split_consistency_rate` | Consistent / complete |
| `plausibility_flagged_rows` | Rows with at least one bound violation |
| `plausibility_flag_rate` | Flagged / all rows |
