"""PostgreSQL aggregation services for Phase 03 Water Quality Analytics."""
from __future__ import annotations

from datetime import date, datetime, time, timezone
from typing import Any

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.models.pipeline import (
    IngestionJob,
    QualityException,
    RawChemicalUsage,
    RawEquipmentAlarm,
    RawMaintenanceLog,
    RawSensorReading,
    SensorLabAlignment,
)


def _date_bounds(
    start_date: date | None, end_date: date | None
) -> tuple[datetime | None, datetime | None]:
    start_dt = (
        datetime.combine(start_date, time.min, tzinfo=timezone.utc)
        if start_date
        else None
    )
    end_dt = (
        datetime.combine(end_date, time.max, tzinfo=timezone.utc)
        if end_date
        else None
    )
    return start_dt, end_dt


def _apply_sensor_filters(
    stmt: Any,
    start_dt: datetime | None,
    end_dt: datetime | None,
    parameter: str | None,
) -> Any:
    if start_dt is not None:
        stmt = stmt.where(RawSensorReading.timestamp_utc >= start_dt)
    if end_dt is not None:
        stmt = stmt.where(RawSensorReading.timestamp_utc <= end_dt)
    if parameter and parameter != "ALL":
        stmt = stmt.where(RawSensorReading.parameter == parameter)
    return stmt


def get_overview_analytics(
    db: Session,
    start_date: date | None = None,
    end_date: date | None = None,
    parameter: str | None = None,
) -> dict[str, Any]:
    start_dt, end_dt = _date_bounds(start_date, end_date)

    bounds_row = db.execute(
        select(
            func.min(RawSensorReading.timestamp_utc),
            func.max(RawSensorReading.timestamp_utc),
        )
    ).one()

    total_stmt = _apply_sensor_filters(
        select(func.count()).select_from(RawSensorReading),
        start_dt,
        end_dt,
        parameter,
    )
    total_sensor_readings = int(db.execute(total_stmt).scalar_one())

    agg_stmt = _apply_sensor_filters(
        select(
            RawSensorReading.parameter,
            RawSensorReading.normalized_unit,
            func.count().label("count"),
            func.avg(RawSensorReading.normalized_value).label("avg_val"),
            func.min(RawSensorReading.normalized_value).label("min_val"),
            func.max(RawSensorReading.normalized_value).label("max_val"),
        )
        .where(RawSensorReading.is_missing.is_(False))
        .where(RawSensorReading.is_invalid.is_(False))
        .where(RawSensorReading.unit_valid.is_(True))
        .where(RawSensorReading.normalized_value.is_not(None)),
        start_dt,
        end_dt,
        parameter,
    ).group_by(RawSensorReading.parameter, RawSensorReading.normalized_unit).order_by(
        RawSensorReading.parameter, RawSensorReading.normalized_unit
    )

    averages = [
        {
            "parameter": r.parameter,
            "unit": r.normalized_unit,
            "count": int(r.count),
            "average": round(float(r.avg_val), 3) if r.avg_val is not None else None,
            "min_value": round(float(r.min_val), 3) if r.min_val is not None else None,
            "max_value": round(float(r.max_val), 3) if r.max_val is not None else None,
        }
        for r in db.execute(agg_stmt).all()
    ]

    latest_job = db.execute(
        select(IngestionJob)
        .where(IngestionJob.status == "COMPLETED")
        .order_by(IngestionJob.completed_at.desc())
        .limit(1)
    ).scalar_one_or_none()

    metrics = latest_job.metrics_json if latest_job and latest_job.metrics_json else {}
    return {
        "date_range": {
            "start_date": start_date.isoformat() if start_date else None,
            "end_date": end_date.isoformat() if end_date else None,
            "available_min_date": bounds_row[0].date().isoformat() if bounds_row[0] else None,
            "available_max_date": bounds_row[1].date().isoformat() if bounds_row[1] else None,
        },
        "active_parameter_filter": parameter or "ALL",
        "total_sensor_readings": total_sensor_readings,
        "averages_by_parameter_unit": averages,
        "completeness": {
            "primary_value_completeness_pct": metrics.get("data_completeness_percentage"),
            "cell_level_completeness_pct": metrics.get("cell_completeness_percentage"),
            "total_canonical_records": metrics.get("total_canonical_records"),
            "total_missing_values": metrics.get("total_missing_values"),
        },
        "last_updated": latest_job.completed_at.isoformat() if latest_job and latest_job.completed_at else None,
    }


