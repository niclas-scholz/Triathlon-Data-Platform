# ADR 001: Local Polars and DuckDB

## Context

The project must run locally without cloud costs. The dataset is a 626 MB CSV with 3.6 million rows.

## Decision

Use Polars for CSV/Parquet processing and DuckDB for local SQL analytics.

## Consequences

- fast local execution;
- minimal infrastructure;
- reproducible `uv` environment;
- no cloud credentials;
- SQL models remain portable;
- the architecture is not a production distributed warehouse.
