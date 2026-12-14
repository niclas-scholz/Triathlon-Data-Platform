"""Bronze ingestion: immutable source validation and Parquet conversion."""

from __future__ import annotations

import csv
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import polars as pl

from .config import DATASET_DOI, SOURCE_COLUMNS, Settings


def md5_file(path: Path, chunk_size: int = 8 * 1024 * 1024) -> str:
    digest = hashlib.md5()
    with path.open("rb") as handle:
        while chunk := handle.read(chunk_size):
            digest.update(chunk)
    return digest.hexdigest()


def read_header(path: Path) -> list[str]:
    with path.open(newline="", encoding="utf-8") as handle:
        return next(csv.reader(handle))


def validate_source(path: Path, settings: Settings) -> dict[str, object]:
    if not path.is_file():
        raise FileNotFoundError(f"Input CSV not found: {path}")

    header = read_header(path)
    if tuple(header) != SOURCE_COLUMNS:
        raise ValueError(
            "Schema mismatch. "
            f"Expected {len(SOURCE_COLUMNS)} columns in source order; got {len(header)}."
        )

    checksum = md5_file(path)
    if settings.strict_source:
        from .config import EXPECTED_MD5

        if checksum != EXPECTED_MD5:
            raise ValueError(f"MD5 mismatch: expected {EXPECTED_MD5}, got {checksum}")

    return {
        "filename": path.name,
        "bytes": path.stat().st_size,
        "md5": checksum,
        "columns": header,
    }


def build_bronze(settings: Settings) -> tuple[Path, dict[str, object]]:
    source = validate_source(settings.input_path, settings)
    settings.bronze_dir.mkdir(parents=True, exist_ok=True)
    run_id = f"{settings.dataset_version}-{str(source['md5'])[:12]}"

    schema = {column: pl.String for column in SOURCE_COLUMNS}
    frame = pl.scan_csv(
        settings.input_path,
        schema_overrides=schema,
        infer_schema=False,
        row_index_name="source_row_number",
        row_index_offset=2,
        empty_string_is_null=False,
        ignore_errors=False,
    ).with_columns(
        pl.concat_str(
            [pl.col(column).fill_null("") for column in SOURCE_COLUMNS],
            separator="\x1f",
        )
        .hash(seed=0)
        .alias("raw_row_hash"),
        pl.lit(run_id).alias("ingest_run_id"),
        pl.lit(settings.dataset_version).alias("dataset_version"),
    )
    frame.sink_parquet(settings.bronze_path, compression="zstd")

    row_count = pl.scan_parquet(settings.bronze_path).select(pl.len()).collect().item()
    if settings.strict_source:
        from .config import EXPECTED_ROWS

        if row_count != EXPECTED_ROWS:
            raise ValueError(f"Row-count mismatch: expected {EXPECTED_ROWS}, got {row_count}")

    manifest = {
        "dataset_version": settings.dataset_version,
        "doi": DATASET_DOI,
        "source": source,
        "row_count": row_count,
        "ingest_run_id": run_id,
        "ingested_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "bronze_path": str(settings.bronze_path.relative_to(settings.output_root)),
    }
    manifest_path = settings.bronze_dir / "manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return settings.bronze_path, manifest
