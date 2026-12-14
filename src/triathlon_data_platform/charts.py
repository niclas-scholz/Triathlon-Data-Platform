"""Reusable Plotly chart functions. All data arriving here is pre-aggregated."""

from __future__ import annotations

import plotly.express as px
import plotly.graph_objects as go
import polars as pl

from .formatting import format_duration
from .theme import (
    DISCIPLINE_COLORS,
    RACE_TYPE_COLORS,
    SOURCE_COLORS,
    STATUS_COLORS,
    install_theme,
)

install_theme()


def empty_figure(title: str, message: str = "No data for the selected filters") -> go.Figure:
    figure = go.Figure()
    figure.add_annotation(text=message, showarrow=False, x=0.5, y=0.5)
    figure.update_layout(
        title=title,
        height=360,
        xaxis={"visible": False, "range": [0, 1]},
        yaxis={"visible": False, "range": [0, 1]},
    )
    return figure


def participation_trend(frame: pl.DataFrame) -> go.Figure:
    if frame.is_empty():
        return empty_figure("Participation by year")
    figure = px.line(
        frame.sort("race_year"),
        x="race_year",
        y="result_count",
        color="race_type",
        color_discrete_map=RACE_TYPE_COLORS,
        markers=True,
        title="Participation by year",
        labels={
            "race_year": "Year",
            "result_count": "Athlete-race records",
            "race_type": "Race type",
        },
    )
    figure.update_traces(hovertemplate="%{x}<br>%{y:,.0f} records<extra>%{fullData.name}</extra>")
    return figure


def source_composition(frame: pl.DataFrame) -> go.Figure:
    if frame.is_empty():
        return empty_figure("Results by race type and source")
    figure = px.bar(
        frame,
        x="race_type",
        y="result_count",
        color="source",
        color_discrete_map=SOURCE_COLORS,
        barmode="group",
        title="Results by race type and source",
        labels={
            "race_type": "Race type",
            "result_count": "Athlete-race records",
            "source": "Source",
        },
    )
    figure.update_traces(hovertemplate="%{x}<br>%{y:,.0f}<extra>%{fullData.name}</extra>")
    return figure


def status_distribution(frame: pl.DataFrame) -> go.Figure:
    if frame.is_empty():
        return empty_figure("Finish-status distribution")
    long = frame.unpivot(
        ["finisher_count", "dnf_count", "dns_count", "dq_count", "unknown_status_count"],
        index=["race_type"],
        variable_name="status",
        value_name="count",
    ).with_columns(
        pl.col("status")
        .str.strip_suffix("_count")
        .str.to_uppercase()
        .replace({"FINISHER": "FIN"})
        .alias("status")
    )
    figure = px.bar(
        long,
        x="race_type",
        y="count",
        color="status",
        color_discrete_map=STATUS_COLORS,
        barmode="group",
        title="Finish-status distribution",
        labels={"race_type": "Race type", "count": "Records", "status": "Status"},
    )
    figure.update_traces(hovertemplate="%{x}<br>%{y:,.0f}<extra>%{fullData.name}</extra>")
    return figure


def top_countries(frame: pl.DataFrame) -> go.Figure:
    if frame.is_empty():
        return empty_figure("Top countries by result records")
    figure = px.bar(
        frame.sort("result_count"),
        x="result_count",
        y="country_display",
        title="Top countries by result records",
        labels={"result_count": "Athlete-race records", "country_display": "Country"},
    )
    figure.update_traces(hovertemplate="%{y}<br>%{x:,.0f} records<extra></extra>")
    return figure


def performance_trend(frame: pl.DataFrame) -> go.Figure:
    if frame.is_empty():
        return empty_figure("Median finish time by year")
    plot = frame.with_columns(
        (pl.col("median_overall_sec") / 3600).alias("median_overall_hours"),
        pl.col("median_overall_sec")
        .map_elements(format_duration, return_dtype=pl.String)
        .alias("time_label"),
    )
    figure = px.line(
        plot.sort("race_year"),
        x="race_year",
        y="median_overall_hours",
        color="race_type",
        color_discrete_map=RACE_TYPE_COLORS,
        markers=True,
        title="Median finish time by year",
        labels={
            "race_year": "Year",
            "median_overall_hours": "Median finish time (h)",
            "race_type": "Race type",
        },
        custom_data=["time_label"],
    )
    figure.update_traces(hovertemplate="%{x}<br>%{customdata}<extra>%{fullData.name}</extra>")
    return figure


