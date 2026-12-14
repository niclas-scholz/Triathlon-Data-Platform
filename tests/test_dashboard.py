from __future__ import annotations

import inspect
import re
from pathlib import Path

import pytest

import triathlon_data_platform.dashboard as dashboard_module
from triathlon_data_platform.config import Settings
from triathlon_data_platform.dashboard import (
    _overview_kpis,
    _performance_frames,
    _quality_frames,
    _quality_kpis,
    _state,
    _top_frame,
    _top_table_payload,
    create_app,
)


def test_dashboard_tabs_filters_and_console(
    dash_duo, fixture_settings: Settings, pipeline_result: dict, tmp_path: Path
) -> None:
    app = create_app(fixture_settings.gold_db_path)
    dash_duo.start_server(app)

    dash_duo.wait_for_element("#tab-overview")
    dash_duo.wait_for_element("#overview-participation .js-plotly-plot")
    dash_duo.wait_for_text_to_equal("#overview-result-count", "4")

    dash_duo.select_dcc_dropdown("#filter-race-type", "All")
    dash_duo.wait_for_text_to_equal("#overview-result-count", "8")
    dash_duo.wait_for_element("#median-finish-im")
    dash_duo.wait_for_element("#median-finish-him")

    dash_duo.find_element("#tab-top").click()
    dash_duo.wait_for_element("#top-table")
    dash_duo.wait_for_element("#top-splits .js-plotly-plot")
    assert len(dash_duo.find_elements(".record-card")) == 4

    dash_duo.find_element("#tab-performance").click()
    dash_duo.wait_for_element("#performance-trend .js-plotly-plot")

    dash_duo.find_element("#tab-transitions").click()
    dash_duo.wait_for_element("#transitions-medians .js-plotly-plot")

    dash_duo.find_element("#tab-quality").click()
    dash_duo.wait_for_text_to_equal("#quality-row-count", "8")
    dash_duo.wait_for_element("#quality-coverage .js-plotly-plot")

    dash_duo.driver.set_window_size(1440, 1200)
    dash_duo.driver.save_screenshot(str(tmp_path / "dashboard.png"))
    severe = [log for log in dash_duo.get_logs() if log.get("level") == "SEVERE"]
    assert severe == []


def test_all_race_type_separates_time_metrics(
    fixture_settings: Settings, pipeline_result: dict
) -> None:
    all_state = _state([], "ALL", [], "ALL", [], "ALL")
    labels = [
        card.children[0].children
        for card in _overview_kpis(fixture_settings.gold_db_path, all_state)
    ]
    assert "Median finish · IM" in labels
    assert "Median finish · HIM" in labels
    assert "Median finish" not in labels

    _, splits, _ = _performance_frames(fixture_settings.gold_db_path, all_state)
    assert set(splits["race_type"]) == {"IM", "HIM"}
    assert splits.group_by("race_type").len().sort("race_type")["len"].to_list() == [6, 6]
    assert set(splits["discipline"]) == {"Swim", "T1", "Bike", "T2", "Run", "Overall"}

    im_state = _state([], "IM", [], "ALL", [], "ALL")
    im_labels = [
        card.children[0].children
        for card in _overview_kpis(fixture_settings.gold_db_path, im_state)
    ]
    assert "Median finish" in im_labels
    _, im_splits, _ = _performance_frames(fixture_settings.gold_db_path, im_state)
    assert set(im_splits["race_type"]) == {"IM"}


def test_top_table_uses_category_winners_and_hh_mm(
    fixture_settings: Settings, pipeline_result: dict
) -> None:
    frame = _top_frame(fixture_settings.gold_db_path, _state([], "ALL", [], "ALL", [], "ALL"))
    categories = set(zip(frame["race_type"].to_list(), frame["gender"].to_list(), strict=True))
    assert len(frame) <= 4
    assert len(categories) == len(frame)
    assert {("IM", "Male"), ("IM", "Female"), ("HIM", "Male")} <= categories

    ignored_filters = _top_frame(
        fixture_settings.gold_db_path, _state([], "HIM", [], "Female", [], "ALL")
    )
    ignored_categories = set(
        zip(
            ignored_filters["race_type"].to_list(),
            ignored_filters["gender"].to_list(),
            strict=True,
        )
    )
    assert ignored_categories == categories

    data, columns = _top_table_payload(frame)
    assert data
    assert "rank" not in {column["id"] for column in columns}
    assert "overall_time" in {column["id"] for column in columns}
    assert re.fullmatch(r"\d{2}:\d{2}", data[0]["overall_time"])
    assert re.fullmatch(r"\d{2}:\d{2}", data[0]["swim_time"])


def test_quality_kpis_allow_an_empty_slice(
    fixture_settings: Settings, pipeline_result: dict
) -> None:
    state = _state([2003], "HIM", [], "ALL", [], "ALL")
    kpis = _quality_kpis(fixture_settings.gold_db_path, state)
    assert kpis[-1].children[1].children == "0"


def test_quality_frames_combine_sources_and_race_types(
    fixture_settings: Settings, pipeline_result: dict
) -> None:
    state = _state([], "ALL", [], "ALL", [], "ALL")
    coverage, rates = _quality_frames(fixture_settings.gold_db_path, state)
    assert coverage.height == coverage.select(["source", "field"]).n_unique()
    assert rates.height == rates["race_type"].n_unique()


def _callback(app, output: str):
    return inspect.unwrap(
        next(callback["callback"] for name, callback in app.callback_map.items() if output in name)
    )


def test_hidden_tab_callback_does_not_query(
    fixture_settings: Settings, pipeline_result: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = create_app(fixture_settings.gold_db_path)
    callback = _callback(app, "overview-kpis.children")

    def fail_query(*args, **kwargs):
        pytest.fail("hidden tab queried the database")

    monkeypatch.setattr(dashboard_module, "_overview_frames", fail_query)
    result = callback("tab-top", [], "IM", [], "ALL", [], "ALL")
    assert result[0] == []


def test_top_splits_reuse_stored_rows(
    fixture_settings: Settings, pipeline_result: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = create_app(fixture_settings.gold_db_path)
    callback = _callback(app, "top-splits.figure")

    def fail_query(*args, **kwargs):
        pytest.fail("Top splits queried the database again")

    monkeypatch.setattr(dashboard_module, "_top_frame", fail_query)
    rows = [
        {
            "swim_sec": 3600,
            "t1_sec": 300,
            "bike_sec": 18000,
            "t2_sec": 240,
            "run_sec": 10800,
            "overall_sec": 32940,
        }
    ]
    assert callback("tab-top", rows, [0]).data