def get_water_quality_trends(
    db: Session,
    start_date: date | None = None,
    end_date: date | None = None,
    parameter: str | None = None,
) -> dict[str, Any]:
    start_dt, end_dt = _date_bounds(start_date, end_date)
    day_expr = func.date(RawSensorReading.timestamp_utc)

    stmt = (
        _apply_sensor_filters(
            select(
                day_expr.label("day"),
                RawSensorReading.parameter,
                RawSensorReading.normalized_unit,
                func.count().label("count"),
                func.avg(RawSensorReading.normalized_value).label("avg_val"),
                func.min(RawSensorReading.normalized_value).label("min_val"),
                func.max(RawSensorReading.normalized_value).label("max_val"),
            )
            .where(RawSensorReading.timestamp_utc.is_not(None))
            .where(RawSensorReading.is_missing.is_(False))
            .where(RawSensorReading.is_invalid.is_(False))
            .where(RawSensorReading.unit_valid.is_(True))
            .where(RawSensorReading.normalized_value.is_not(None)),
            start_dt,
            end_dt,
            parameter,
        )
        .group_by(day_expr, RawSensorReading.parameter, RawSensorReading.normalized_unit)
        .order_by(day_expr.asc())
    )

    series: dict[str, list[dict[str, Any]]] = {
        "turbidity_ntu": [],
        "turbidity_fnu": [],
        "ph": [],
        "temperature": [],
        "flow_rate": [],
        "chlorine_residual": [],
    }

    key_map = {
        ("Turbidity", "NTU"): "turbidity_ntu",
        ("Turbidity", "FNU"): "turbidity_fnu",
        ("pH", "pH"): "ph",
        ("Temperature", "C"): "temperature",
        ("Flow rate", "m3/h"): "flow_rate",
        ("Chlorine residual", "mg/L"): "chlorine_residual",
    }

    for r in db.execute(stmt).all():
        bucket = key_map.get((r.parameter, r.normalized_unit))
        if bucket is None:
            continue
        series[bucket].append(
            {
                "date": str(r.day)[:10],
                "avg": round(float(r.avg_val), 3),
                "min": round(float(r.min_val), 3),
                "max": round(float(r.max_val), 3),
                "count": int(r.count),
                "unit": r.normalized_unit,
            }
        )

    return {"series": series}


