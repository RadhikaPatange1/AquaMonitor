"""FastAPI endpoints for Phase 05 Operator Review & Evidence-Backed Findings."""
from __future__ import annotations

import re
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.services.report_service import generate_operator_report_pdf
from app.services.review_service import (
    get_finding_evidence,
    get_review_findings,
    get_review_overview,
    get_review_summary,
    get_review_time_periods,
)

router = APIRouter(prefix="/api/review", tags=["Operator Review"])


def _validate_date_range(start_date: date | None, end_date: date | None) -> None:
    if start_date and end_date and start_date > end_date:
        raise HTTPException(
            status_code=400, detail="start_date must be less than or equal to end_date"
        )


@router.get("/overview")
def review_overview(
    start_date: date | None = Query(None),
    end_date: date | None = Query(None),
    parameter: str | None = Query(None),
    db: Session = Depends(get_db),
):
    _validate_date_range(start_date, end_date)
    return get_review_overview(db, start_date=start_date, end_date=end_date, parameter=parameter)


@router.get("/findings")
def review_findings(
    start_date: date | None = Query(None),
    end_date: date | None = Query(None),
    parameter: str | None = Query(None),
    severity: str | None = Query(None),
    category: str | None = Query(None),
    search: str | None = Query(None),
    sort_by: str = Query("timestamp"),
    sort_dir: str = Query("desc"),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    _validate_date_range(start_date, end_date)
    return get_review_findings(
        db,
        start_date=start_date,
        end_date=end_date,
        parameter=parameter,
        severity=severity,
        category=category,
        search=search,
        sort_by=sort_by,
        sort_dir=sort_dir,
        limit=limit,
        offset=offset,
    )


@router.get("/time-periods")
def review_time_periods(
    start_date: date | None = Query(None),
    end_date: date | None = Query(None),
    parameter: str | None = Query(None),
    window_hours: int = Query(6, ge=1, le=72),
    db: Session = Depends(get_db),
):
    _validate_date_range(start_date, end_date)
    return get_review_time_periods(
        db,
        start_date=start_date,
        end_date=end_date,
        parameter=parameter,
        window_hours=window_hours,
    )


@router.get("/evidence/{finding_id}")
def review_evidence(finding_id: str, db: Session = Depends(get_db)):
    evidence = get_finding_evidence(db, finding_id)
    if evidence is None:
        raise HTTPException(status_code=404, detail=f"Finding '{finding_id}' not found")
    return evidence


@router.get("/summary")
def review_summary(
    start_date: date | None = Query(None),
    end_date: date | None = Query(None),
    parameter: str | None = Query(None),
    db: Session = Depends(get_db),
):
    _validate_date_range(start_date, end_date)
    return get_review_summary(db, start_date=start_date, end_date=end_date, parameter=parameter)


@router.get("/report")
def review_report(
    format: str = Query("pdf"),
    start_date: date | None = Query(None),
    end_date: date | None = Query(None),
    parameter: str | None = Query(None),
    db: Session = Depends(get_db),
):
    _validate_date_range(start_date, end_date)
    if format.lower() != "pdf":
        raise HTTPException(
            status_code=400, detail=f"Unsupported report format '{format}'. Only 'pdf' is supported."
        )
    pdf_bytes = generate_operator_report_pdf(
        db, start_date=start_date, end_date=end_date, parameter=parameter
    )
    range_part = (
        f"{start_date.isoformat()}_to_{end_date.isoformat()}"
        if start_date and end_date
        else "full_scope"
    )
    safe_param = (
        re.sub(r"[^a-z0-9_-]+", "_", parameter.lower()).strip("_")
        if parameter and parameter != "ALL"
        else ""
    )
    param_part = f"_{safe_param}" if safe_param else ""
    filename = f"aquamonitor_operator_report_{range_part}{param_part}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
