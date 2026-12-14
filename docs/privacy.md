# Privacy and Data Handling

## Licence and attribution

The dataset is published under CC BY 4.0. The README and Bronze manifest cite DOI `10.5281/zenodo.23421027` and version 4.0.0.

## De-identified, not anonymous

Athlete names are absent, but event, age group, bib number and exact split times could theoretically be matched against public source results.

The project therefore follows these rules:

- do not attempt re-identification;
- do not join external athlete names;
- do not create athlete-level public views;
- publish only aggregated dashboard metrics;
- document residual risk;
- keep row-level exploration local.

## Git LFS

The raw CSV is intentionally stored in Git LFS because it is 626 MB and publicly licensed. This makes the raw rows available to repository users.

Set the GitHub LFS budget to `$0` to prevent overage charges. CI checks out without LFS objects and uses only the synthetic fixture.

## Dashboard

The Dash application reads Gold tables. It exposes aggregated metrics and filters, not bib-level records or exact split-time rows. The Top Stats page shows eligible race performances and splits but no athlete names, bib numbers or attempted identity matches.

The GitHub Pages report is a separate, aggregate-only export. It excludes Top Stats and publishes participation, median performance, transitions and data-quality charts only.

## Future public hosting

If a public demo is added later, it should use pre-aggregated Gold extracts only. The raw CSV and row-level Silver data should not be embedded into a hosted dashboard.