def get_sensor_analytics(
    db: Session,
    start_date: date | None = None,
    end_date: date | None = None,
    parameter: str | None = None,
) -> dict[str, Any]:
    start_dt, end_dt = _date_bounds(start_date, end_date)

    sensor_stmt = _apply_sensor_filters(
        select(
            RawSensorReading.sensor_id,
            RawSensorReading.parameter,
            RawSensorReading.normalized_unit,
            func.count().label("total_count"),
            func.sum(case((RawSensorReading.is_missing.is_(True), 1), else_=0)).label("missing_count"),
            func.sum(case((RawSensorReading.is_invalid.is_(True), 1), else_=0)).label("invalid_count"),
            func.avg(
                case(
                    (
                        (RawSensorReading.is_missing.is_(False))
                        & (RawSensorReading.is_invalid.is_(False)),
                        RawSensorReading.normalized_value,
                    ),
                    else_=None,
                )
            ).label("avg_val"),
        ),
        start_dt,
        end_dt,
        parameter,
    ).group_by(
        RawSensorReading.sensor_id,
        RawSensorReading.parameter,
        RawSensorReading.normalized_unit,
    ).order_by(RawSensorReading.sensor_id, RawSensorReading.normalized_unit)

    sensors = []
    for r in db.execute(sensor_stmt).all():
        total = int(r.total_count)
        missing = int(r.missing_count or 0)
        invalid = int(r.invalid_count or 0)
        valid = total - missing - invalid
        sensors.append(
            {
                "sensor_id": r.sensor_id,
                "parameter": r.parameter,
                "unit": r.normalized_unit,
                "total_readings": total,
                "valid_readings": max(valid, 0),
                "missing_count": missing,
                "invalid_count": invalid,
                "availability_pct": round((max(valid, 0) / total) * 100, 2) if total else 0.0,
                "avg_value": round(float(r.avg_val), 3) if r.avg_val is not None else None,
            }
        )

    param_stmt = _apply_sensor_filters(
        select(
            RawSensorReading.parameter,
            RawSensorReading.normalized_unit,
            func.count().label("count"),
        ),
        start_dt,
        end_dt,
        parameter,
    ).group_by(RawSensorReading.parameter, RawSensorReading.normalized_unit).order_by(
        RawSensorReading.parameter, RawSensorReading.normalized_unit
    )

    parameter_distribution = [
        {
            "label": f"{r.parameter} ({r.normalized_unit})",
            "parameter": r.parameter,
            "unit": r.normalized_unit,
            "count": int(r.count),
        }
        for r in db.execute(param_stmt).all()
    ]

    day_expr = func.date(RawSensorReading.timestamp_utc)
    daily_stmt = (
        _apply_sensor_filters(
            select(
                day_expr.label("day"),
                func.count().label("total_readings"),
                func.sum(
                    case(
                        (
                            (RawSensorReading.is_missing.is_(False))
                            & (RawSensorReading.is_invalid.is_(False)),
                            1,
                        ),
                        else_=0,
                    )
                ).label("valid_readings"),
            ).where(RawSensorReading.timestamp_utc.is_not(None)),
            start_dt,
            end_dt,
            parameter,
        )
        .group_by(day_expr)
        .order_by(day_expr.asc())
    )

    daily_volume = [
        {
            "date": str(r.day)[:10],
            "total_readings": int(r.total_readings),
            "valid_readings": int(r.valid_readings or 0),
        }
        for r in db.execute(daily_stmt).all()
    ]

    return {
        "sensors": sensors,
        "parameter_distribution": parameter_distribution,
        "daily_volume": daily_volume,
    }


