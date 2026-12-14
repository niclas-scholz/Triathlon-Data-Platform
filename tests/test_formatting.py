from __future__ import annotations

import polars as pl

from triathlon_data_platform.charts import performance_trend, split_profile
from triathlon_data_platform.formatting import format_duration


def test_format_duration_uses_hours_and_minutes() -> None:
    assert format_duration(8 * 3600 + 3 * 60) == "08:03"
    assert format_duration(45 * 60) == "00:45"
    assert format_duration(None) == "—"
    assert format_duration(float("nan")) == "—"


def test_chart_hover_uses_duration_label() -> None:
    frame = pl.DataFrame(
        {"race_year": [2024], "race_type": ["IM"], "median_overall_sec": [8 * 3600 + 3 * 60]}
    )
    figure = performance_trend(frame)
    assert "%{customdata}" in figure.data[0].hovertemplate
    assert list(figure.data[0].customdata[0]) == ["08:03"]


def test_split_hover_uses_duration_label() -> None:
    frame = pl.DataFrame({"discipline": ["Swim"], "median_sec": [45 * 60]})
    figure = split_profile(frame)
    assert "%{customdata}" in figure.data[0].hovertemplate
    assert list(figure.data[0].customdata[0]) == ["00:45"]


def test_split_profile_separates_race_types() -> None:
    frame = pl.DataFrame(
        {
            "race_type": ["IM", "HIM"],
            "discipline": ["Swim", "Swim"],
            "median_sec": [3600, 1800],
        }
    )
    figure = split_profile(frame)
    assert {trace.name for trace in figure.data} == {"IM", "HIM"}
