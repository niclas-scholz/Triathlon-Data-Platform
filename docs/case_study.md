# Case Study: Local Triathlon Data Platform

## Problem

Public triathlon results are rich but heterogeneous. The Zenodo 4.0.0 deposit contains 3.6 million rows from two sources, missing transition times, sentinel ranks, duplicates, unattributed records and a partial current season.

The goal was to turn this file into trustworthy analytics without relying on paid cloud infrastructure.

## My role

I acted as the data/platform designer and implementer. The work covered source contracts, architecture, data modelling, quality rules, SQL metrics, local visualization, tests, CI and documentation.

## Approach

1. Fixed the dataset to DOI `10.5281/zenodo.23421027`, version 4.0.0.
2. Added checksum, schema and row-count validation before processing.
3. Stored an immutable Bronze Parquet copy with provenance.
4. Built a typed Silver layer with sentinel handling and deterministic duplicate rules.
5. Modelled Gold as dimensions plus one result fact.
6. Implemented six SQL marts with explicit metric definitions.
7. Added reconciliation checks to prevent silent row loss or dimension fan-out.
8. Built a local Dash dashboard over Gold only.
9. Added unit, integration, SQL and browser tests.
10. Configured CI to run without downloading the large CSV.

## Key decisions

- Polars for local large-file transformation.
- DuckDB for embedded SQL analytics.
- SQL files for Gold models instead of dbt.
- Batch medallion architecture instead of streaming.
- No athlete dimension because no stable athlete ID exists.
- Git LFS for the public raw CSV.
- Static, deterministic duplicate handling with conflict retention.
- Gold-only dashboard queries.

## Verified outcome

| Layer | Rows |
|---|---:|
| Bronze | 3,632,230 |
| Silver after exact deduplication | 3,625,640 |
| Gold fact | 3,621,863 |

All eleven Gold reconciliation checks pass. The automated suite includes unit, integration, SQL and Dash browser tests.

## What the project demonstrates

- source validation and provenance;
- medallion architecture;
- deterministic data cleaning;
- duplicate and conflict governance;
- dimensional modelling;
- reusable SQL marts;
- metric definitions and denominator discipline;
- data-quality reporting;
- local interactive analytics;
- automated tests and CI;
- clear technical documentation and ADRs.

## Limitations

- no cloud deployment;
- no streaming;
- no production operations;
- no athlete identification;
- no course/weather/elevation context;
- 2026 is partial;
- raw data are de-identified, not anonymous.

## Optional next steps

- free static hosting or a sleeping free-tier Dash deployment;
- event-level drill-down marts;
- dataset-version comparison;
- more sophisticated cohort analysis;
- a local non-LLM documentation search;
- a future cloud port using the same layer contracts.