def get_chemical_consumption(
    db: Session,
    start_date: date | None = None,
    end_date: date | None = None,
) -> dict[str, Any]:
    start_dt, end_dt = _date_bounds(start_date, end_date)

    base_filter = [
        RawChemicalUsage.is_missing.is_(False),
        RawChemicalUsage.is_invalid.is_(False),
        RawChemicalUsage.unit_valid.is_(True),
        RawChemicalUsage.normalized_quantity.is_not(None),
    ]
    if start_dt is not None:
        base_filter.append(RawChemicalUsage.timestamp_utc >= start_dt)
    if end_dt is not None:
        base_filter.append(RawChemicalUsage.timestamp_utc <= end_dt)

    chem_stmt = (
        select(
            RawChemicalUsage.chemical_name,
            RawChemicalUsage.normalized_unit,
            func.count().label("event_count"),
            func.sum(RawChemicalUsage.normalized_quantity).label("total_qty"),
            func.avg(RawChemicalUsage.normalized_quantity).label("avg_qty"),
        )
        .where(*base_filter)
        .group_by(RawChemicalUsage.chemical_name, RawChemicalUsage.normalized_unit)
        .order_by(RawChemicalUsage.chemical_name, RawChemicalUsage.normalized_unit)
    )

    by_chemical_unit = [
        {
            "chemical_name": r.chemical_name,
            "unit": r.normalized_unit,
            "event_count": int(r.event_count),
            "total_quantity": round(float(r.total_qty), 2),
            "avg_quantity": round(float(r.avg_qty), 2),
        }
        for r in db.execute(chem_stmt).all()
    ]

    day_expr = func.date(RawChemicalUsage.timestamp_utc)
    daily_stmt = (
        select(
            day_expr.label("day"),
            RawChemicalUsage.normalized_unit,
            func.count().label("event_count"),
            func.sum(RawChemicalUsage.normalized_quantity).label("total_qty"),
        )
        .where(*base_filter)
        .where(RawChemicalUsage.timestamp_utc.is_not(None))
        .group_by(day_expr, RawChemicalUsage.normalized_unit)
        .order_by(day_expr.asc())
    )

    daily_by_date: dict[str, dict[str, Any]] = {}
    for r in db.execute(daily_stmt).all():
        d_str = str(r.day)[:10]
        entry = daily_by_date.setdefault(d_str, {"date": d_str, "kg": 0.0, "L": 0.0})
        if r.normalized_unit in ("kg", "L"):
            entry[r.normalized_unit] = round(float(r.total_qty), 2)

    unit_totals_stmt = (
        select(
            RawChemicalUsage.normalized_unit,
            func.count().label("event_count"),
            func.sum(RawChemicalUsage.normalized_quantity).label("total_qty"),
        )
        .where(*base_filter)
        .group_by(RawChemicalUsage.normalized_unit)
    )
    unit_totals = [
        {
            "unit": r.normalized_unit,
            "event_count": int(r.event_count),
            "total_quantity": round(float(r.total_qty), 2),
        }
        for r in db.execute(unit_totals_stmt).all()
    ]

    return {
        "by_chemical_unit": by_chemical_unit,
        "daily_trends": list(daily_by_date.values()),
        "unit_totals": unit_totals,
        "note": "Mass (kg) and volume (L) are kept strictly separate.",
    }


def get_equipment_alarms_analytics(
    db: Session,
    start_date: date | None = None,
    end_date: date | None = None,
) -> dict[str, Any]:
    start_dt, end_dt = _date_bounds(start_date, end_date)
    alarm_filters = []
    maint_filters = []
    if start_dt is not None:
        alarm_filters.append(RawEquipmentAlarm.timestamp_utc >= start_dt)
        maint_filters.append(RawMaintenanceLog.timestamp_utc >= start_dt)
    if end_dt is not None:
        alarm_filters.append(RawEquipmentAlarm.timestamp_utc <= end_dt)
        maint_filters.append(RawMaintenanceLog.timestamp_utc <= end_dt)

    total_alarms = int(
        db.execute(
            select(func.count()).select_from(RawEquipmentAlarm).where(*alarm_filters)
        ).scalar_one()
    )

    sev_rows = db.execute(
        select(RawEquipmentAlarm.severity, func.count().label("count"))
        .where(*alarm_filters)
        .group_by(RawEquipmentAlarm.severity)
        .order_by(RawEquipmentAlarm.severity)
    ).all()
    severity_distribution = [{"severity": r.severity, "count": int(r.count)} for r in sev_rows]

    eq_rows = db.execute(
        select(RawEquipmentAlarm.equipment_id, func.count().label("count"))
        .where(*alarm_filters)
        .group_by(RawEquipmentAlarm.equipment_id)
        .order_by(func.count().desc(), RawEquipmentAlarm.equipment_id)
    ).all()
    by_equipment = [{"equipment_id": r.equipment_id, "count": int(r.count)} for r in eq_rows]

    day_expr = func.date(RawEquipmentAlarm.timestamp_utc)
    daily_rows = db.execute(
        select(day_expr.label("day"), func.count().label("count"))
        .where(*alarm_filters)
        .where(RawEquipmentAlarm.timestamp_utc.is_not(None))
        .group_by(day_expr)
        .order_by(day_expr.asc())
    ).all()
    daily_alarms = [{"date": str(r.day)[:10], "count": int(r.count)} for r in daily_rows]

    maint_total = int(
        db.execute(
            select(func.count()).select_from(RawMaintenanceLog).where(*maint_filters)
        ).scalar_one()
    )
    maint_status_rows = db.execute(
        select(
            RawMaintenanceLog.status.label("status"),
            func.count().label("count"),
        )
        .where(*maint_filters)
        .group_by(RawMaintenanceLog.status)
        .order_by(func.count().desc())
    ).all()
    maintenance_by_status = [
        {"status": r.status or "Missing", "count": int(r.count)} for r in maint_status_rows
    ]

    return {
        "total_alarms": total_alarms,
        "severity_distribution": severity_distribution,
        "by_equipment": by_equipment,
        "daily_alarms": daily_alarms,
        "maintenance_summary": {
            "total_logs": maint_total,
            "by_status": maintenance_by_status,
        },
    }


