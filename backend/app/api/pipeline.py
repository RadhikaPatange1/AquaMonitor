"""FastAPI endpoints for Phase 02 data ingestion, cleaning, and inspection."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.database.session import get_db
from app.processing.pipeline import run_phase02_pipeline
from app.services.pipeline_service import (
    get_alignments_paginated,
    get_audit_logs,
    get_exceptions_paginated,
    get_job_history,
    get_latest_job,
    get_records_paginated,
    get_unit_conversion_counts,
)

router = APIRouter(prefix="/api/pipeline", tags=["Pipeline"])


@router.post("/run")
def trigger_pipeline(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    """Execute ingestion, cleaning, unit normalization, lab alignment, and persistence."""
    try:
        return run_phase02_pipeline(db, settings.datasets_dir)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Pipeline execution failed: {exc}") from exc


@router.get("/status")
def pipeline_status(db: Session = Depends(get_db)):
    job = get_latest_job(db)
    if job is None:
        return {"status": "NOT_RUN", "message": "No pipeline run recorded yet."}
    return {
        "job_id": job.job_id,
        "status": job.status,
        "started_at": job.started_at.isoformat(),
        "completed_at": job.completed_at.isoformat() if job.completed_at else None,
        "datasets_processed": job.datasets_processed,
        "total_rows_loaded": job.total_rows_loaded,
        "total_rows_rejected": job.total_rows_rejected,
        "metrics": job.metrics_json,
    }


@router.get("/history")
def pipeline_history(
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    return {
        "jobs": get_job_history(db, limit=limit),
        "audit_logs": get_audit_logs(db, limit=50),
    }


@router.get("/datasets")
def dataset_summaries(db: Session = Depends(get_db)):
    job = get_latest_job(db)
    if job is None or not job.metrics_json:
        return {"status": "NOT_RUN", "datasets": {}}
    return {
        "job_id": job.job_id,
        "datasets": job.metrics_json.get("datasets", {}),
    }


@router.get("/quality-summary")
def quality_summary(db: Session = Depends(get_db)):
    job = get_latest_job(db)
    if job is None or not job.metrics_json:
        return {"status": "NOT_RUN", "metrics": None}
    m = job.metrics_json
    conv = get_unit_conversion_counts(db)
    return {
        "job_id": job.job_id,
        "data_quality_metrics": {
            "total_records_ingested": m.get("total_records_ingested"),
            "total_canonical_records": m.get("total_canonical_records"),
            "total_canonical_cells": m.get("total_canonical_cells"),
            "total_missing_values": m.get("total_missing_values"),
            "data_completeness_percentage": m.get("data_completeness_percentage"),
            "cell_completeness_percentage": m.get("cell_completeness_percentage"),
            "invalid_and_rejected_count": m.get("invalid_and_rejected_count"),
            "duplicate_record_count": m.get("duplicate_record_count"),
            "unit_validation_failures": m.get("unit_validation_failures"),
            "unit_conversions_count": conv["total"],
            "unit_conversions_by_dataset": conv,
            "sensor_lab_matching": m.get("sensor_lab_matching"),
        },
        "process_performance_metrics": {
            "threshold_exception_count": m.get("threshold_exception_count"),
            "note": "Threshold exceptions use configurable demonstration limits, not statutory standards.",
        },
        "interpretation": m.get("interpretation"),
    }


@router.get("/exceptions")
def list_exceptions(
    limit: int = Query(25, ge=1, le=200),
    offset: int = Query(0, ge=0),
    category: str | None = Query(None),
    exception_type: str | None = Query(None),
    source_dataset: str | None = Query(None),
    db: Session = Depends(get_db),
):
    return get_exceptions_paginated(
        db,
        limit=limit,
        offset=offset,
        category=category,
        exception_type=exception_type,
        source_dataset=source_dataset,
    )


@router.get("/records/{dataset}")
def inspect_records(
    dataset: str,
    limit: int = Query(25, ge=1, le=200),
    offset: int = Query(0, ge=0),
    converted_only: bool = Query(False),
    flagged_only: bool = Query(False),
    search: str | None = Query(None),
    db: Session = Depends(get_db),
):
    try:
        return get_records_paginated(
            db,
            dataset=dataset,
            limit=limit,
            offset=offset,
            converted_only=converted_only,
            flagged_only=flagged_only,
            search=search,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=f"Unknown dataset '{dataset}'") from exc


@router.get("/alignment")
def inspect_alignment(
    limit: int = Query(25, ge=1, le=200),
    offset: int = Query(0, ge=0),
    match_status: str | None = Query(None),
    db: Session = Depends(get_db),
):
    job = get_latest_job(db)
    summary = job.metrics_json.get("sensor_lab_matching") if job and job.metrics_json else None
    data = get_alignments_paginated(db, limit=limit, offset=offset, match_status=match_status)
    return {"summary": summary, **data}
