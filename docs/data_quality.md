# Data Quality

## Blocking rules

The pipeline stops when:

- the CSV is missing or empty;
- the MD5 does not match the fixed source contract;
- the 27-column schema or order differs;
- the full-dataset row count differs from 3,632,230;
- numeric parsing produces errors;
- source or race-type domains are invalid;
- race years fall outside 2002–2026;
- primary result IDs or natural keys are not unique;
- Gold reconciliation fails.

## Warning rules

Known source limitations are reported without blocking:

- missing event attribution;
- blank finish status;
- missing country ISO;
- zero or negative split times;
- `99999` rank sentinels;
- exact duplicates;
- natural-key conflicts;
- partial 2026 season;
- split-sum inconsistencies;
- physiological plausibility flags.

## Duplicate handling

The deposited file contains:

- 6,590 exact duplicate rows;
- 3,777 additional non-identical rows sharing `(source, event_id, bib)`.

Exact duplicates are removed. Conflicting rows remain in Silver and `duplicate_conflicts.parquet`; only the deterministic primary row reaches Gold.

Primary selection:

1. highest completeness score;
2. earliest source row number.

## Country normalization

The dashboard displays ISO country codes only. Missing source ISO codes are resolved from official country/ISO pairs and a small alias map, including `United States → US` and `UK → GB`. Unmapped free-text values become `Unknown`. Raw missing-ISO counts remain unchanged in the quality report.

## Observed full-dataset profile

| Metric | Value |
|---|---:|
| Input rows | 3,632,230 |
| Official rows | 2,529,950 |
| CoachCox rows | 1,102,280 |
| Blank finish status | 10,342 |
| Missing event attribution | 10,342 |
| Missing country ISO | 1,139,618 |
| Exact duplicates removed | 6,590 |
| Conflict rows | 3,777 |
| Silver rows | 3,625,640 |
| Gold fact rows | 3,621,863 |
| Split-complete rows | 2,676,104 |
| Split-consistent rows | 2,629,526 |
| Plausibility-flagged rows | 75,421 |

## Plausibility bounds

Bounds are warnings, not deletion rules.

| Field | Full distance | Half distance |
|---|---:|---:|
| Swim | 1,800–9,000 s | 900–4,500 s |
| T1 | 30–1,800 s | 30–1,800 s |
| Bike | 10,800–36,000 s | 5,400–18,000 s |
| T2 | 30–1,800 s | 30–1,800 s |
| Run | 7,200–28,800 s | 3,600–14,400 s |
| Overall | 25,200–61,200 s | 12,600–32,400 s |

## Reports

Each run writes:

- `quality_report.json`;
- `quality_report.md`;
- `duplicate_conflicts.parquet`;
- Gold `reconciliation.json`.