def split_profile(frame: pl.DataFrame, title: str = "Median split profile") -> go.Figure:
    if frame.is_empty():
        return empty_figure(title)
    plot = frame.with_columns(
        (pl.col("median_sec") / 3600).alias("median_hours"),
        pl.col("median_sec")
        .map_elements(format_duration, return_dtype=pl.String)
        .alias("time_label"),
    )
    by_race_type = "race_type" in frame.columns
    figure = px.bar(
        plot.sort("median_hours"),
        x="median_hours",
        y="discipline",
        color="race_type" if by_race_type else "discipline",
        color_discrete_map=RACE_TYPE_COLORS if by_race_type else DISCIPLINE_COLORS,
        barmode="group",
        title=title,
        labels={
            "median_hours": "Median time (h)",
            "discipline": "Discipline",
            "race_type": "Race type",
        },
        custom_data=["time_label"],
    )
    figure.update_traces(hovertemplate="%{y}<br>%{customdata}<extra>%{fullData.name}</extra>")
    return figure


def age_group_performance(frame: pl.DataFrame) -> go.Figure:
    if frame.is_empty():
        return empty_figure("Median finish time by age group")
    plot = frame.with_columns(
        (pl.col("median_overall_sec") / 3600).alias("median_overall_hours"),
        pl.col("median_overall_sec")
        .map_elements(format_duration, return_dtype=pl.String)
        .alias("time_label"),
    )
    figure = px.bar(
        plot.sort("median_overall_hours"),
        x="median_overall_hours",
        y="age_group_normalized",
        color="race_type",
        color_discrete_map=RACE_TYPE_COLORS,
        title="Median finish time by age group",
        labels={
            "median_overall_hours": "Median finish time (h)",
            "age_group_normalized": "Age group",
            "race_type": "Race type",
        },
        custom_data=["time_label"],
    )
    figure.update_traces(hovertemplate="%{y}<br>%{customdata}<extra>%{fullData.name}</extra>")
    return figure


def transition_medians(frame: pl.DataFrame) -> go.Figure:
    if frame.is_empty():
        return empty_figure("Median transition times")
    figure = px.bar(
        frame,
        x="median_sec",
        y="transition",
        color="race_type",
        color_discrete_map=RACE_TYPE_COLORS,
        barmode="group",
        title="Median transition times",
        labels={
            "median_sec": "Median time (s)",
            "transition": "Transition",
            "race_type": "Race type",
        },
    )
    figure.update_traces(hovertemplate="%{y}<br>%{x:,.0f} s<extra>%{fullData.name}</extra>")
    return figure


def transition_share(frame: pl.DataFrame) -> go.Figure:
    if frame.is_empty():
        return empty_figure("Transition share of overall time")
    figure = px.bar(
        frame,
        x="median_share_pct",
        y="race_type",
        color="race_type",
        color_discrete_map=RACE_TYPE_COLORS,
        title="Median transition share of overall time",
        labels={"median_share_pct": "Median share (%)", "race_type": "Race type"},
    )
    figure.update_traces(hovertemplate="%{y}<br>%{x:.2f}%<extra></extra>")
    return figure


def quality_coverage(frame: pl.DataFrame) -> go.Figure:
    if frame.is_empty():
        return empty_figure("Field coverage by source")
    figure = px.bar(
        frame,
        x="coverage",
        y="field",
        color="source",
        color_discrete_map=SOURCE_COLORS,
        barmode="group",
        title="Field coverage by source",
        labels={"coverage": "Coverage", "field": "Field", "source": "Source"},
    )
    figure.update_xaxes(tickformat=".0%")
    figure.update_traces(hovertemplate="%{y}<br>%{x:.1%}<extra>%{fullData.name}</extra>")
    return figure


def quality_rates(frame: pl.DataFrame) -> go.Figure:
    if frame.is_empty():
        return empty_figure("Consistency and plausibility by race type")
    long = frame.unpivot(
        ["split_consistency_rate", "plausibility_flag_rate"],
        index=["race_type"],
        variable_name="metric",
        value_name="rate",
    )
    figure = px.bar(
        long,
        x="rate",
        y="race_type",
        color="metric",
        barmode="group",
        title="Consistency and plausibility by race type",
        labels={"rate": "Rate", "race_type": "Race type", "metric": "Metric"},
    )
    figure.update_xaxes(tickformat=".0%")
    figure.update_traces(hovertemplate="%{y}<br>%{x:.2%}<extra>%{fullData.name}</extra>")
    return figure
