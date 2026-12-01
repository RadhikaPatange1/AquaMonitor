"""FastAPI endpoints for Phase 03 Water Quality Analytics Dashboard."""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.services.analytics_service import (
    get_chemical_consumption,
    get_data_quality_analytics,
    get_equipment_alarms_analytics,
    get_overview_analytics,
    get_process_correlation,
    get_sensor_analytics,
    get_water_quality_trends,
)

router = APIRouter(prefix="/api/analytics", tags=["Analytics"])


def _validate_date_range(start_date: date | None, end_date: date | None) -> None:
    if start_date and end_date and start_date > end_date:
        raise HTTPException(
            status_code=400, detail="start_date must be less than or equal to end_date"
        )


@router.get("/overview")
def analytics_overview(
    start_date: date | None = Query(None),
    end_date: date | None = Query(None),
    parameter: str | None = Query(None),
    db: Session = Depends(get_db),
):
    _validate_date_range(start_date, end_date)
    return get_overview_analytics(db, start_date=start_date, end_date=end_date, parameter=parameter)


@router.get("/water-quality-trends")
def analytics_water_quality_trends(
    start_date: date | None = Query(None),
    end_date: date | None = Query(None),
    parameter: str | None = Query(None),
    db: Session = Depends(get_db),
):
    _validate_date_range(start_date, end_date)
    return get_water_quality_trends(db, start_date=start_date, end_date=end_date, parameter=parameter)


@router.get("/sensors")
def analytics_sensors(
    start_date: date | None = Query(None),
    end_date: date | None = Query(None),
    parameter: str | None = Query(None),
    db: Session = Depends(get_db),
):
    _validate_date_range(start_date, end_date)
    return get_sensor_analytics(db, start_date=start_date, end_date=end_date, parameter=parameter)


@router.get("/chemical-consumption")
def analytics_chemical_consumption(
    start_date: date | None = Query(None),
    end_date: date | None = Query(None),
    db: Session = Depends(get_db),
):
    _validate_date_range(start_date, end_date)
    return get_chemical_consumption(db, start_date=start_date, end_date=end_date)


@router.get("/equipment-alarms")
def analytics_equipment_alarms(
    start_date: date | None = Query(None),
    end_date: date | None = Query(None),
    db: Session = Depends(get_db),
):
    _validate_date_range(start_date, end_date)
    return get_equipment_alarms_analytics(db, start_date=start_date, end_date=end_date)


@router.get("/data-quality")
def analytics_data_quality(db: Session = Depends(get_db)):
    return get_data_quality_analytics(db)


@router.get("/process-correlation")
def analytics_process_correlation(
    start_date: date | None = Query(None),
    end_date: date | None = Query(None),
    db: Session = Depends(get_db),
):
    _validate_date_range(start_date, end_date)
    return get_process_correlation(db, start_date=start_date, end_date=end_date)
