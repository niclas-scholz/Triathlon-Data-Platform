"""Silver transformation: typing, normalization, deduplication and derived flags."""

from __future__ import annotations

import polars as pl

from .config import (
    COUNTRY_ALIASES,
    FLOAT_COLUMNS,
    INTEGER_COLUMNS,
    RANK_COLUMNS,
    SPLIT_COLUMNS,
    STRING_COLUMNS,
    TIME_COLUMNS,
    Settings,
)

CONTROLLED_STRINGS = ("country_iso2", "finish_status", "race_type", "source")
COMPLETENESS_COLUMNS = (
    "bib",
    "country",
    "country_iso2",
    "age_group",
    "event_id",
    *TIME_COLUMNS,
    "finish_status",
    *RANK_COLUMNS,
    "awa_points",
    *FLOAT_COLUMNS,
)


def _clean_string(column: str) -> pl.Expr:
    return pl.col(column).str.strip_chars().replace("", None)


def _outside_bound(column: str, low: int, high: int, race_type: str | None = None) -> pl.Expr:
    condition = pl.col(column).is_not_null() & ((pl.col(column) < low) | (pl.col(column) > high))
    if race_type is not None:
        condition = condition & (pl.col("race_type") == race_type)
    return condition.cast(pl.Int8)


def build_silver(settings: Settings) -> dict[str, int | bool]:
    bronze = pl.scan_parquet(settings.bronze_path)
    input_rows = bronze.select(pl.len()).collect().item()

    parse_error_exprs = []
    for column in INTEGER_COLUMNS:
        raw = pl.col(column)
        dtype = pl.Int16 if column == "race_year" else pl.Int32
        parse_error_exprs.append(
            pl.when(raw.is_not_null() & raw.ne("") & raw.cast(dtype, strict=False).is_null())
            .then(1)
            .otherwise(0)
        )
    for column in FLOAT_COLUMNS:
        raw = pl.col(column)
        cast = raw.cast(pl.Float32, strict=False)
        parse_error_exprs.append(
            pl.when(raw.is_not_null() & raw.ne("") & (cast.is_null() | ~cast.is_finite()))
            .then(1)
            .otherwise(0)
        )

    expressions: list[pl.Expr] = [
        pl.col("raw_row_hash").cast(pl.String).alias("result_id"),
        pl.sum_horizontal(parse_error_exprs).cast(pl.Int32).alias("numeric_parse_error_count"),
        pl.sum_horizontal(
            [pl.col(column).eq("99999").fill_null(False).cast(pl.Int8) for column in RANK_COLUMNS]
        )
        .cast(pl.Int16)
        .alias("rank_sentinel_count"),
        pl.sum_horizontal(
            [
                pl.col(column).cast(pl.Int64, strict=False).le(0).fill_null(False).cast(pl.Int8)
                for column in TIME_COLUMNS
            ]
        )
        .cast(pl.Int16)
        .alias("raw_non_positive_time_count"),
    ]

    for column in STRING_COLUMNS:
        expression = _clean_string(column)
        if column in CONTROLLED_STRINGS:
            expression = expression.str.to_uppercase()
        expressions.append(expression.alias(column))
    expressions.append(
        pl.col("country").str.to_uppercase().replace(COUNTRY_ALIASES).alias("country_name_key")
    )

    for column in INTEGER_COLUMNS:
        dtype = pl.Int16 if column == "race_year" else pl.Int32
        expression = pl.col(column).cast(dtype, strict=False)
        if column in TIME_COLUMNS:
            expression = pl.when(expression <= 0).then(None).otherwise(expression)
        elif column in RANK_COLUMNS:
            expression = pl.when(expression == 99999).then(None).otherwise(expression)
        expressions.append(expression.alias(column))
    for column in FLOAT_COLUMNS:
        expressions.append(pl.col(column).cast(pl.Float32, strict=False).alias(column))

    typed = bronze.with_columns(expressions)
    country_lookup = (
        typed.filter(
            pl.col("country_iso2").is_not_null() & pl.col("country_name_key").is_not_null()
        )
        .group_by("country_name_key")
        .agg(pl.col("country_iso2").mode().first().alias("lookup_country_iso2"))
        .collect()
        .lazy()
    )
    typed = typed.join(country_lookup, on="country_name_key", how="left")
    expressions = []

    alias_codes = sorted(set(COUNTRY_ALIASES.values()))
    country_code = pl.coalesce(
        [
            "country_iso2",
            "lookup_country_iso2",
            pl.when(pl.col("country_name_key").is_in(alias_codes))
            .then(pl.col("country_name_key"))
            .otherwise(None),
        ]
    )

    age = pl.col("age_group").fill_null("")
    normalized_age = (
        age.str.to_uppercase().str.replace(r"(?i)CAT$", "").str.strip_chars().str.replace("&+", "+")
    )
    age_low = normalized_age.str.extract(r"(\d{2})-(\d{2})", 1)
    age_high = normalized_age.str.extract(r"(\d{2})-(\d{2})", 2)
    age_plus = normalized_age.str.extract(r"(\d{2})\+", 1)
    age_band = (
        pl.when(age_low.is_not_null() & age_high.is_not_null())
        .then(pl.concat_str([age_low, pl.lit("-"), age_high]))
        .when(age_plus.is_not_null())
        .then(pl.concat_str([age_plus, pl.lit("+")]))
        .when(normalized_age.str.contains("PRO"))
        .then(pl.lit("PRO"))
        .otherwise(pl.lit("UNKNOWN"))
    )

    expressions.extend(
        [
            normalized_age.alias("age_group_normalized"),
            age_band.alias("age_band"),
            pl.when(age.str.starts_with("M") & age.ne("MEX"))
            .then(pl.lit("Male"))
            .when(age.str.starts_with("F"))
            .then(pl.lit("Female"))
            .otherwise(pl.lit("Unknown"))
            .alias("gender"),
            pl.when(age_band.is_in(["PRO"]))
            .then(pl.lit("PRO"))
            .when(age_band.ne("UNKNOWN"))
            .then(pl.lit("AGE"))
            .when(age.eq(""))
            .then(pl.lit("UNKNOWN"))
            .otherwise(pl.lit("SPECIAL"))
            .alias("age_group_category"),
            pl.when(pl.col("event_id").is_not_null())
            .then(pl.concat_str([pl.col("source"), pl.lit(":"), pl.col("event_id")]))
            .otherwise(
                pl.concat_str(
                    [
                        pl.lit("unattributed"),
                        pl.col("race_year").cast(pl.String),
                        pl.col("race_type"),
                    ],
                    separator=":",
                )
            )
            .alias("race_key"),
            pl.col("event_id").alias("source_event_id"),
            pl.when(pl.col("event_id").is_not_null() & pl.col("bib").is_not_null())
            .then(
                pl.concat_str(
                    [pl.col("source"), pl.col("event_id"), pl.col("bib").cast(pl.String)],
                    separator="|",
                )
            )
            .otherwise(None)
            .alias("natural_key"),
            country_code.alias("country_code_resolved"),
            pl.when(country_code.is_not_null())
            .then(country_code)
            .otherwise(pl.lit("UNKNOWN"))
            .alias("country_key"),
            pl.when(country_code.is_not_null())
            .then(country_code)
            .otherwise(pl.lit("Unknown"))
            .alias("country_display"),
            pl.when(pl.col("country_iso2").is_not_null())
            .then(pl.lit("ISO"))
            .when(pl.col("lookup_country_iso2").is_not_null())
            .then(pl.lit("MAPPED"))
            .when(pl.col("country_name_key").is_in(alias_codes))
            .then(pl.lit("MAPPED"))
            .when(pl.col("country").is_not_null())
            .then(pl.lit("UNMAPPED"))
            .otherwise(pl.lit("UNKNOWN"))
            .alias("country_mapping_type"),
            pl.col("source").alias("source_key"),
            pl.col("finish_status").fill_null("UNKNOWN").alias("status_key"),
            pl.when(pl.col("finish_status").is_null())
            .then(pl.lit("Unknown"))
            .otherwise(pl.col("finish_status"))
            .alias("status_label"),
            (pl.col("finish_status") == "FIN").alias("is_finisher"),
            pl.col("t1_sec").is_not_null().alias("has_t1"),
            pl.col("t2_sec").is_not_null().alias("has_t2"),
            pl.col("event_id").is_null().alias("is_unattributed"),
            (pl.col("race_year") == 2026).alias("is_partial_season"),
            pl.sum_horizontal(
                [pl.col(column).is_not_null().cast(pl.Int16) for column in COMPLETENESS_COLUMNS]
            )
            .cast(pl.Int16)
            .alias("completeness_score"),
        ]
    )

    complete = pl.all_horizontal([pl.col(column).is_not_null() for column in SPLIT_COLUMNS])
    complete = complete & pl.col("overall_sec").is_not_null()
    split_sum = pl.when(complete).then(pl.sum_horizontal([pl.col(c) for c in SPLIT_COLUMNS]))
    expressions.extend(
        [
            complete.alias("split_complete"),
            split_sum.cast(pl.Int32).alias("split_sum_sec"),
            (split_sum - pl.col("overall_sec")).cast(pl.Int32).alias("split_diff_sec"),
            (complete & ((split_sum - pl.col("overall_sec")).abs() <= 1))
            .fill_null(False)
            .alias("split_consistent"),
        ]
    )

    plausibility = [
        _outside_bound("swim_sec", 1800, 9000, "IM"),
        _outside_bound("swim_sec", 900, 4500, "HIM"),
        _outside_bound("t1_sec", 30, 1800),
        _outside_bound("bike_sec", 10800, 36000, "IM"),
        _outside_bound("bike_sec", 5400, 18000, "HIM"),
        _outside_bound("t2_sec", 30, 1800),
        _outside_bound("run_sec", 7200, 28800, "IM"),
        _outside_bound("run_sec", 3600, 14400, "HIM"),
        _outside_bound("overall_sec", 25200, 61200, "IM"),
        _outside_bound("overall_sec", 12600, 32400, "HIM"),
    ]
    expressions.append(
        pl.sum_horizontal(plausibility).cast(pl.Int16).alias("plausibility_flag_count")
    )

    transformed = typed.with_columns(expressions)
    deduplicated = transformed.unique(
        subset=["raw_row_hash"], keep="first", maintain_order=True
    ).collect()
    exact_duplicates_removed = input_rows - deduplicated.height

    ordered = deduplicated.sort(
        ["natural_key", "completeness_score", "source_row_number"],
        descending=[False, True, False],
        nulls_last=True,
    )
    result = ordered.with_columns(
        pl.int_range(1, pl.len() + 1).over("natural_key").cast(pl.Int32).alias("duplicate_seq"),
        pl.len().over("natural_key").cast(pl.Int32).alias("duplicate_group_size"),
    ).with_columns(
        (pl.col("natural_key").is_null() | (pl.col("duplicate_seq") == 1)).alias("is_primary"),
        (pl.col("natural_key").is_not_null() & (pl.col("duplicate_seq") > 1)).alias(
            "duplicate_conflict"
        ),
    )

    settings.silver_dir.mkdir(parents=True, exist_ok=True)
    result.write_parquet(settings.silver_path, compression="zstd")
    result.filter(pl.col("duplicate_conflict")).write_parquet(
        settings.conflicts_path, compression="zstd"
    )

    primary = result.filter(pl.col("is_primary"))
    keyed_primary = primary.filter(pl.col("natural_key").is_not_null())
    return {
        "input_rows": input_rows,
        "exact_duplicates_removed": exact_duplicates_removed,
        "silver_rows": result.height,
        "primary_rows": primary.height,
        "primary_result_id_unique": primary["result_id"].n_unique() == primary.height,
        "primary_natural_key_unique": keyed_primary["natural_key"].n_unique()
        == keyed_primary.height,
        "conflict_rows": result.height - primary.height,
        "unattributed_rows": result.filter(pl.col("is_unattributed")).height,
        "numeric_parse_errors": int(result["numeric_parse_error_count"].sum()),
        "non_positive_time_values": int(result["raw_non_positive_time_count"].sum()),
        "split_complete_rows": result.filter(pl.col("split_complete")).height,
        "split_consistent_rows": result.filter(pl.col("split_consistent")).height,
        "plausibility_flagged_rows": result.filter(pl.col("plausibility_flag_count") > 0).height,
    }