def get_data_quality_analytics(db: Session) -> dict[str, Any]:
    latest_job = db.execute(
        select(IngestionJob)
        .where(IngestionJob.status == "COMPLETED")
        .order_by(IngestionJob.completed_at.desc())
        .limit(1)
    ).scalar_one_or_none()

    metrics = latest_job.metrics_json if latest_job and latest_job.metrics_json else {}

    exc_rows = db.execute(
        select(
            QualityException.exception_category,
            QualityException.exception_type,
            func.count().label("count"),
        )
        .group_by(QualityException.exception_category, QualityException.exception_type)
        .order_by(QualityException.exception_category, QualityException.exception_type)
    ).all()

    align_rows = db.execute(
        select(SensorLabAlignment.match_status, func.count().label("count"))
        .group_by(SensorLabAlignment.match_status)
        .order_by(SensorLabAlignment.match_status)
    ).all()

    return {
        "completeness": {
            "primary_value_completeness_pct": metrics.get("data_completeness_percentage"),
            "cell_level_completeness_pct": metrics.get("cell_completeness_percentage"),
            "total_canonical_records": metrics.get("total_canonical_records"),
            "total_canonical_cells": metrics.get("total_canonical_cells"),
            "total_missing_values": metrics.get("total_missing_values"),
        },
        "counts": {
            "total_records_ingested": metrics.get("total_records_ingested"),
            "duplicate_record_count": metrics.get("duplicate_record_count"),
            "invalid_and_rejected_count": metrics.get("invalid_and_rejected_count"),
            "unit_validation_failures": metrics.get("unit_validation_failures"),
            "threshold_exception_count": metrics.get("threshold_exception_count"),
        },
        "exceptions_breakdown": [
            {
                "category": r.exception_category,
                "type": r.exception_type,
                "count": int(r.count),
            }
            for r in exc_rows
        ],
        "sensor_lab_alignment": [
            {"status": r.match_status, "count": int(r.count)} for r in align_rows
        ],
    }


