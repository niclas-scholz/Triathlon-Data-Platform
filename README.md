# Triathlon Data Platform

[![CI](https://github.com/niclas-scholz/Triathlon-Data-Platform/actions/workflows/ci.yml/badge.svg)](https://github.com/niclas-scholz/Triathlon-Data-Platform/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.13-blue)
![uv](https://img.shields.io/badge/managed%20with-uv-de5fe9)
![Data licence](https://img.shields.io/badge/data%20licence-CC%20BY%204.0-lightgrey)

A local-first, reproducible data platform for the Zenodo **IRONMAN 4.0.0** dataset. The project
showcases data and analytics engineering fundamentals: source contracts, a medallion
architecture, deterministic data-quality handling, dimensional modelling, SQL marts, automated
tests, CI and an interactive Dash dashboard.

Everything runs on a laptop. No cloud services, paid APIs, notebooks, pandas, dbt, Docker or AI
components are used.

## Contents

- [Dataset](#dataset)
- [Architecture](#architecture)
- [Quick start](#quick-start)
- [Commands](#commands)
- [Dashboard](#dashboard)
- [Data model](#data-model)
- [Data quality](#data-quality)
- [Tests and CI](#tests-and-ci)
- [Git LFS](#git-lfs)
- [GitHub Pages](#github-pages)
- [Documentation](#documentation)
- [Known limitations](#known-limitations)

## Dataset

| Property | Value |
|---|---|
| Version | 4.0.0 |
| DOI | [10.5281/zenodo.23421027](https://doi.org/10.5281/zenodo.23421027) |
| Records | 3,632,230 |
| Columns | 27 |
| Size | 626,330,454 bytes |
| MD5 | `e72f60e8412dc2dc85b81200ea338bd4` |
| Licence | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |

The raw CSV is stored with Git LFS. See [Git LFS](#git-lfs) and the
[privacy notes](docs/privacy.md).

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
    G --> I[Static Plotly report]
```

The pipeline is batch-oriented and deterministic: each layer writes versioned output under
`data/<layer>/4.0.0/`, and re-running it is idempotent. Ingestion validates the source
checksum and row count against a fixed contract.

See [architecture.md](docs/architecture.md) for the detailed design and
[the ADRs](docs/adr/) for the decisions behind it.

## Quick start

### Prerequisites

- Python 3.13
- [`uv`](https://docs.astral.sh/uv/)
- [Git LFS](https://git-lfs.com/)
- Chrome and ChromeDriver for the Dash browser tests

### Setup

```bash
git clone https://github.com/niclas-scholz/Triathlon-Data-Platform.git
cd Triathlon-Data-Platform

git lfs install
git lfs pull
uv sync --frozen
```

If the CSV is only an LFS pointer, ingestion stops with a clear error. Run `git lfs pull` and
retry.

### Run the pipeline and dashboard

```bash
uv run tdp run
uv run tdp dashboard
```

`tdp run` builds Bronze → Silver → Gold from the raw CSV. The dashboard then serves at
<http://127.0.0.1:8050>.

## Commands

| Command | Purpose |
|---|---|
| `uv run tdp run` | Run the full Bronze → Silver → Gold pipeline on the raw CSV |
| `uv run tdp quality` | Print the latest quality report; exits non-zero on blocking failures |
| `uv run tdp dashboard` | Start the local Dash dashboard on Gold data |
| `uv run tdp export-site` | Export a static aggregate Plotly report to `site/` |
| `uv run tdp run --fixture --input tests/fixtures/synthetic_results.csv --output-dir /tmp/tdp-fixture` | Run the pipeline on the small synthetic fixture |
| `uv run ruff check .` | Lint the codebase |
| `uv run pytest --headless` | Run the full test suite |

All commands accept `--help` for details, e.g. `uv run tdp dashboard --port 8051`.

## Dashboard

![Dashboard preview](docs/images/dashboard.png)

Global filters: **year**, **race type** (`IM` by default), **age group**, **gender**, **country**
and **source**.

| Tab | What it shows |
|---|---|
| **Overview** | Participation, source composition, finish statuses and countries |
| **Top Stats** | Clean dataset-best performances, PRO record cards, category-best table and splits |
| **Performance** | Median finish trends, split profile and age-group comparisons |
| **Transitions** | Median transition times and transition share |
| **Data Quality** | Field coverage, split consistency and plausibility flags |

The dashboard reads Gold data only; it never scans the raw CSV or Silver Parquet interactively.

![Top Stats preview](docs/images/top-stats.png)

## Data model

Gold contains five dimensions, one fact table and six marts:

- **Dimensions:** `dim_race`, `dim_age_group`, `dim_country`, `dim_source`, `dim_finish_status`
- **Fact:** `fact_result`
- **Marts:** `mart_participation`, `mart_performance`, `mart_transitions`,
  `mart_finish_rates`, `mart_data_quality`, `mart_top_performances`

There is intentionally no athlete dimension because the source has no stable athlete identifier.
See the [data dictionary](docs/data_dictionary.md) and
[metric definitions](docs/metric_definitions.md) for column-level details and denominators.

## Data quality

### Verified full-dataset result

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

The generated quality report is written to `data/quality/4.0.0/quality_report.json` and
`.md`. Blocking errors fail the pipeline and `tdp quality`; warnings are documented in
[data_quality.md](docs/data_quality.md).

## Tests and CI

The test suite covers:

- source validation and Bronze manifests;
- Silver typing, sentinels and duplicate handling;
- blocking data-quality rules;
- full fixture pipeline and idempotency;
- Gold tables, referential integrity and metric denominators;
- project guardrails;
- Dash tabs, global filters and browser console errors;
- static site export and number formatting.

GitHub Actions checks out the repository **without LFS objects** and runs the suite against
`tests/fixtures/synthetic_results.csv`. CI also builds the wheel, installs it into a clean venv
and runs the fixture pipeline and static export from that install. CI never downloads the
626 MB CSV.

## Git LFS

The raw CSV exceeds GitHub's regular 100 MiB file limit and is stored through Git LFS.

```bash
git lfs install
git lfs track "data/raw/*.csv"
git lfs ls-files
```

Set the GitHub account's **Git LFS budget to `$0`** under
**Settings → Billing and licensing → Budgets and alerts**. A `$0` budget prevents overage
charges; usage beyond the included quota is blocked until the next billing cycle. Generated
Bronze, Silver, Gold and quality directories are ignored by Git.

## GitHub Pages

`uv run tdp export-site` writes a self-contained aggregate Plotly report to `site/`. The
charts support hover, zoom, pan and legend toggles; the public report excludes the row-level
Top Stats table.

The [Pages workflow](.github/workflows/pages.yml) builds the full Gold layer on pushes to
`main` and deploys the report with GitHub Actions. Enable
**Settings → Pages → Source: GitHub Actions** once. The report is then available at
<https://niclas-scholz.github.io/Triathlon-Data-Platform/>.

This workflow downloads the 626 MB Git LFS CSV on `main` builds. The test CI still uses only
the synthetic fixture.

## Documentation

- [Architecture](docs/architecture.md)
- [Data dictionary](docs/data_dictionary.md)
- [Metric definitions](docs/metric_definitions.md)
- [Data quality](docs/data_quality.md)
- [Privacy](docs/privacy.md)
- [Case study](docs/case_study.md)
- [Architecture decision records](docs/adr/)
  - [001 Local Polars + DuckDB](docs/adr/001-local-polars-duckdb.md)
  - [002 Batch medallion architecture](docs/adr/002-batch-medallion.md)
  - [003 Result grain and deduplication](docs/adr/003-result-grain-and-deduplication.md)
  - [004 No athlete dimension](docs/adr/004-no-athlete-dimension.md)
  - [005 Git LFS](docs/adr/005-git-lfs.md)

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
