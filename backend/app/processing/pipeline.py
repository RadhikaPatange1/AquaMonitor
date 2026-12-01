"""End-to-end Phase 02 ingestion, cleaning, alignment, and PostgreSQL persistence."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models.pipeline import (
    IngestionJob,
    ProcessingAuditLog,
    QualityException,
    RawChemicalUsage,
    RawEquipmentAlarm,
    RawLabResult,
    RawMaintenanceLog,
    RawSensorReading,
    SensorLabAlignment,
)
from app.processing.alignment import DEFAULT_WINDOW_MINUTES, align_sensor_and_lab
from app.processing.cleaning import (
    CleanedDatasetResult,
    clean_chemical_usage,
    clean_measurement_dataset,
    clean_operational_events,
)

EXPECTED_COLUMNS: dict[str, list[str]] = {
    "sensor_readings.csv": ["reading_id", "sensor_id", "timestamp", "parameter", "value", "unit"],
    "lab_results.csv": ["lab_id", "sample_id", "timestamp", "parameter", "value", "unit"],
    "chemical_usage.csv": ["usage_id", "chemical_name", "quantity", "unit", "timestamp"],
    "equipment_alarms.csv": ["alarm_id", "equipment_id", "alarm_type", "severity", "timestamp"],
    "maintenance_logs.csv": ["maintenance_id", "equipment_id", "activity", "timestamp", "status"],
}


def _load_csv_validated(datasets_dir: Path, filename: str) -> pd.DataFrame:
    path = datasets_dir / filename
    if not path.exists():
        raise FileNotFoundError(f"Required dataset file not found: {path}")
    df = pd.read_csv(path)
    expected = EXPECTED_COLUMNS[filename]
    missing_cols = [c for c in expected if c not in df.columns]
    if missing_cols:
        raise ValueError(f"{filename} missing required columns: {missing_cols}")
    return df


def _upsert_batches(
    db: Session,
    model: Any,
    rows: list[dict[str, Any]],
    conflict_col: str,
    job_id: str,
    batch_size: int = 1000,
) -> None:
    if not rows:
        return
    for start in range(0, len(rows), batch_size):
        chunk = [{**r, "ingestion_job_id": job_id} for r in rows[start : start + batch_size]]
        stmt = insert(model).values(chunk)
        update_cols = {
            c.name: getattr(stmt.excluded, c.name)
            for c in model.__table__.columns
            if c.name not in ("id", conflict_col)
        }
        stmt = stmt.on_conflict_do_update(
            index_elements=[conflict_col],
            set_=update_cols,
        )
        db.execute(stmt)


def run_phase02_pipeline(
    db: Session,
    datasets_dir: str | Path,
    window_minutes: int = DEFAULT_WINDOW_MINUTES,
) -> dict[str, Any]:
    """Execute full Phase 02 pipeline with idempotent PostgreSQL persistence."""
    base_dir = Path(datasets_dir)
    job_id = str(uuid.uuid4())
    started_at = datetime.now(timezone.utc)

    job = IngestionJob(
        job_id=job_id,
        started_at=started_at,
        status="RUNNING",
        datasets_processed=0,
        total_rows_loaded=0,
        total_rows_rejected=0,
    )
    db.add(job)
    db.commit()

    try:
        # 1. Load & validate raw CSVs
        sensor_df = _load_csv_validated(base_dir, "sensor_readings.csv")
        lab_df = _load_csv_validated(base_dir, "lab_results.csv")
        chem_df = _load_csv_validated(base_dir, "chemical_usage.csv")
        alarm_df = _load_csv_validated(base_dir, "equipment_alarms.csv")
        maint_df = _load_csv_validated(base_dir, "maintenance_logs.csv")

        # 2. Clean & normalize
        sensor_res = clean_measurement_dataset(sensor_df, "sensor_readings.csv", "reading_id", is_lab=False)
        lab_res = clean_measurement_dataset(lab_df, "lab_results.csv", "lab_id", is_lab=True)
        chem_res = clean_chemical_usage(chem_df)
        alarm_res = clean_operational_events(alarm_df, "equipment_alarms.csv", "alarm_id")
        maint_res = clean_operational_events(maint_df, "maintenance_logs.csv", "maintenance_id")

        all_results: list[CleanedDatasetResult] = [
            sensor_res,
            lab_res,
            chem_res,
            alarm_res,
            maint_res,
        ]

        # 3. Sensor-to-Lab alignment
        alignments, align_summary = align_sensor_and_lab(
            sensor_res.canonical_rows,
            lab_res.canonical_rows,
            window_minutes=window_minutes,
        )

        # 4. Idempotent PostgreSQL persistence
        _upsert_batches(db, RawSensorReading, sensor_res.canonical_rows, "reading_id", job_id)
        _upsert_batches(db, RawLabResult, lab_res.canonical_rows, "lab_id", job_id)
        _upsert_batches(db, RawChemicalUsage, chem_res.canonical_rows, "usage_id", job_id)
        _upsert_batches(db, RawEquipmentAlarm, alarm_res.canonical_rows, "alarm_id", job_id)
        _upsert_batches(db, RawMaintenanceLog, maint_res.canonical_rows, "maintenance_id", job_id)
        _upsert_batches(db, SensorLabAlignment, alignments, "lab_id", job_id)

        all_exceptions = [exc for res in all_results for exc in res.exceptions]
        _upsert_batches(db, QualityException, all_exceptions, "exception_key", job_id)

        # 5. Compute metrics
        total_loaded = sum(r.total_rows_read for r in all_results)
        total_canonical = sum(len(r.canonical_rows) for r in all_results)
        total_dups = sum(r.stats.get("exact_duplicates_removed_from_canonical", 0) for r in all_results)
        total_missing = sum(r.stats.get("missing_values", 0) for r in all_results)
        total_invalid = sum(r.stats.get("invalid_measurements", 0) for r in all_results)
        total_unit_fail = sum(r.stats.get("unit_failures", 0) for r in all_results)
        total_thresh = sum(r.stats.get("threshold_violations", 0) for r in all_results)
        completeness_pct = round(((total_canonical - total_missing) / total_canonical) * 100, 2) if total_canonical else 0.0
        total_cells = (
            len(sensor_res.canonical_rows) * 6
            + len(lab_res.canonical_rows) * 6
            + len(chem_res.canonical_rows) * 5
            + len(alarm_res.canonical_rows) * 5
            + len(maint_res.canonical_rows) * 5
        )
        cell_completeness_pct = round(((total_cells - total_missing) / total_cells) * 100, 2) if total_cells else 0.0

        dataset_summaries = {r.dataset_name: r.stats for r in all_results}
        interpretation = (
            f"Ingested {total_loaded:,} raw records across 5 datasets into {total_canonical:,} canonical rows "
            f"({total_dups} exact duplicates consolidated). Primary-value completeness is {completeness_pct}% "
            f"(cell-level completeness {cell_completeness_pct}% across {total_cells:,} cells) "
            f"with {total_invalid} physically invalid measurements and {total_unit_fail} unit validation failures. "
            f"Separately, {total_thresh} valid readings breached demonstration operational thresholds. "
            f"Sensor-to-lab alignment matched {align_summary['MATCHED']} of {align_summary['total_lab_records']} "
            f"lab records ({align_summary['match_percentage']}%) within a +/-{window_minutes}-minute same-unit window."
        )

        metrics = {
            "total_records_ingested": total_loaded,
            "total_canonical_records": total_canonical,
            "total_canonical_cells": total_cells,
            "total_missing_values": total_missing,
            "data_completeness_percentage": completeness_pct,
            "cell_completeness_percentage": cell_completeness_pct,
            "invalid_and_rejected_count": total_invalid,
            "duplicate_record_count": total_dups,
            "unit_validation_failures": total_unit_fail,
            "threshold_exception_count": total_thresh,
            "sensor_lab_matching": align_summary,
            "datasets": dataset_summaries,
            "interpretation": interpretation,
        }

        for res in all_results:
            db.add(
                ProcessingAuditLog(
                    ingestion_job_id=job_id,
                    stage="CLEAN_AND_PERSIST",
                    dataset_name=res.dataset_name,
                    records_in=res.total_rows_read,
                    records_out=len(res.canonical_rows),
                    details_json=res.stats,
                )
            )
        db.add(
            ProcessingAuditLog(
                ingestion_job_id=job_id,
                stage="SENSOR_LAB_ALIGNMENT",
                dataset_name="sensor_lab_alignments",
                records_in=len(lab_res.canonical_rows),
                records_out=len(alignments),
                details_json=align_summary,
            )
        )

        job.status = "COMPLETED"
        job.completed_at = datetime.now(timezone.utc)
        job.datasets_processed = len(all_results)
        job.total_rows_loaded = total_loaded
        job.total_rows_rejected = total_invalid
        job.metrics_json = metrics
        db.commit()

        return {
            "job_id": job_id,
            "status": job.status,
            "started_at": started_at.isoformat(),
            "completed_at": job.completed_at.isoformat(),
            "metrics": metrics,
        }
    except Exception as exc:
        db.rollback()
        failed_job = db.get(IngestionJob, job_id)
        if failed_job is not None:
            failed_job.status = "FAILED"
            failed_job.completed_at = datetime.now(timezone.utc)
            failed_job.error_message = str(exc)
            db.commit()
        raise
