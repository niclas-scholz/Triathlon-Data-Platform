# Architecture

## Goals

- reproduce the complete pipeline from one versioned CSV;
- validate the source before processing;
- preserve raw values and provenance;
- make cleaning and duplicate decisions deterministic;
- expose stable metrics through SQL marts;
- provide a local interactive dashboard without cloud infrastructure;
- keep CI independent of the large dataset.

## Non-goals

- cloud deployment;
- streaming ingestion;
- multi-user access control;
- production SLA management;
- machine learning or LLM features;
- athlete identification.

## Components

| Component | Technology | Responsibility |
|---|---|---|
| CLI | Python `argparse` | run pipeline, inspect quality, start dashboard |
| Bronze | Polars + Parquet | preserve source values, add row number/hash/run ID, write manifest |
| Silver | Polars | type, normalize, handle sentinels, deduplicate, derive flags |
| Quality | Python + Polars | evaluate blocking rules and warnings, write JSON/Markdown |
| Gold | DuckDB + SQL | dimensions, fact, semantic view and six marts |
| Dashboard | Dash + Plotly | local filtered analytics over Gold |
| Static report | Plotly HTML + GitHub Pages | aggregate public charts with hover and zoom |
| Tests | pytest + dash_duo | unit, integration, SQL and browser checks |
| CI | GitHub Actions | Ruff, tests and wheel smoke test without LFS download |

## Data flow

```mermaid
flowchart TD
    A[Zenodo 4.0.0 CSV] --> B[MD5 + schema + row count]
    B --> C[Bronze Parquet]
    C --> D[Manifest]
    C --> E[Silver typing and normalization]
    E --> F[Exact deduplication]
    F --> G[Natural-key conflict flagging]
    G --> H[Silver Parquet]
    H --> I[Quality evaluation]
    I --> J[Gold SQL models]
    J --> K[Reconciliation]
    K --> L[Dash]
```

## Layer contracts

### Bronze

Grain: one deposited source row.

Contents:

- all 27 source columns as raw strings;
- `source_row_number`;
- `raw_row_hash`;
- `ingest_run_id`;
- `dataset_version`.

The manifest stores DOI, version, checksum, byte size, columns, row count and ingestion timestamp.

### Silver

Grain: one source row after exact duplicate removal.

Important derived fields:

- `result_id`;
- `race_key`;
- `natural_key`;
- normalized age group, age band and gender;
- country key;
- status key;
- `is_primary`;
- `duplicate_conflict`;
- split consistency flags;
- plausibility flag count;
- partial-season flag.

### Gold

`fact_result` contains primary rows only. Dimensions are unique by key. The `analytics_result` view joins the fact to dimensions for dashboard queries.

## Duplicate policy

1. Remove exact full-row duplicates using a deterministic Polars hash.
2. For remaining rows with the same `(source, event_id, bib)`:
   - sort by completeness descending and source row number ascending;
   - keep the first as primary;
   - retain the others in Silver and the conflict export;
   - exclude conflicts from Gold.
3. Rows without `event_id` are not deduplicated by natural key.

## Reconciliation

Gold construction fails unless:

- fact count equals Silver primary count;
- participation totals equal fact count;
- finish-rate totals equal attributed fact count;
- data-quality totals equal fact count;
- Top Stats rows equal eligible finishers;
- dimension keys are unique;
- fact foreign keys resolve.

## Reproducibility

- Python 3.13 and `uv.lock`;
- fixed DOI/version/checksum;
- deterministic hashes and sorting;
- no network access during tests;
- synthetic fixture for CI;
- generated data directories ignored by Git.
