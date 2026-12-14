"""Static aggregate Plotly report for GitHub Pages."""

from __future__ import annotations

from datetime import UTC, datetime
from html import escape
from pathlib import Path

import plotly.graph_objects as go

from . import charts
from .config import ASSETS_DIR, DATASET_DOI, DATASET_VERSION
from .dashboard import (
    _hours,
    _overview_frames,
    _overview_summary,
    _percent,
    _performance_frames,
    _quality_frames,
    _quality_summary,
    _state,
    _transition_frames,
)


def _kpi(label: str, value: str, hint: str) -> str:
    return (
        '<div class="kpi">'
        f'<div class="kpi-label">{escape(label)}</div>'
        f'<div class="kpi-value">{escape(value)}</div>'
        f'<div class="kpi-hint">{escape(hint)}</div>'
        "</div>"
    )


def _figure_html(figure: go.Figure, index: int) -> str:
    return figure.to_html(
        full_html=False,
        include_plotlyjs=index == 0,
        div_id=f"chart-{index}",
        config={"responsive": True, "displaylogo": False},
    )


def export_site(gold_db: Path, output_dir: Path) -> Path:
    if not gold_db.is_file():
        raise FileNotFoundError(f"Gold database not found: {gold_db}. Run 'tdp run' first.")
    gold_db = gold_db.resolve()
    output_dir = output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    state = _state([], "ALL", [], "ALL", [], "ALL")

    overview = _overview_summary(gold_db, state)
    participation, sources, statuses, countries = _overview_frames(gold_db, state)
    trend, splits, age_groups = _performance_frames(gold_db, state)
    medians, transition_share = _transition_frames(gold_db, state)
    coverage, rates = _quality_frames(gold_db, state)
    quality = _quality_summary(gold_db, state)

    quality_total = quality["record_count"]
    split_rate = (
        quality["split_consistent_rows"] / quality["split_complete_rows"]
        if quality["split_complete_rows"]
        else None
    )
    sections: list[tuple[str, str, str, list[str], list[go.Figure]]] = [
        (
            "overview",
            "Overview",
            "Participation, finish status and country representation across the full dataset.",
            [
                _kpi(
                    "Result records", f"{overview['result_count']:,}", "Primary athlete-race rows"
                ),
                _kpi("Race editions", f"{overview['race_count']:,}", "Attributed race editions"),
                _kpi("Finisher share", _percent(overview["finish_rate"]), "Known statuses only"),
                _kpi(
                    "Median finish · IM",
                    _hours(overview["median_overall_im_sec"]),
                    "IM finishers with time",
                ),
                _kpi(
                    "Median finish · HIM",
                    _hours(overview["median_overall_him_sec"]),
                    "HIM finishers with time",
                ),
                _kpi("DNF rate", _percent(overview["dnf_rate"]), "Known statuses only"),
                _kpi(
                    "T1 / T2 coverage",
                    f"{_percent(overview['t1_coverage'])} / {_percent(overview['t2_coverage'])}",
                    "Positive transition times",
                ),
            ],
            [
                charts.participation_trend(participation),
                charts.source_composition(sources),
                charts.status_distribution(statuses),
                charts.top_countries(countries),
            ],
        ),
        (
            "performance",
            "Performance",
            "Median finish and split times keep IM and HIM separate. "
            "Comparisons are descriptive; course and weather are unavailable.",
            [],
            [
                charts.performance_trend(trend),
                charts.split_profile(splits),
                charts.age_group_performance(age_groups),
            ],
        ),
        (
            "transitions",
            "Transitions",
            "Median T1/T2 times and their share of overall time "
            "for finishers with complete values.",
            [],
            [charts.transition_medians(medians), charts.transition_share(transition_share)],
        ),
        (
            "quality",
            "Data Quality",
            "Aggregate coverage, split consistency and plausibility flags. "
            "2026 is a partial season.",
            [
                _kpi(
                    "Unattributed records",
                    f"{quality['missing_event_id_count']:,}",
                    "Retained and reported separately",
                ),
                _kpi(
                    "Unknown finish status",
                    f"{quality['missing_finish_status_count']:,}",
                    "Not treated as DNF",
                ),
                _kpi(
                    "Missing country ISO",
                    _percent(
                        quality["missing_country_iso2_count"] / quality_total
                        if quality_total
                        else None
                    ),
                    "Raw source coverage",
                ),
                _kpi("Split consistency", _percent(split_rate), "Within one second"),
                _kpi(
                    "Plausibility flags",
                    f"{quality['plausibility_flagged_rows']:,}",
                    "Distance-specific warning bounds",
                ),
            ],
            [charts.quality_coverage(coverage), charts.quality_rates(rates)],
        ),
    ]

    chart_index = 0
    section_html: list[str] = []
    navigation: list[str] = []
    for section_id, title, description, kpis, figures in sections:
        navigation.append(f'<a href="#{section_id}">{escape(title)}</a>')
        figure_html: list[str] = []
        for figure in figures:
            figure_html.append(f'<div class="chart-card">{_figure_html(figure, chart_index)}</div>')
            chart_index += 1
        kpi_html = f'<div class="kpis">{"".join(kpis)}</div>' if kpis else ""
        section_html.append(
            f'<section id="{section_id}">'
            f"<h2>{escape(title)}</h2>"
            f'<p class="section-description">{escape(description)}</p>'
            f"{kpi_html}"
            f'<div class="chart-grid">{"".join(figure_html)}</div>'
            "</section>"
        )

    css = (ASSETS_DIR / "theme.css").read_text(encoding="utf-8")
    css += """
.report { max-width: 1500px; margin: 0 auto; padding: 24px; }
.report-header h1 { margin: 0 0 8px; font-size: 28px; }
.report-header p { margin: 8px 0; }
.report-nav { display: flex; flex-wrap: wrap; gap: 16px; margin: 24px 0; }
.report-nav a { color: var(--tdp-primary); font-weight: 700; text-decoration: none; }
.report-section { margin: 32px 0; scroll-margin-top: 16px; }
.report-section h2 { margin: 0 0 8px; font-size: 20px; }
.section-description { color: var(--tdp-muted); margin: 0 0 16px; }
.report-footer { color: var(--tdp-muted); margin: 32px 0 8px; }
"""
    generated_at = datetime.now(UTC).isoformat(timespec="seconds")
    document = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description"
    content="Aggregate IRONMAN participation, performance and data-quality report.">
  <title>Interactive Triathlon Report</title>
  <style>{css}</style>
</head>
<body>
  <main class="report">
    <header class="report-header">
      <h1>Triathlon Data Platform</h1>
      <p>Zenodo {DATASET_VERSION} · aggregate public report</p>
      <p class="notice">
        All years, both race types and all sources. Hover, zoom, pan or toggle chart legends.
        No athlete-level records are published here.
      </p>
    </header>
    <nav class="report-nav">{"".join(navigation)}</nav>
    {"".join(section_html)}
    <footer class="report-footer">
      Generated {generated_at} from the Gold layer.
      Source: <a href="https://doi.org/{DATASET_DOI}">{DATASET_DOI}</a>.
    </footer>
  </main>
</body>
</html>
"""
    index_path = output_dir / "index.html"
    index_path.write_text(document, encoding="utf-8")
    return index_path
