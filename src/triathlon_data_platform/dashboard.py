"""Local Plotly Dash dashboard backed only by Gold-layer data."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import duckdb
import polars as pl
from dash import Dash, Input, Output, dash_table, dcc, html

from . import charts
from .config import ASSETS_DIR
from .formatting import format_duration as _hours


def _fetch(gold_db: Path, query: str, params: list[Any] | None = None) -> pl.DataFrame:
    connection = duckdb.connect(str(gold_db), read_only=True)
    try:
        arrow = connection.sql(query, params=params or None).to_arrow_table()
    finally:
        connection.close()
    return pl.from_arrow(arrow)


def _distinct(gold_db: Path, query: str) -> list[Any]:
    return _fetch(gold_db, query).to_series().to_list()


def _filter_options(gold_db: Path) -> dict[str, list[dict[str, Any]]]:
    years = sorted(_distinct(gold_db, "SELECT DISTINCT race_year FROM dim_race ORDER BY race_year"))
    race_types = _distinct(gold_db, "SELECT DISTINCT race_type FROM dim_race ORDER BY race_type")
    age_groups = _distinct(
        gold_db,
        "SELECT DISTINCT age_group_key FROM dim_age_group "
        "WHERE age_group_category <> 'UNKNOWN' ORDER BY age_group_key",
    )
    genders = _distinct(gold_db, "SELECT DISTINCT gender FROM dim_age_group ORDER BY gender")
    countries = _distinct(
        gold_db, "SELECT DISTINCT country_display FROM dim_country ORDER BY country_display"
    )
    sources = _distinct(gold_db, "SELECT DISTINCT source_name FROM dim_source ORDER BY source_name")
    return {
        "years": [{"label": str(value), "value": int(value)} for value in years],
        "race_types": [{"label": "All", "value": "ALL"}]
        + [{"label": value, "value": value} for value in race_types],
        "age_groups": [{"label": value, "value": value} for value in age_groups],
        "genders": [{"label": "All", "value": "ALL"}]
        + [{"label": value, "value": value} for value in genders],
        "countries": [{"label": value, "value": value} for value in countries],
        "sources": [{"label": "All", "value": "ALL"}]
        + [{"label": value, "value": value} for value in sources],
    }


def _state(
    years: list[int] | None,
    race_type: str,
    age_groups: list[str] | None,
    gender: str,
    countries: list[str] | None,
    source: str,
) -> dict[str, Any]:
    return {
        "years": years or [],
        "race_type": race_type,
        "age_groups": age_groups or [],
        "gender": gender,
        "countries": countries or [],
        "source": source,
    }


def _where(state: dict[str, Any]) -> tuple[str, list[Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if state["years"]:
        placeholders = ", ".join("?" for _ in state["years"])
        clauses.append(f"race_year IN ({placeholders})")
        params.extend(state["years"])
    if state["race_type"] != "ALL":
        clauses.append("race_type = ?")
        params.append(state["race_type"])
    if state["age_groups"]:
        placeholders = ", ".join("?" for _ in state["age_groups"])
        clauses.append(f"age_group_normalized IN ({placeholders})")
        params.extend(state["age_groups"])
    if state["gender"] != "ALL":
        clauses.append("gender = ?")
        params.append(state["gender"])
    if state["countries"]:
        placeholders = ", ".join("?" for _ in state["countries"])
        clauses.append(f"country_display IN ({placeholders})")
        params.extend(state["countries"])
    if state["source"] != "ALL":
        clauses.append("source = ?")
        params.append(state["source"])
    return ("WHERE " + " AND ".join(clauses) if clauses else ""), params


def _with_extra(where: str, extra: list[str]) -> str:
    conditions = []
    if where:
        conditions.append(where.removeprefix("WHERE "))
    conditions.extend(extra)
    return "WHERE " + " AND ".join(conditions) if conditions else ""


def _percent(value: Any) -> str:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return "—"
    return f"{float(value):.1%}"


def _kpi(label: str, value: str, hint: str, kpi_id: str | None = None) -> html.Div:
    value_props: dict[str, str] = {"className": "kpi-value"}
    if kpi_id is not None:
        value_props["id"] = kpi_id
    return html.Div(
        [
            html.Div(label, className="kpi-label"),
            html.Div(value, **value_props),
            html.Div(hint, className="kpi-hint"),
        ],
        className="kpi",
    )


def _record_card(title: str, row: dict[str, Any] | None) -> html.Div:
    if row is None:
        return html.Div(
            [
                html.Div(title, className="record-title"),
                html.Div("No eligible result", className="record-value"),
                html.Div(
                    "No complete, plausible performance matches the filters.",
                    className="record-meta",
                ),
            ],
            className="record-card",
        )
    splits = " · ".join(
        f"{label} {_hours(row[column])}"
        for label, column in (
            ("Swim", "swim_sec"),
            ("T1", "t1_sec"),
            ("Bike", "bike_sec"),
            ("T2", "t2_sec"),
            ("Run", "run_sec"),
        )
    )
    return html.Div(
        [
            html.Div(title, className="record-title"),
            html.Div(_hours(row["overall_sec"]), className="record-value"),
            html.Div(row["event_name"], className="record-event"),
            html.Div(
                f"{row['race_year']} · {row['country_display']} · {row['age_group_normalized']}",
                className="record-meta",
            ),
            html.Div(splits, className="record-splits"),
        ],
        className="record-card",
    )


def _graph(graph_id: str) -> dcc.Graph:
    return dcc.Graph(
        id=graph_id,
        config={"displayModeBar": False, "responsive": True},
        className="chart-card",
        style={"height": "420px"},
    )


def _layout(options: dict[str, list[dict[str, Any]]]) -> html.Div:
    filters = html.Div(
        [
            html.Div(
                [
                    html.Label("Years"),
                    dcc.Dropdown(
                        id="filter-years",
                        options=options["years"],
                        value=[],
                        multi=True,
                        placeholder="All years",
                    ),
                ]
            ),
            html.Div(
                [
                    html.Label("Race type"),
                    dcc.Dropdown(id="filter-race-type", options=options["race_types"], value="IM"),
                ]
            ),
            html.Div(
                [
                    html.Label("Age groups"),
                    dcc.Dropdown(
                        id="filter-age-groups",
                        options=options["age_groups"],
                        value=[],
                        multi=True,
                        placeholder="All age groups",
                    ),
                ]
            ),
            html.Div(
                [
                    html.Label("Gender"),
                    dcc.Dropdown(id="filter-gender", options=options["genders"], value="ALL"),
                ]
            ),
            html.Div(
                [
                    html.Label("Countries"),
                    dcc.Dropdown(
                        id="filter-countries",
                        options=options["countries"],
                        value=[],
                        multi=True,
                        placeholder="All countries",
                    ),
                ]
            ),
            html.Div(
                [
                    html.Label("Source"),
                    dcc.Dropdown(id="filter-source", options=options["sources"], value="ALL"),
                ]
            ),
        ],
        className="filters",
    )

    overview = html.Div(
        [
            html.Div(id="overview-kpis", className="kpis"),
            html.Div(
                [
                    _graph("overview-participation"),
                    _graph("overview-sources"),
                    _graph("overview-status"),
                    _graph("overview-countries"),
                ],
                className="chart-grid",
            ),
        ]
    )
    top = html.Div(
        [
            html.Div(id="top-record-cards", className="record-grid"),
            html.H3("Best performance by race type and gender"),
            dash_table.DataTable(
                id="top-table",
                columns=[],
                data=[],
                row_selectable="single",
                selected_rows=[],
                style_table={"overflowX": "auto"},
                style_header={"backgroundColor": "#F7F9FC", "fontWeight": "bold"},
                style_cell={"padding": "8px", "border": "1px solid #E4E7EB"},
            ),
            dcc.Store(id="top-splits-store", data=[]),
            _graph("top-splits"),
            html.Div(
                "Record cards compare IM/HIM × men/women in the PRO divisions. "
                "The table shows the best eligible Male/Female result for IM and HIM. "
                "Year, age group, country and source filters apply; race type and gender "
                "filters are ignored here. Athlete names are not present in the source "
                "dataset; these are dataset records, not official world records.",
                className="notice",
            ),
        ]
    )
    performance = html.Div(
        [
            html.Div(
                [
                    _graph("performance-trend"),
                    _graph("performance-splits"),
                    _graph("performance-age-groups"),
                ],
                className="chart-grid",
            ),
            html.Div(
                "Age groups: M/F indicate male/female; numbers show the age range; "
                "PRO marks professional divisions; PC/HC and relay/team labels are "
                "source-specific categories. Performance comparisons are descriptive; "
                "course, weather and elevation are unavailable. Time charts keep IM and HIM "
                "separate when both are selected.",
                className="notice",
            ),
        ]
    )
    transitions = html.Div(
        [_graph("transitions-medians"), _graph("transitions-share")],
        className="chart-grid",
    )
    quality = html.Div(
        [
            html.Div(id="quality-kpis", className="kpis"),
            html.Div(
                [_graph("quality-coverage"), _graph("quality-rates")],
                className="chart-grid",
            ),
            html.Div(
                "2026 is a partial season. Missing official-only fields in CoachCox "
                "records are expected source limitations.",
                className="notice",
            ),
        ]
    )

    return html.Div(
        [
            html.H1("Triathlon Data Platform"),
            html.P(
                "Zenodo 4.0.0 · 3.6 million athlete-race records · "
                "local Bronze/Silver/Gold pipeline",
                className="subtitle",
            ),
            html.P(
                "IM = IRONMAN full distance · HIM = IRONMAN 70.3 half distance",
                className="subtitle",
            ),
            filters,
            dcc.Tabs(
                id="dashboard-tabs",
                value="tab-overview",
                children=[
                    dcc.Tab(
                        label="Overview", value="tab-overview", id="tab-overview", children=overview
                    ),
                    dcc.Tab(label="Top Stats", value="tab-top", id="tab-top", children=top),
                    dcc.Tab(
                        label="Performance",
                        value="tab-performance",
                        id="tab-performance",
                        children=performance,
                    ),
                    dcc.Tab(
                        label="Transitions",
                        value="tab-transitions",
                        id="tab-transitions",
                        children=transitions,
                    ),
                    dcc.Tab(
                        label="Data Quality",
                        value="tab-quality",
                        id="tab-quality",
                        children=quality,
                    ),
                ],
            ),
        ],
        className="app",
    )


def _overview_summary(gold_db: Path, state: dict[str, Any]) -> dict[str, Any]:
    where, params = _where(state)
    row = _fetch(
        gold_db,
        f"""
        SELECT
            count(*) AS result_count,
            count(DISTINCT race_key) FILTER (WHERE NOT is_unattributed) AS race_count,
            count(*) FILTER (WHERE status_key = 'FIN') * 1.0
                / nullif(count(*) FILTER (WHERE status_key <> 'UNKNOWN'), 0) AS finish_rate,
            median(overall_sec)
                FILTER (WHERE status_key = 'FIN' AND overall_sec IS NOT NULL) AS median_overall_sec,
            median(overall_sec) FILTER (
                WHERE status_key = 'FIN' AND overall_sec IS NOT NULL AND race_type = 'IM'
            ) AS median_overall_im_sec,
            median(overall_sec) FILTER (
                WHERE status_key = 'FIN' AND overall_sec IS NOT NULL AND race_type = 'HIM'
            ) AS median_overall_him_sec,
            count(*) FILTER (WHERE status_key = 'DNF') * 1.0
                / nullif(count(*) FILTER (WHERE status_key <> 'UNKNOWN'), 0) AS dnf_rate,
            count(*) FILTER (WHERE t1_sec IS NOT NULL) * 1.0 / count(*) AS t1_coverage,
            count(*) FILTER (WHERE t2_sec IS NOT NULL) * 1.0 / count(*) AS t2_coverage
        FROM analytics_result
        {where}
        """,
        params,
    ).to_dicts()[0]
    return row


def _overview_kpis(gold_db: Path, state: dict[str, Any]) -> list[html.Div]:
    row = _overview_summary(gold_db, state)
    if state["race_type"] == "ALL":
        median_cards = [
            _kpi(
                "Median finish · IM",
                _hours(row["median_overall_im_sec"]),
                "IM finishers with valid overall time",
                kpi_id="median-finish-im",
            ),
            _kpi(
                "Median finish · HIM",
                _hours(row["median_overall_him_sec"]),
                "HIM finishers with valid overall time",
                kpi_id="median-finish-him",
            ),
        ]
    else:
        median_cards = [
            _kpi(
                "Median finish",
                _hours(row["median_overall_sec"]),
                "Finishers with valid overall time",
                kpi_id="median-finish",
            )
        ]
    return [
        _kpi(
            "Result records",
            f"{row['result_count']:,}",
            "Athlete-race rows after deterministic deduplication",
            kpi_id="overview-result-count",
        ),
        _kpi("Race editions", f"{row['race_count']:,}", "Distinct attributed race editions"),
        _kpi("Finisher share", _percent(row["finish_rate"]), "Known finish statuses only"),
        *median_cards,
        _kpi("DNF rate", _percent(row["dnf_rate"]), "Known finish statuses only"),
        _kpi(
            "T1 / T2 coverage",
            f"{_percent(row['t1_coverage'])} / {_percent(row['t2_coverage'])}",
            "Positive transition times",
        ),
    ]


def _overview_frames(gold_db: Path, state: dict[str, Any]) -> tuple[pl.DataFrame, ...]:
    where, params = _where(state)
    participation = _fetch(
        gold_db,
        f"""
        SELECT race_year, race_type, sum(result_count) AS result_count
        FROM mart_participation {where}
        GROUP BY ALL
        """,
        params,
    )
    sources = _fetch(
        gold_db,
        f"""
        SELECT race_type, source, sum(result_count) AS result_count
        FROM mart_participation {where}
        GROUP BY ALL
        """,
        params,
    )
    statuses = _fetch(
        gold_db,
        f"""
        SELECT
            race_type,
            sum(finisher_count) AS finisher_count,
            sum(dnf_count) AS dnf_count,
            sum(dns_count) AS dns_count,
            sum(dq_count) AS dq_count,
            sum(unknown_status_count) AS unknown_status_count
        FROM mart_participation {where}
        GROUP BY ALL
        """,
        params,
    )
    countries = _fetch(
        gold_db,
        f"""
        SELECT country_display, sum(result_count) AS result_count
        FROM mart_participation {where}
        GROUP BY ALL
        ORDER BY result_count DESC
        LIMIT 10
        """,
        params,
    )
    return participation, sources, statuses, countries


def _top_record_cards(gold_db: Path, state: dict[str, Any]) -> list[html.Div]:
    card_state = _state(state["years"], "ALL", [], "ALL", state["countries"], state["source"])
    where, params = _where(card_state)
    condition = _with_extra(where, ["age_group_normalized IN ('MPRO', 'FPRO')"])
    frame = _fetch(
        gold_db,
        f"""
        SELECT *
        FROM mart_top_performances
        {condition}
        QUALIFY row_number() OVER (
            PARTITION BY race_type, gender
            ORDER BY overall_sec, race_year, event_name, result_id
        ) = 1
        """,
        params,
    )
    lookup = {(row["race_type"], row["gender"]): row for row in frame.to_dicts()}
    return [
        _record_card("IM · Men", lookup.get(("IM", "Male"))),
        _record_card("IM · Women", lookup.get(("IM", "Female"))),
        _record_card("HIM · Men", lookup.get(("HIM", "Male"))),
        _record_card("HIM · Women", lookup.get(("HIM", "Female"))),
    ]


def _top_frame(gold_db: Path, state: dict[str, Any]) -> pl.DataFrame:
    table_state = _state(
        state["years"], "ALL", state["age_groups"], "ALL", state["countries"], state["source"]
    )
    where, params = _where(table_state)
    return _fetch(
        gold_db,
        f"""
        SELECT *
        FROM mart_top_performances {where}
        QUALIFY row_number() OVER (
            PARTITION BY race_type, gender
            ORDER BY overall_sec, race_year, event_name, result_id
        ) = 1
        ORDER BY
            CASE race_type WHEN 'IM' THEN 0 ELSE 1 END,
            CASE gender WHEN 'Male' THEN 0 ELSE 1 END
        """,
        params,
    )


def _top_table_payload(frame: pl.DataFrame) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    if frame.is_empty():
        return [], []
    display = frame.with_columns(
        pl.col("overall_sec").map_elements(_hours, return_dtype=pl.String).alias("overall_time"),
        pl.col("swim_sec").map_elements(_hours, return_dtype=pl.String).alias("swim_time"),
        pl.col("t1_sec").map_elements(_hours, return_dtype=pl.String).alias("t1_time"),
        pl.col("bike_sec").map_elements(_hours, return_dtype=pl.String).alias("bike_time"),
        pl.col("t2_sec").map_elements(_hours, return_dtype=pl.String).alias("t2_time"),
        pl.col("run_sec").map_elements(_hours, return_dtype=pl.String).alias("run_time"),
    ).select(
        "race_type",
        "gender",
        "overall_time",
        "event_name",
        "race_year",
        "country_display",
        "age_group_normalized",
        "source",
        "swim_time",
        "t1_time",
        "bike_time",
        "t2_time",
        "run_time",
    )
    columns = [
        {"name": "Type", "id": "race_type"},
        {"name": "Gender", "id": "gender"},
        {"name": "Overall (hh:mm)", "id": "overall_time"},
        {"name": "Event", "id": "event_name"},
        {"name": "Year", "id": "race_year"},
        {"name": "Country", "id": "country_display"},
        {"name": "Age group", "id": "age_group_normalized"},
        {"name": "Source", "id": "source"},
        {"name": "Swim (hh:mm)", "id": "swim_time"},
        {"name": "T1 (hh:mm)", "id": "t1_time"},
        {"name": "Bike (hh:mm)", "id": "bike_time"},
        {"name": "T2 (hh:mm)", "id": "t2_time"},
        {"name": "Run (hh:mm)", "id": "run_time"},
    ]
    return display.to_dicts(), columns


def _top_split_frame(frame: pl.DataFrame, selected_rows: list[int] | None) -> pl.DataFrame:
    if frame.is_empty():
        return pl.DataFrame()
    index = selected_rows[0] if selected_rows else 0
    if index is None or index < 0 or index >= frame.height:
        index = 0
    row = frame.slice(index, 1).to_dicts()[0]
    return pl.DataFrame(
        [
            {"discipline": discipline, "median_sec": row[column]}
            for discipline, column in (
                ("Swim", "swim_sec"),
                ("T1", "t1_sec"),
                ("Bike", "bike_sec"),
                ("T2", "t2_sec"),
                ("Run", "run_sec"),
                ("Overall", "overall_sec"),
            )
        ]
    )


def _performance_frames(gold_db: Path, state: dict[str, Any]) -> tuple[pl.DataFrame, ...]:
    where, params = _where(state)
    condition = _with_extra(where, ["status_key = 'FIN'", "overall_sec IS NOT NULL"])
    trend = _fetch(
        gold_db,
        f"""
        SELECT race_year, race_type, median(overall_sec) AS median_overall_sec
        FROM analytics_result {condition}
        GROUP BY ALL
        """,
        params,
    )
    split_frame = _fetch(
        gold_db,
        f"""
        SELECT
            race_type,
            median(swim_sec) FILTER (WHERE swim_sec IS NOT NULL) AS swim_sec,
            median(t1_sec) FILTER (WHERE t1_sec IS NOT NULL) AS t1_sec,
            median(bike_sec) FILTER (WHERE bike_sec IS NOT NULL) AS bike_sec,
            median(t2_sec) FILTER (WHERE t2_sec IS NOT NULL) AS t2_sec,
            median(run_sec) FILTER (WHERE run_sec IS NOT NULL) AS run_sec,
            median(overall_sec) AS overall_sec
        FROM analytics_result {condition}
        GROUP BY ALL
        """,
        params,
    )
    if split_frame.is_empty():
        splits = split_frame
    else:
        splits = split_frame.unpivot(
            ["swim_sec", "t1_sec", "bike_sec", "t2_sec", "run_sec", "overall_sec"],
            index=["race_type"],
            variable_name="discipline",
            value_name="median_sec",
        ).with_columns(
            pl.col("discipline").str.to_lowercase().str.strip_suffix("_sec").str.to_titlecase()
        )
    age_groups = _fetch(
        gold_db,
        f"""
        SELECT
            age_group_normalized,
            race_type,
            median(overall_sec) AS median_overall_sec,
            count(*) AS n
        FROM analytics_result {condition}
        GROUP BY ALL
        HAVING count(*) >= 20
        """,
        params,
    )
    return trend, splits, age_groups


def _transition_frames(gold_db: Path, state: dict[str, Any]) -> tuple[pl.DataFrame, pl.DataFrame]:
    where, params = _where(state)
    condition = _with_extra(
        where,
        [
            "status_key = 'FIN'",
            "t1_sec IS NOT NULL",
            "t2_sec IS NOT NULL",
            "overall_sec IS NOT NULL",
        ],
    )
    median_row = _fetch(
        gold_db,
        f"""
        SELECT race_type, median(t1_sec) AS t1_sec, median(t2_sec) AS t2_sec
        FROM analytics_result {condition}
        GROUP BY ALL
        """,
        params,
    )
    if median_row.is_empty():
        medians = median_row
    else:
        medians = median_row.unpivot(
            ["t1_sec", "t2_sec"],
            index=["race_type"],
            variable_name="transition",
            value_name="median_sec",
        ).with_columns(pl.col("transition").str.to_uppercase())
    share = _fetch(
        gold_db,
        f"""
        SELECT race_type, median((t1_sec + t2_sec) / overall_sec * 100.0) AS median_share_pct
        FROM analytics_result {condition}
        GROUP BY ALL
        """,
        params,
    )
    return medians, share


def _quality_summary(gold_db: Path, state: dict[str, Any]) -> dict[str, Any]:
    where, params = _where(state)
    row = _fetch(
        gold_db,
        f"""
        SELECT
            sum(record_count) AS record_count,
            sum(missing_event_id_count) AS missing_event_id_count,
            sum(missing_finish_status_count) AS missing_finish_status_count,
            sum(missing_country_iso2_count) AS missing_country_iso2_count,
            sum(split_consistent_rows) AS split_consistent_rows,
            sum(split_complete_rows) AS split_complete_rows,
            sum(plausibility_flagged_rows) AS plausibility_flagged_rows
        FROM mart_data_quality {where}
        """,
        params,
    ).to_dicts()[0]
    row = {key: value or 0 for key, value in row.items()}
    return row


def _quality_kpis(gold_db: Path, state: dict[str, Any]) -> list[html.Div]:
    row = _quality_summary(gold_db, state)
    total = row["record_count"]
    split_rate = (
        (row["split_consistent_rows"] / row["split_complete_rows"])
        if row["split_complete_rows"]
        else None
    )
    return [
        _kpi(
            "Unattributed records",
            f"{row['missing_event_id_count']:,}",
            "Retained in fact, excluded from race-level marts",
        ),
        _kpi(
            "Unknown finish status",
            f"{row['missing_finish_status_count']:,}",
            "Reported separately from FIN/DNF/DNS/DQ",
        ),
        _kpi(
            "Missing country ISO",
            _percent(row["missing_country_iso2_count"] / total if total else None),
            "Official-only field",
        ),
        _kpi("Split consistency", _percent(split_rate), "Within 1 second where all times exist"),
        _kpi(
            "Plausibility flags",
            f"{row['plausibility_flagged_rows']:,}",
            "Distance-specific warning bounds",
        ),
        _kpi(
            "Quality rows",
            f"{total:,}",
            "Primary result records in selected slice",
            kpi_id="quality-row-count",
        ),
    ]


def _quality_frames(gold_db: Path, state: dict[str, Any]) -> tuple[pl.DataFrame, pl.DataFrame]:
    where, params = _where(state)
    base = _fetch(
        gold_db,
        f"""
        SELECT
            source,
            race_type,
            sum(record_count) AS record_count,
            sum(missing_country_iso2_count) AS missing_country_iso2_count,
            sum(missing_overall_time_count) AS missing_overall_time_count,
            sum(missing_t1_count) AS missing_t1_count,
            sum(missing_t2_count) AS missing_t2_count,
            sum(split_consistent_rows) AS split_consistent_rows,
            sum(split_complete_rows) AS split_complete_rows,
            sum(plausibility_flagged_rows) AS plausibility_flagged_rows
        FROM mart_data_quality {where}
        GROUP BY ALL
        """,
        params,
    )
    if base.is_empty():
        return base, base
    count_columns = [
        "record_count",
        "missing_country_iso2_count",
        "missing_overall_time_count",
        "missing_t1_count",
        "missing_t2_count",
        "split_consistent_rows",
        "split_complete_rows",
        "plausibility_flagged_rows",
    ]
    coverage_base = base.group_by("source").agg(pl.col(count_columns).sum())
    coverage = coverage_base.with_columns(
        (1 - pl.col("missing_country_iso2_count") / pl.col("record_count")).alias("country_iso2"),
        (1 - pl.col("missing_overall_time_count") / pl.col("record_count")).alias("overall_time"),
        (1 - pl.col("missing_t1_count") / pl.col("record_count")).alias("t1"),
        (1 - pl.col("missing_t2_count") / pl.col("record_count")).alias("t2"),
    ).unpivot(
        ["country_iso2", "overall_time", "t1", "t2"],
        index=["source"],
        variable_name="field",
        value_name="coverage",
    )
    split_denominator = (
        pl.when(pl.col("split_complete_rows") > 0)
        .then(pl.col("split_complete_rows").cast(pl.Float64))
        .otherwise(None)
    )
    rates_base = base.group_by("race_type").agg(pl.col(count_columns).sum())
    rates = rates_base.with_columns(
        (pl.col("split_consistent_rows").cast(pl.Float64) / split_denominator).alias(
            "split_consistency_rate"
        ),
        (pl.col("plausibility_flagged_rows") / pl.col("record_count")).alias(
            "plausibility_flag_rate"
        ),
    ).select("race_type", "split_consistency_rate", "plausibility_flag_rate")
    return coverage, rates


def create_app(gold_db: Path) -> Dash:
    gold_db = gold_db.resolve()
    options = _filter_options(gold_db)
    app = Dash(
        __name__,
        assets_folder=str(ASSETS_DIR),
        title="Triathlon Data Platform",
    )
    app.layout = _layout(options)
    inputs = [
        Input("dashboard-tabs", "value"),
        Input("filter-years", "value"),
        Input("filter-race-type", "value"),
        Input("filter-age-groups", "value"),
        Input("filter-gender", "value"),
        Input("filter-countries", "value"),
        Input("filter-source", "value"),
    ]

    @app.callback(
        [
            Output("overview-kpis", "children"),
            Output("overview-participation", "figure"),
            Output("overview-sources", "figure"),
            Output("overview-status", "figure"),
            Output("overview-countries", "figure"),
        ],
        inputs,
    )
    def update_overview(tab, years, race_type, age_groups, gender, countries, source):
        if tab != "tab-overview":
            return (
                [],
                charts.empty_figure("Participation by year"),
                charts.empty_figure("Results by race type and source"),
                charts.empty_figure("Finish-status distribution"),
                charts.empty_figure("Top countries by result records"),
            )
        state = _state(years, race_type, age_groups, gender, countries, source)
        participation, sources, statuses, country_frame = _overview_frames(gold_db, state)
        return (
            _overview_kpis(gold_db, state),
            charts.participation_trend(participation),
            charts.source_composition(sources),
            charts.status_distribution(statuses),
            charts.top_countries(country_frame),
        )

    @app.callback(
        [
            Output("top-record-cards", "children"),
            Output("top-table", "data"),
            Output("top-table", "columns"),
            Output("top-splits-store", "data"),
            Output("top-table", "selected_rows"),
        ],
        inputs,
    )
    def update_top(tab, years, race_type, age_groups, gender, countries, source):
        if tab != "tab-top":
            return [], [], [], [], []
        state = _state(years, race_type, age_groups, gender, countries, source)
        frame = _top_frame(gold_db, state)
        data, columns = _top_table_payload(frame)
        splits = frame.select(
            ["swim_sec", "t1_sec", "bike_sec", "t2_sec", "run_sec", "overall_sec"]
        ).to_dicts()
        return _top_record_cards(gold_db, state), data, columns, splits, []

    @app.callback(
        Output("top-splits", "figure"),
        [
            Input("dashboard-tabs", "value"),
            Input("top-splits-store", "data"),
            Input("top-table", "selected_rows"),
        ],
    )
    def update_top_splits(tab, stored_splits, selected_rows):
        if tab != "tab-top":
            return charts.empty_figure("Selected performance splits")
        frame = pl.DataFrame(stored_splits) if stored_splits else pl.DataFrame()
        return charts.split_profile(
            _top_split_frame(frame, selected_rows),
            title="Selected performance splits",
        )

    @app.callback(
        [
            Output("performance-trend", "figure"),
            Output("performance-splits", "figure"),
            Output("performance-age-groups", "figure"),
        ],
        inputs,
    )
    def update_performance(tab, years, race_type, age_groups, gender, countries, source):
        if tab != "tab-performance":
            return (
                charts.empty_figure("Median finish time by year"),
                charts.empty_figure("Median split profile"),
                charts.empty_figure("Median finish time by age group"),
            )
        state = _state(years, race_type, age_groups, gender, countries, source)
        trend, splits, age_frame = _performance_frames(gold_db, state)
        return (
            charts.performance_trend(trend),
            charts.split_profile(splits),
            charts.age_group_performance(age_frame),
        )

    @app.callback(
        [
            Output("transitions-medians", "figure"),
            Output("transitions-share", "figure"),
        ],
        inputs,
    )
    def update_transitions(tab, years, race_type, age_groups, gender, countries, source):
        if tab != "tab-transitions":
            return (
                charts.empty_figure("Median transition times"),
                charts.empty_figure("Transition share of overall time"),
            )
        state = _state(years, race_type, age_groups, gender, countries, source)
        medians, share = _transition_frames(gold_db, state)
        return (
            charts.transition_medians(medians),
            charts.transition_share(share),
        )

    @app.callback(
        [
            Output("quality-kpis", "children"),
            Output("quality-coverage", "figure"),
            Output("quality-rates", "figure"),
        ],
        inputs,
    )
    def update_quality(tab, years, race_type, age_groups, gender, countries, source):
        if tab != "tab-quality":
            return (
                [],
                charts.empty_figure("Field coverage by source"),
                charts.empty_figure("Consistency and plausibility by race type"),
            )
        state = _state(years, race_type, age_groups, gender, countries, source)
        coverage, rates = _quality_frames(gold_db, state)
        return (
            _quality_kpis(gold_db, state),
            charts.quality_coverage(coverage),
            charts.quality_rates(rates),
        )

    return app