def get_process_correlation(
    db: Session,
    start_date: date | None = None,
    end_date: date | None = None,
) -> dict[str, Any]:
    start_dt, end_dt = _date_bounds(start_date, end_date)
    s_day = func.date(RawSensorReading.timestamp_utc)
    a_day = func.date(RawEquipmentAlarm.timestamp_utc)
    m_day = func.date(RawMaintenanceLog.timestamp_utc)
    e_day = func.date(QualityException.timestamp_utc)

    sensor_filters = [
        RawSensorReading.timestamp_utc.is_not(None),
        RawSensorReading.is_missing.is_(False),
        RawSensorReading.is_invalid.is_(False),
        RawSensorReading.parameter == "Turbidity",
        RawSensorReading.normalized_unit == "NTU",
    ]
    alarm_filters = [RawEquipmentAlarm.timestamp_utc.is_not(None)]
    maint_filters = [RawMaintenanceLog.timestamp_utc.is_not(None)]
    exc_filters = [
        QualityException.timestamp_utc.is_not(None),
        QualityException.exception_category == "PROCESS_THRESHOLD",
    ]
    if start_dt is not None:
        sensor_filters.append(RawSensorReading.timestamp_utc >= start_dt)
        alarm_filters.append(RawEquipmentAlarm.timestamp_utc >= start_dt)
        maint_filters.append(RawMaintenanceLog.timestamp_utc >= start_dt)
        exc_filters.append(QualityException.timestamp_utc >= start_dt)
    if end_dt is not None:
        sensor_filters.append(RawSensorReading.timestamp_utc <= end_dt)
        alarm_filters.append(RawEquipmentAlarm.timestamp_utc <= end_dt)
        maint_filters.append(RawMaintenanceLog.timestamp_utc <= end_dt)
        exc_filters.append(QualityException.timestamp_utc <= end_dt)

    by_day: dict[str, dict[str, Any]] = {}

    def _ensure(d_str: str) -> dict[str, Any]:
        return by_day.setdefault(
            d_str,
            {
                "date": d_str,
                "alarms_count": 0,
                "maintenance_count": 0,
                "threshold_breaches": 0,
                "avg_turbidity_ntu": None,
            },
        )

    for r in db.execute(
        select(a_day.label("day"), func.count().label("cnt"))
        .where(*alarm_filters)
        .group_by(a_day)
    ).all():
        _ensure(str(r.day)[:10])["alarms_count"] = int(r.cnt)

    for r in db.execute(
        select(m_day.label("day"), func.count().label("cnt"))
        .where(*maint_filters)
        .group_by(m_day)
    ).all():
        _ensure(str(r.day)[:10])["maintenance_count"] = int(r.cnt)

    for r in db.execute(
        select(e_day.label("day"), func.count().label("cnt"))
        .where(*exc_filters)
        .group_by(e_day)
    ).all():
        _ensure(str(r.day)[:10])["threshold_breaches"] = int(r.cnt)

    for r in db.execute(
        select(s_day.label("day"), func.avg(RawSensorReading.normalized_value).label("avg_v"))
        .where(*sensor_filters)
        .group_by(s_day)
    ).all():
        _ensure(str(r.day)[:10])["avg_turbidity_ntu"] = round(float(r.avg_v), 3)

    daily_correlation = [by_day[k] for k in sorted(by_day.keys())]

    eq_alarms = {
        r.equipment_id: (int(r.total), int(r.hc or 0))
        for r in db.execute(
            select(
                RawEquipmentAlarm.equipment_id,
                func.count().label("total"),
                func.sum(
                    case((RawEquipmentAlarm.severity.in_(["HIGH", "CRITICAL"]), 1), else_=0)
                ).label("hc"),
            )
            .where(*alarm_filters)
            .group_by(RawEquipmentAlarm.equipment_id)
        ).all()
    }
    eq_maint = {
        r.equipment_id: int(r.total)
        for r in db.execute(
            select(RawMaintenanceLog.equipment_id, func.count().label("total"))
            .where(*maint_filters)
            .group_by(RawMaintenanceLog.equipment_id)
        ).all()
    }
    equipment_ids = sorted(set(eq_alarms.keys()) | set(eq_maint.keys()))
    equipment_correlation = [
        {
            "equipment_id": eq,
            "alarm_count": eq_alarms.get(eq, (0, 0))[0],
            "high_critical_alarms": eq_alarms.get(eq, (0, 0))[1],
            "maintenance_count": eq_maint.get(eq, 0),
        }
        for eq in equipment_ids
    ]

    return {
        "daily_correlation": daily_correlation,
        "equipment_correlation": equipment_correlation,
        "methodology_note": "Temporal and equipment-level co-occurrence only; correlation does not imply causation.",
    }
