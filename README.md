# Triathlon Data Platform

A local-first, reproducible data platform for the Zenodo IRONMAN 4.0.0 dataset. The project demonstrates Data Engineering and Analytics Engineering fundamentals: source contracts, a medallion architecture, deterministic data-quality handling, dimensional modelling, SQL marts, tests, CI and an interactive Dash dashboard.

No cloud services, paid APIs, notebooks, pandas, dbt, Docker or AI components are used.

## Dataset

- **Version:** 4.0.0
- **DOI:** [10.5281/zenodo.23421027](https://doi.org/10.5281/zenodo.23421027)
- **Records:** 3,632,230
- **Columns:** 27
- **Size:** 626,330,454 bytes
- **MD5:** `e72f60e8412dc2dc85b81200ea338bd4`
- **Licence:** CC BY 4.0

The raw CSV is tracked with Git LFS. See [Git LFS](#git-lfs) and [privacy notes](docs/privacy.md).

## Architecture

```mermaid
flowchart LR
    A[Git LFS CSV] --> B[Python ingestion]
    B --> C[Bronze Parquet + manifest]
    C --> D[Polars Silver transformation]
    D --> E[Silver Parquet + quality report]
    E --> F[DuckDB + SQL Gold models]
    F --> G[Dimensions, fact and six marts]
    G --> H[Local Plotly Dash dashboard]
```

See [architecture.md](docs/architecture.md) for the detailed design.

## Quick start

Prerequisites:

- Python 3.13
- [`uv`](https://docs.astral.sh/uv/)
- Git LFS
- Chrome and ChromeDriver for the Dash browser test

```bash
git lfs install
git lfs pull
uv sync --frozen
uv run tdp run
uv run tdp dashboard
```

The dashboard runs at `http://127.0.0.1:8050`.

If the CSV is only an LFS pointer, ingestion stops with a clear error. Run `git lfs pull` and retry.

## Commands

```bash
uv run tdp run
uv run tdp quality
uv run tdp dashboard
uv run tdp export-site
uv run tdp run --fixture --input tests/fixtures/synthetic_results.csv --output-dir /tmp/tdp-fixture
uv run ruff check .
uv run pytest --headless
```

`tdp quality` prints the latest full-dataset quality report and exits non-zero if blocking rules failed.

## Dashboard

Global filters:

- year
- race type (`IM` by default)
- age group
- gender
- country
- source

Tabs:

1. **Overview** — participation, source composition, finish statuses and countries
2. **Top Stats** — clean dataset-best performances, PRO record cards, category-best table and splits
3. **Performance** — median finish trends, split profile and age-group comparisons
4. **Transitions** — median transition times and transition share
5. **Data Quality** — field coverage, split consistency and plausibility flags

The dashboard reads Gold data only. It never scans the raw CSV or Silver Parquet interactively.

![Dashboard preview](docs/images/dashboard.png)

![Top Stats preview](docs/images/top-stats.png)

## GitHub Pages

`tdp export-site` writes a self-contained aggregate Plotly report to `site/`. The charts support hover, zoom, pan and legend toggles. The public report excludes the row-level Top Stats table.

The Pages workflow builds the full Gold layer on pushes to `main` and deploys the report with GitHub Actions. Enable **Settings → Pages → Source: GitHub Actions** once. The report is then available at [niclas-scholz.github.io/Triathlon-Data-Platform](https://niclas-scholz.github.io/Triathlon-Data-Platform/).

This workflow downloads the 626 MB Git LFS CSV on `main` builds. The regular test CI still uses only the synthetic fixture.

## Verified full-dataset result

| Check | Result |
|---|---:|
| Bronze rows | 3,632,230 |
| Exact duplicate rows removed | 6,590 |
| Non-identical natural-key conflicts | 3,777 |
| Silver rows after exact deduplication | 3,625,640 |
| Gold fact rows | 3,621,863 |
| Unattributed fact rows | 10,342 |
| Numeric parse errors | 0 |
| Gold reconciliation checks | 11/11 passed |

The generated quality report is written to `data/quality/4.0.0/quality_report.json` and `.md`.

## Data model

Gold contains:

- `dim_race`
- `dim_age_group`
- `dim_country`
- `dim_source`
- `dim_finish_status`
- `fact_result`
- `mart_participation`
- `mart_performance`
- `mart_transitions`
- `mart_finish_rates`
- `mart_data_quality`
- `mart_top_performances`

There is intentionally no athlete dimension because the source has no stable athlete identifier.

See [data_dictionary.md](docs/data_dictionary.md) and [metric_definitions.md](docs/metric_definitions.md).

## Tests and CI

The test suite covers:

- source validation and Bronze manifests;
- Silver typing, sentinels and duplicate handling;
- blocking data-quality rules;
- full fixture pipeline and idempotency;
- Gold tables, referential integrity and metric denominators;
- project guardrails;
- Dash tabs, global filters and browser console errors.

GitHub Actions checks out the repository **without LFS objects** and runs the suite against `tests/fixtures/synthetic_results.csv`. CI also builds and installs the wheel, then runs the fixture pipeline from that clean install. CI never downloads the 626 MB CSV.

## Git LFS

The raw CSV exceeds GitHub's regular 100 MiB file limit and is stored through Git LFS.

```bash
git lfs install
git lfs track "data/raw/*.csv"
git lfs ls-files
```

Set the GitHub account's **Git LFS budget to `$0`** under **Settings → Billing and licensing → Budgets and alerts**. A `$0` budget prevents overage charges; usage beyond the included quota is blocked until the next billing cycle. This repository documents the setting but does not modify GitHub billing automatically.

Generated Bronze, Silver, Gold and quality directories are ignored by Git.

## Documentation

- [Architecture](docs/architecture.md)
- [Data dictionary](docs/data_dictionary.md)
- [Metric definitions](docs/metric_definitions.md)
- [Data quality](docs/data_quality.md)
- [Privacy](docs/privacy.md)
- [Case study](docs/case_study.md)
- [Architecture decision records](docs/adr/)

## Known limitations

- 2026 is a partial season.
- The dataset has no stable athlete ID, exact race date, location, course, weather or elevation.
- Country describes the athlete's country of representation, not the race location.
- CoachCox lacks several official-only fields.
- Performance comparisons are descriptive, not causal.
- The raw data are de-identified, not anonymous.

## Optional next steps

- public static dashboard export or free-tier hosting;
- automated dataset-version comparison;
- additional marts for event-level drill-down;
- a local, non-LLM documentation search;
- migration of the same medallion design to a cloud warehouse.
