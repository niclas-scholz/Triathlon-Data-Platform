"""End-to-end local batch pipeline."""

from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path
from typing import Any

from .config import Settings
from .gold import build_gold
from .ingest import build_bronze
from .quality import enforce_quality, evaluate_quality, profile_bronze, write_quality_report
from .silver import build_silver

_LAYERS = ("bronze", "silver", "gold", "quality")


def _promote(
    staged_root: Path, output_root: Path, dataset_version: str, layers: tuple[str, ...] = _LAYERS
) -> None:
    backup_root = staged_root / "previous"
    promoted: list[tuple[Path, Path]] = []
    try:
        for layer in layers:
            source = staged_root / layer / dataset_version
            if not source.exists():
                continue
            target = output_root / layer / dataset_version
            target.parent.mkdir(parents=True, exist_ok=True)
            backup = backup_root / layer
            if target.exists():
                backup.parent.mkdir(parents=True, exist_ok=True)
                os.replace(target, backup)
            try:
                os.replace(source, target)
            except Exception:
                if backup.exists():
                    os.replace(backup, target)
                raise
            promoted.append((target, backup))
    except Exception:
        for target, backup in reversed(promoted):
            if target.exists():
                shutil.rmtree(target)
            if backup.exists():
                os.replace(backup, target)
        raise


def run_pipeline(settings: Settings) -> dict[str, Any]:
    output_root = settings.output_root.resolve()
    output_root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(
        prefix=f".{settings.dataset_version}-", dir=output_root
    ) as temp:
        staged_root = Path(temp)
        staged = Settings(
            input_path=settings.input_path,
            output_root=staged_root,
            strict_source=settings.strict_source,
            dataset_version=settings.dataset_version,
        )
        report: dict[str, Any] | None = None
        failure_name = "pipeline_error"
        try:
            bronze_path, manifest = build_bronze(staged)
            bronze_profile = profile_bronze(bronze_path)
            silver_stats = build_silver(staged)
            report = evaluate_quality(staged, bronze_profile, silver_stats)
            report_path, _ = write_quality_report(report, staged)
            enforce_quality(report, report_path)

            failure_name = "gold_build"
            reconciliation = build_gold(staged, silver_stats["primary_rows"])
            report["gold"] = reconciliation
            write_quality_report(report, staged)
        except Exception as exc:
            if report is None:
                report = {
                    "dataset_version": settings.dataset_version,
                    "rules": [],
                    "hard_failures": [],
                }
            if not report["hard_failures"]:
                rule = {
                    "name": failure_name,
                    "severity": "error",
                    "status": "FAIL",
                    "observed": str(exc),
                    "expected": "pipeline completes",
                }
                report["rules"].append(rule)
                report["hard_failures"].append(rule)
            try:
                write_quality_report(report, staged)
                _promote(staged_root, output_root, settings.dataset_version, ("quality",))
            except Exception as report_error:
                exc.add_note(f"Could not publish the failure report: {report_error}")
            raise

        _promote(staged_root, output_root, settings.dataset_version)
        return {
            "manifest": manifest,
            "silver": silver_stats,
            "gold": reconciliation,
            "quality_report": str(settings.quality_dir / "quality_report.json"),
        }
