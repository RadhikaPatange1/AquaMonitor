"""Query services for Phase 02 pipeline inspection endpoints."""
from __future__ import annotations

from typing import Any

from sqlalchemy import false, func, select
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

DATASET_MODELS: dict[str, tuple[Any, str]] = {
    "sensor_readings": (RawSensorReading, "reading_id"),
    "lab_results": (RawLabResult, "lab_id"),
    "chemical_usage": (RawChemicalUsage, "usage_id"),
    "equipment_alarms": (RawEquipmentAlarm, "alarm_id"),
    "maintenance_logs": (RawMaintenanceLog, "maintenance_id"),
}


def get_latest_job(db: Session) -> IngestionJob | None:
    return db.execute(
        select(IngestionJob).order_by(IngestionJob.started_at.desc()).limit(1)
    ).scalar_one_or_none()


def get_job_history(db: Session, limit: int = 20) -> list[dict[str, Any]]:
    jobs = db.execute(
        select(IngestionJob).order_by(IngestionJob.started_at.desc()).limit(limit)
    ).scalars().all()
    return [
        {
            "job_id": j.job_id,
            "status": j.status,
            "started_at": j.started_at.isoformat(),
            "completed_at": j.completed_at.isoformat() if j.completed_at else None,
            "datasets_processed": j.datasets_processed,
            "total_rows_loaded": j.total_rows_loaded,
            "total_rows_rejected": j.total_rows_rejected,
            "error_message": j.error_message,
        }
        for j in jobs
    ]


def get_audit_logs(db: Session, job_id: str | None = None, limit: int = 50) -> list[dict[str, Any]]:
    stmt = select(ProcessingAuditLog).order_by(ProcessingAuditLog.id.desc()).limit(limit)
    if job_id:
        stmt = stmt.where(ProcessingAuditLog.ingestion_job_id == job_id)
    rows = db.execute(stmt).scalars().all()
    return [
        {
            "id": r.id,
            "ingestion_job_id": r.ingestion_job_id,
            "stage": r.stage,
            "dataset_name": r.dataset_name,
            "records_in": r.records_in,
            "records_out": r.records_out,
            "details": r.details_json,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


def get_exceptions_paginated(
    db: Session,
    limit: int = 25,
    offset: int = 0,
    category: str | None = None,
    exception_type: str | None = None,
    source_dataset: str | None = None,
) -> dict[str, Any]:
    base = select(QualityException)
    count_stmt = select(func.count()).select_from(QualityException)
    if category:
        base = base.where(QualityException.exception_category == category)
        count_stmt = count_stmt.where(QualityException.exception_category == category)
    if exception_type:
        base = base.where(QualityException.exception_type == exception_type)
        count_stmt = count_stmt.where(QualityException.exception_type == exception_type)
    if source_dataset:
        base = base.where(QualityException.source_dataset == source_dataset)
        count_stmt = count_stmt.where(QualityException.source_dataset == source_dataset)

    total = db.execute(count_stmt).scalar_one()
    items = db.execute(
        base.order_by(QualityException.id.asc()).limit(limit).offset(offset)
    ).scalars().all()

    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "items": [
            {
                "id": e.id,
                "source_dataset": e.source_dataset,
                "record_id": e.record_id,
                "parameter": e.parameter,
                "observed_value": e.observed_value,
                "unit": e.unit,
                "applicable_threshold": e.applicable_threshold,
                "timestamp_utc": e.timestamp_utc.isoformat() if e.timestamp_utc else None,
                "exception_category": e.exception_category,
                "exception_type": e.exception_type,
                "reason": e.reason,
                "review_status": e.review_status,
            }
            for e in items
        ],
    }


def get_unit_conversion_counts(db: Session) -> dict[str, int]:
    """Count canonical records where raw_unit differs from normalized_unit."""
    counts: dict[str, int] = {}
    for ds_name, model in [
        ("sensor_readings.csv", RawSensorReading),
        ("lab_results.csv", RawLabResult),
        ("chemical_usage.csv", RawChemicalUsage),
    ]:
        cnt = int(
            db.execute(
                select(func.count())
                .select_from(model)
                .where(model.raw_unit.is_not(None))
                .where(model.normalized_unit.is_not(None))
                .where(model.raw_unit != model.normalized_unit)
            ).scalar_one()
        )
        counts[ds_name] = cnt
    counts["total"] = sum(counts.values())
    return counts


def get_records_paginated(
    db: Session,
    dataset: str,
    limit: int = 25,
    offset: int = 0,
    converted_only: bool = False,
    flagged_only: bool = False,
    search: str | None = None,
) -> dict[str, Any]:
    entry = DATASET_MODELS.get(dataset)
    if entry is None:
        raise KeyError(dataset)
    model, id_col = entry

    stmt = select(model)
    count_stmt = select(func.count()).select_from(model)

    if flagged_only:
        cond = model.quality_flag != "CLEAN"
        stmt = stmt.where(cond)
        count_stmt = count_stmt.where(cond)

    if converted_only:
        if hasattr(model, "raw_unit") and hasattr(model, "normalized_unit"):
            cond = (
                model.raw_unit.is_not(None)
                & model.normalized_unit.is_not(None)
                & (model.raw_unit != model.normalized_unit)
            )
        else:
            cond = false()
        stmt = stmt.where(cond)
        count_stmt = count_stmt.where(cond)

    if search and search.strip():
        pattern = f"%{search.strip()}%"
        cond = getattr(model, id_col).ilike(pattern)
        stmt = stmt.where(cond)
        count_stmt = count_stmt.where(cond)

    total = db.execute(count_stmt).scalar_one()
    rows = db.execute(stmt.order_by(model.id.asc()).limit(limit).offset(offset)).scalars().all()
    items = []
    for r in rows:
        d = {c.name: getattr(r, c.name) for c in model.__table__.columns}
        for k, v in d.items():
            if hasattr(v, "isoformat"):
                d[k] = v.isoformat()
        items.append(d)
    return {"dataset": dataset, "total": total, "limit": limit, "offset": offset, "items": items}


def get_alignments_paginated(
    db: Session, limit: int = 25, offset: int = 0, match_status: str | None = None
) -> dict[str, Any]:
    base = select(SensorLabAlignment)
    count_stmt = select(func.count()).select_from(SensorLabAlignment)
    if match_status:
        base = base.where(SensorLabAlignment.match_status == match_status)
        count_stmt = count_stmt.where(SensorLabAlignment.match_status == match_status)

    total = db.execute(count_stmt).scalar_one()
    rows = db.execute(
        base.order_by(SensorLabAlignment.id.asc()).limit(limit).offset(offset)
    ).scalars().all()

    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "items": [
            {
                "lab_id": r.lab_id,
                "sample_id": r.sample_id,
                "parameter": r.parameter,
                "lab_timestamp_utc": r.lab_timestamp_utc.isoformat() if r.lab_timestamp_utc else None,
                "lab_value": r.lab_value,
                "lab_unit": r.lab_unit,
                "matched_reading_id": r.matched_reading_id,
                "matched_sensor_id": r.matched_sensor_id,
                "sensor_timestamp_utc": r.sensor_timestamp_utc.isoformat() if r.sensor_timestamp_utc else None,
                "sensor_value": r.sensor_value,
                "sensor_unit": r.sensor_unit,
                "time_diff_seconds": r.time_diff_seconds,
                "value_diff": r.value_diff,
                "match_status": r.match_status,
                "window_minutes": r.window_minutes,
            }
            for r in rows
        ],
    }
