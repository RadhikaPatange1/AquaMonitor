"""Phase 05 Operator Review & Evidence-Backed Findings service."""
from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.pipeline import (
    IngestionJob,
    QualityException,
    RawChemicalUsage,
    RawEquipmentAlarm,
    RawLabResult,
    RawMaintenanceLog,
    RawSensorReading,
    SensorLabAlignment,
)
from app.processing.thresholds import DEMO_OPERATIONAL_THRESHOLDS, PHYSICAL_BOUNDS

SEVERITY_RANK = {"HIGH": 3, "MEDIUM": 2, "LOW": 1}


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


def _classify_exception_severity(exc: QualityException) -> str:
    if exc.exception_category == "PROCESS_THRESHOLD":
        val = exc.observed_value
        p = exc.parameter
        if val is not None:
            if p == "Turbidity" and val > 2.0:
                return "HIGH"
            if p == "Chlorine residual" and (val < 0.1 or val > 4.5):
                return "HIGH"
            if p == "pH" and (val < 6.0 or val > 9.0):
                return "HIGH"
            if p == "Temperature" and (val < 2.0 or val > 38.0):
                return "HIGH"
        return "MEDIUM"

    if exc.exception_type in ("INVALID_MEASUREMENT", "UNKNOWN_UNIT"):
        return "HIGH"
    if exc.exception_type == "UNMATCHED_SAMPLE":
        return "MEDIUM"
    return "LOW"


def _classify_alignment_severity(al: SensorLabAlignment) -> str:
    if al.match_status == "UNIT_MISMATCH":
        return "HIGH"
    if al.match_status in ("UNMATCHED_SAMPLE", "NO_WINDOW_MATCH"):
        return "MEDIUM"
    return "LOW"


def _exception_recommendation(exc: QualityException) -> str:
    if exc.exception_category == "PROCESS_THRESHOLD":
        return (
            f"Inspect {exc.parameter} trend around this timestamp, verify online sensor calibration, "
            f"and cross-check paired laboratory results before any operational adjustment."
        )
    if exc.exception_type == "INVALID_MEASUREMENT":
        return (
            f"Investigate instrument fault, signal clipping, or manual entry error for {exc.record_id}; "
            f"raw value is outside physical domain bounds and excluded from analytics."
        )
    if exc.exception_type == "UNKNOWN_UNIT":
        return (
            f"Review sensor/lab metadata for {exc.record_id}; unit '{exc.unit or 'missing'}' "
            f"is incompatible with parameter '{exc.parameter}'."
        )
    if exc.exception_type == "UNMATCHED_SAMPLE":
        return (
            f"Verify sample chain-of-custody for {exc.record_id}; unmatched sample IDs do not "
            f"indicate a confirmed treatment failure."
        )
    if exc.exception_type == "MISSING_VALUE":
        return (
            f"Check telemetry continuity or lab log entry for {exc.record_id}; "
            f"missing observation is preserved as NULL (not zero-filled)."
        )
    return f"Review duplicate ingestion record {exc.record_id} for upstream telemetry replay."


def _alignment_recommendation(al: SensorLabAlignment) -> str:
    if al.match_status == "UNIT_MISMATCH":
        return (
            f"Lab sample {al.lab_id} ({al.lab_unit}) and nearby sensor readings use different optical/measurement "
            f"scales (e.g., NTU vs FNU are never cross-converted). Verify sensor unit configuration."
        )
    if al.match_status == "UNMATCHED_SAMPLE":
        return (
            f"Sample {al.sample_id} is flagged unmatched; verify sample registration. "
            f"Unmatched records are not classified as confirmed treatment failures."
        )
    if al.match_status == "NO_WINDOW_MATCH":
        return (
            f"No valid {al.parameter} sensor reading in '{al.lab_unit}' was found within "
            f"+/-{al.window_minutes} minutes. Inspect sensor uptime around sample collection."
        )
    return (
        f"Lab record {al.lab_id} was skipped from alignment due to missing or physically invalid "
        f"laboratory observation; verify lab assay sheet."
    )


def _exception_to_finding(exc: QualityException) -> dict[str, Any]:
    ts = exc.timestamp_utc.isoformat() if exc.timestamp_utc else None
    is_thresh = exc.exception_category == "PROCESS_THRESHOLD"
    spec = DEMO_OPERATIONAL_THRESHOLDS.get(exc.parameter)
    bounds = PHYSICAL_BOUNDS.get(exc.parameter)

    configured_threshold = exc.applicable_threshold
    if is_thresh and spec:
        configured_threshold = f"{spec.label} (non-statutory demonstration limit)"
    elif exc.exception_type == "INVALID_MEASUREMENT" and bounds:
        configured_threshold = f"Physical domain bounds [{bounds[0]}, {bounds[1]}]"

    return {
        "finding_id": f"FND-EXC-{exc.id}",
        "source_type": "QUALITY_EXCEPTION",
        "category": "THRESHOLD_VIOLATION" if is_thresh else exc.exception_type,
        "title": f"{exc.parameter} — {exc.exception_type.replace('_', ' ').title()}",
        "description": exc.reason,
        "severity": _classify_exception_severity(exc),
        "first_observed_at": ts,
        "last_observed_at": ts,
        "parameter": exc.parameter,
        "unit": exc.unit,
        "supporting_record_ids": [exc.record_id],
        "observed_values": [exc.observed_value],
        "configured_threshold": configured_threshold,
        "threshold_type": "NON_STATUTORY_DEMO" if is_thresh else "DATA_INTEGRITY",
        "source_dataset": exc.source_dataset,
        "recommended_investigation": _exception_recommendation(exc),
    }


def _alignment_to_finding(al: SensorLabAlignment) -> dict[str, Any]:
    ts = al.lab_timestamp_utc.isoformat() if al.lab_timestamp_utc else None
    return {
        "finding_id": f"FND-ALIGN-{al.lab_id}",
        "source_type": "SENSOR_LAB_ALIGNMENT",
        "category": f"SENSOR_LAB_{al.match_status}",
        "title": f"{al.parameter} Alignment — {al.match_status.replace('_', ' ').title()}",
        "description": (
            f"Lab sample {al.lab_id} ({al.sample_id}) could not be paired within +/-{al.window_minutes} min "
            f"same-unit window ({al.match_status})."
        ),
        "severity": _classify_alignment_severity(al),
        "first_observed_at": ts,
        "last_observed_at": ts,
        "parameter": al.parameter,
        "unit": al.lab_unit,
        "supporting_record_ids": [al.lab_id, al.sample_id],
        "observed_values": [al.lab_value],
        "configured_threshold": f"+/-{al.window_minutes} min same-unit alignment window",
        "threshold_type": "ALIGNMENT_WINDOW",
        "source_dataset": "lab_results.csv",
        "recommended_investigation": _alignment_recommendation(al),
    }


def _load_filtered_exceptions(
    db: Session,
    start_dt: datetime | None,
    end_dt: datetime | None,
    parameter: str | None,
) -> list[QualityException]:
    stmt = select(QualityException)
    if start_dt is not None:
        stmt = stmt.where(QualityException.timestamp_utc >= start_dt)
    if end_dt is not None:
        stmt = stmt.where(QualityException.timestamp_utc <= end_dt)
    if parameter and parameter != "ALL":
        stmt = stmt.where(QualityException.parameter == parameter)
    return list(db.execute(stmt.order_by(QualityException.timestamp_utc.desc().nullslast(), QualityException.id.asc())).scalars().all())


def _load_filtered_non_matched_alignments(
    db: Session,
    start_dt: datetime | None,
    end_dt: datetime | None,
    parameter: str | None,
) -> list[SensorLabAlignment]:
    stmt = select(SensorLabAlignment).where(SensorLabAlignment.match_status != "MATCHED")
    if start_dt is not None:
        stmt = stmt.where(SensorLabAlignment.lab_timestamp_utc >= start_dt)
    if end_dt is not None:
        stmt = stmt.where(SensorLabAlignment.lab_timestamp_utc <= end_dt)
    if parameter and parameter != "ALL":
        stmt = stmt.where(SensorLabAlignment.parameter == parameter)
    return list(db.execute(stmt.order_by(SensorLabAlignment.lab_timestamp_utc.desc().nullslast(), SensorLabAlignment.id.asc())).scalars().all())


def compute_time_periods(
    exceptions: list[QualityException],
    window_hours: int = 6,
) -> list[dict[str, Any]]:
    """Group timestamped exceptions into contiguous operational review windows per parameter."""
    by_param: dict[str, list[QualityException]] = {}
    for exc in exceptions:
        if exc.timestamp_utc is not None:
            by_param.setdefault(exc.parameter, []).append(exc)

    periods: list[dict[str, Any]] = []
    gap = timedelta(hours=window_hours)

    for param, rows in by_param.items():
        rows_sorted = sorted(rows, key=lambda r: r.timestamp_utc or datetime.min.replace(tzinfo=timezone.utc))
        clusters: list[list[QualityException]] = []
        current: list[QualityException] = []

        for r in rows_sorted:
            if not current:
                current = [r]
            else:
                prev_ts = current[-1].timestamp_utc
                if prev_ts is not None and r.timestamp_utc is not None and (r.timestamp_utc - prev_ts) <= gap:
                    current.append(r)
                else:
                    clusters.append(current)
                    current = [r]
        if current:
            clusters.append(current)

        for idx, cl in enumerate(clusters, start=1):
            start_ts = cl[0].timestamp_utc
            end_ts = cl[-1].timestamp_utc
            thresh_cnt = sum(1 for c in cl if c.exception_category == "PROCESS_THRESHOLD")
            dq_cnt = len(cl) - thresh_cnt
            is_repeated = thresh_cnt >= 2 or len(cl) >= 3
            max_sev = max((SEVERITY_RANK[_classify_exception_severity(c)] for c in cl), default=1)
            sev_label = "HIGH" if max_sev == 3 else "MEDIUM" if max_sev == 2 else "LOW"
            periods.append(
                {
                    "period_id": f"TP-{param.upper().replace(' ', '-')}-{idx:03d}",
                    "parameter": param,
                    "start_time": start_ts.isoformat() if start_ts else None,
                    "end_time": end_ts.isoformat() if end_ts else None,
                    "total_records": len(cl),
                    "threshold_violations": thresh_cnt,
                    "data_quality_issues": dq_cnt,
                    "pattern_type": "REPEATED_VIOLATION" if is_repeated else "ISOLATED_OBSERVATION",
                    "severity": sev_label,
                    "supporting_record_ids": [c.record_id for c in cl[:10]],
                    "summary": (
                        f"{len(cl)} flagged observation(s) for {param} "
                        f"({thresh_cnt} demonstration threshold, {dq_cnt} data quality)."
                    ),
                }
            )

    periods.sort(key=lambda p: (p["total_records"], p["start_time"] or ""), reverse=True)
    return periods


def get_review_overview(
    db: Session,
    start_date: date | None = None,
    end_date: date | None = None,
    parameter: str | None = None,
) -> dict[str, Any]:
    start_dt, end_dt = _date_bounds(start_date, end_date)
    exceptions = _load_filtered_exceptions(db, start_dt, end_dt, parameter)
    non_matched = _load_filtered_non_matched_alignments(db, start_dt, end_dt, parameter)
    periods = compute_time_periods(exceptions)

    findings = [_exception_to_finding(e) for e in exceptions] + [
        _alignment_to_finding(a) for a in non_matched
    ]
    high_priority = sum(1 for f in findings if f["severity"] == "HIGH")
    review_record_ids = {rid for f in findings for rid in f["supporting_record_ids"]}

    # Alignment summary from SensorLabAlignment table
    align_stmt = select(SensorLabAlignment.match_status, func.count()).group_by(SensorLabAlignment.match_status)
    if start_dt is not None:
        align_stmt = align_stmt.where(SensorLabAlignment.lab_timestamp_utc >= start_dt)
    if end_dt is not None:
        align_stmt = align_stmt.where(SensorLabAlignment.lab_timestamp_utc <= end_dt)
    if parameter and parameter != "ALL":
        align_stmt = align_stmt.where(SensorLabAlignment.parameter == parameter)
    align_counts = {str(r[0]): int(r[1]) for r in db.execute(align_stmt).all()}
    total_lab = sum(align_counts.values())
    matched_lab = align_counts.get("MATCHED", 0)
    align_pct = round((matched_lab / total_lab) * 100, 2) if total_lab else 0.0

    # Valid sensor reading count for threshold exception rate
    sensor_valid_stmt = (
        select(func.count())
        .select_from(RawSensorReading)
        .where(RawSensorReading.is_missing.is_(False))
        .where(RawSensorReading.is_invalid.is_(False))
        .where(RawSensorReading.unit_valid.is_(True))
    )
    if start_dt is not None:
        sensor_valid_stmt = sensor_valid_stmt.where(RawSensorReading.timestamp_utc >= start_dt)
    if end_dt is not None:
        sensor_valid_stmt = sensor_valid_stmt.where(RawSensorReading.timestamp_utc <= end_dt)
    if parameter and parameter != "ALL":
        sensor_valid_stmt = sensor_valid_stmt.where(RawSensorReading.parameter == parameter)
    valid_sensor_count = int(db.execute(sensor_valid_stmt).scalar_one())

    thresh_count = sum(1 for e in exceptions if e.exception_category == "PROCESS_THRESHOLD")
    thresh_rate_pct = round((thresh_count / valid_sensor_count) * 100, 2) if valid_sensor_count else 0.0

    latest_job = db.execute(
        select(IngestionJob)
        .where(IngestionJob.status == "COMPLETED")
        .order_by(IngestionJob.completed_at.desc())
        .limit(1)
    ).scalar_one_or_none()
    metrics = latest_job.metrics_json if latest_job and latest_job.metrics_json else {}

    bounds_row = db.execute(
        select(
            func.min(RawSensorReading.timestamp_utc),
            func.max(RawSensorReading.timestamp_utc),
        )
    ).one()

    return {
        "date_range": {
            "start_date": start_date.isoformat() if start_date else None,
            "end_date": end_date.isoformat() if end_date else None,
            "available_min_date": bounds_row[0].date().isoformat() if bounds_row[0] else None,
            "available_max_date": bounds_row[1].date().isoformat() if bounds_row[1] else None,
        },
        "active_parameter_filter": parameter or "ALL",
        "review_counts": {
            "total_findings": len(findings),
            "high_priority_findings": high_priority,
            "affected_time_periods": len(periods),
            "repeated_violation_periods": sum(1 for p in periods if p["pattern_type"] == "REPEATED_VIOLATION"),
            "sensor_lab_unmatched_observations": len(non_matched),
            "review_required_records": len(review_record_ids),
            "threshold_violations": thresh_count,
        },
        "summary_measures": {
            "data_completeness_pct": metrics.get("data_completeness_percentage"),
            "cell_completeness_pct": metrics.get("cell_completeness_percentage"),
            "sensor_lab_alignment_pct": align_pct,
            "sensor_lab_matched_count": matched_lab,
            "sensor_lab_total_count": total_lab,
            "threshold_exception_count": thresh_count,
            "threshold_exception_rate_pct": thresh_rate_pct,
            "valid_sensor_readings_in_scope": valid_sensor_count,
        },
        "alignment_breakdown": align_counts,
        "threshold_policy_note": (
            "Operational thresholds (e.g., pH 6.5-8.5, Turbidity <= 1.0 NTU/FNU, Chlorine 0.2-4.0 mg/L) "
            "are configurable non-statutory demonstration limits, kept distinct from physical domain bounds."
        ),
    }


def get_review_findings(
    db: Session,
    start_date: date | None = None,
    end_date: date | None = None,
    parameter: str | None = None,
    severity: str | None = None,
    category: str | None = None,
    search: str | None = None,
    sort_by: str = "timestamp",
    sort_dir: str = "desc",
    limit: int = 20,
    offset: int = 0,
) -> dict[str, Any]:
    start_dt, end_dt = _date_bounds(start_date, end_date)
    exceptions = _load_filtered_exceptions(db, start_dt, end_dt, parameter)
    non_matched = _load_filtered_non_matched_alignments(db, start_dt, end_dt, parameter)

    findings = [_exception_to_finding(e) for e in exceptions] + [
        _alignment_to_finding(a) for a in non_matched
    ]

    if severity and severity != "ALL":
        findings = [f for f in findings if f["severity"] == severity]
    if category and category != "ALL":
        findings = [f for f in findings if f["category"] == category]
    if search and search.strip():
        q = search.strip().lower()
        findings = [
            f
            for f in findings
            if q in f["finding_id"].lower()
            or q in f["title"].lower()
            or q in f["description"].lower()
            or q in f["parameter"].lower()
            or any(q in rid.lower() for rid in f["supporting_record_ids"])
        ]

    reverse = sort_dir.lower() != "asc"
    if sort_by == "severity":
        findings.sort(
            key=lambda f: (SEVERITY_RANK.get(f["severity"], 0), f["first_observed_at"] or ""),
            reverse=reverse,
        )
    elif sort_by == "parameter":
        findings.sort(key=lambda f: (f["parameter"], f["first_observed_at"] or ""), reverse=reverse)
    else:
        findings.sort(key=lambda f: f["first_observed_at"] or "", reverse=reverse)

    total = len(findings)
    page = findings[offset : offset + limit]
    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "items": page,
    }


def get_review_time_periods(
    db: Session,
    start_date: date | None = None,
    end_date: date | None = None,
    parameter: str | None = None,
    window_hours: int = 6,
) -> dict[str, Any]:
    start_dt, end_dt = _date_bounds(start_date, end_date)
    exceptions = _load_filtered_exceptions(db, start_dt, end_dt, parameter)
    periods = compute_time_periods(exceptions, window_hours=window_hours)
    return {
        "window_hours": window_hours,
        "total_periods": len(periods),
        "items": periods,
    }


def _serialize_model_row(row: Any) -> dict[str, Any] | None:
    if row is None:
        return None
    out: dict[str, Any] = {}
    for col in row.__table__.columns:
        val = getattr(row, col.name)
        if hasattr(val, "isoformat"):
            val = val.isoformat()
        out[col.name] = val
    return out


def _lookup_source_record(db: Session, source_dataset: str, record_id: str) -> dict[str, Any] | None:
    if source_dataset == "sensor_readings.csv":
        row = db.execute(select(RawSensorReading).where(RawSensorReading.reading_id == record_id)).scalar_one_or_none()
        return _serialize_model_row(row)
    if source_dataset == "lab_results.csv":
        row = db.execute(select(RawLabResult).where(RawLabResult.lab_id == record_id)).scalar_one_or_none()
        return _serialize_model_row(row)
    if source_dataset == "chemical_usage.csv":
        row = db.execute(select(RawChemicalUsage).where(RawChemicalUsage.usage_id == record_id)).scalar_one_or_none()
        return _serialize_model_row(row)
    if source_dataset == "equipment_alarms.csv":
        row = db.execute(select(RawEquipmentAlarm).where(RawEquipmentAlarm.alarm_id == record_id)).scalar_one_or_none()
        return _serialize_model_row(row)
    if source_dataset == "maintenance_logs.csv":
        row = db.execute(select(RawMaintenanceLog).where(RawMaintenanceLog.maintenance_id == record_id)).scalar_one_or_none()
        return _serialize_model_row(row)
    return None


def _build_alignment_context_from_record(
    al: SensorLabAlignment,
) -> dict[str, Any]:
    if al.match_status == "MATCHED":
        return {
            "link_type": "CONFIRMED_MATCH",
            "match_status": al.match_status,
            "lab_id": al.lab_id,
            "sample_id": al.sample_id,
            "matched_reading_id": al.matched_reading_id,
            "matched_sensor_id": al.matched_sensor_id,
            "lab_value": al.lab_value,
            "lab_unit": al.lab_unit,
            "sensor_value": al.sensor_value,
            "sensor_unit": al.sensor_unit,
            "time_diff_seconds": al.time_diff_seconds,
            "value_diff": al.value_diff,
            "window_minutes": al.window_minutes,
            "note": (
                f"Confirmed sensor–lab match within +/-{al.window_minutes} min "
                f"same-unit window ({al.lab_unit})."
            ),
        }
    return {
        "link_type": "NO_CONFIRMED_MATCH",
        "match_status": al.match_status,
        "lab_id": al.lab_id,
        "sample_id": al.sample_id,
        "matched_reading_id": al.matched_reading_id,
        "matched_sensor_id": al.matched_sensor_id,
        "lab_value": al.lab_value,
        "lab_unit": al.lab_unit,
        "sensor_value": al.sensor_value,
        "sensor_unit": al.sensor_unit,
        "time_diff_seconds": al.time_diff_seconds,
        "value_diff": al.value_diff,
        "window_minutes": al.window_minutes,
        "note": (
            f"Alignment status is {al.match_status} (not a confirmed match and not "
            f"a confirmed treatment failure)."
        ),
    }


def _find_nearby_lab_candidate(
    db: Session,
    exc: QualityException,
    source_record: dict[str, Any] | None,
    window_minutes: int = 60,
) -> dict[str, Any]:
    """Inspect nearby same-parameter, same-unit lab observations without calling them confirmed matches."""
    if exc.timestamp_utc is None or not source_record:
        return {
            "link_type": "NO_RELATED_OBSERVATION",
            "note": "No timestamp or canonical sensor record available for +/-60 min lab lookup.",
        }
    sensor_unit = source_record.get("normalized_unit")
    if not sensor_unit:
        return {
            "link_type": "NO_RELATED_OBSERVATION",
            "note": "Sensor reading has no valid normalized unit for same-unit +/-60 min lookup.",
        }

    exc_ts = exc.timestamp_utc
    if exc_ts.tzinfo is None:
        exc_ts = exc_ts.replace(tzinfo=timezone.utc)

    low_ts = exc_ts - timedelta(minutes=window_minutes)
    high_ts = exc_ts + timedelta(minutes=window_minutes)

    candidates = (
        db.execute(
            select(RawLabResult)
            .where(RawLabResult.parameter == exc.parameter)
            .where(RawLabResult.normalized_unit == sensor_unit)
            .where(RawLabResult.timestamp_utc >= low_ts)
            .where(RawLabResult.timestamp_utc <= high_ts)
            .where(RawLabResult.is_missing.is_(False))
            .where(RawLabResult.is_invalid.is_(False))
            .where(RawLabResult.unit_valid.is_(True))
        )
        .scalars()
        .all()
    )
    if not candidates:
        return {
            "link_type": "NO_RELATED_OBSERVATION",
            "note": (
                f"No confirmed alignment or same-unit ({sensor_unit}) laboratory observation "
                f"found within +/-{window_minutes} minutes."
            ),
        }

    def _diff_sec(cand: RawLabResult) -> float:
        cts = cand.timestamp_utc
        if cts is None:
            return float("inf")
        if cts.tzinfo is None:
            cts = cts.replace(tzinfo=timezone.utc)
        return abs((cts - exc_ts).total_seconds())

    best = min(candidates, key=_diff_sec)
    diff_sec = int(round(_diff_sec(best)))
    sensor_val = source_record.get("normalized_value")
    val_diff = (
        round(float(best.normalized_value) - float(sensor_val), 4)
        if best.normalized_value is not None and sensor_val is not None
        else None
    )
    return {
        "link_type": "NEARBY_UNMATCHED_CANDIDATE",
        "match_status": "UNMATCHED_CANDIDATE",
        "lab_id": best.lab_id,
        "sample_id": best.sample_id,
        "matched_reading_id": exc.record_id,
        "matched_sensor_id": source_record.get("sensor_id"),
        "lab_value": best.normalized_value,
        "lab_unit": best.normalized_unit,
        "sensor_value": sensor_val,
        "sensor_unit": sensor_unit,
        "time_diff_seconds": diff_sec,
        "value_diff": val_diff,
        "window_minutes": window_minutes,
        "note": (
            f"Nearby same-parameter, same-unit ({sensor_unit}) lab observation within "
            f"+/-{window_minutes} min ({diff_sec}s apart); NOT a confirmed SensorLabAlignment match."
        ),
    }


def get_finding_evidence(db: Session, finding_id: str) -> dict[str, Any] | None:
    if finding_id.startswith("FND-EXC-"):
        raw_id = finding_id.removeprefix("FND-EXC-")
        if not raw_id.isdigit():
            return None
        exc = db.get(QualityException, int(raw_id))
        if exc is None:
            return None
        finding = _exception_to_finding(exc)
        source_record = _lookup_source_record(db, exc.source_dataset, exc.record_id)
        alignment_record = None
        alignment_context: dict[str, Any] = {
            "link_type": "NO_RELATED_OBSERVATION",
            "note": "No sensor–lab alignment applies to this dataset.",
        }
        if exc.source_dataset == "lab_results.csv":
            al = (
                db.execute(
                    select(SensorLabAlignment).where(SensorLabAlignment.lab_id == exc.record_id)
                )
                .scalars()
                .first()
            )
            if al is not None:
                alignment_record = _serialize_model_row(al)
                alignment_context = _build_alignment_context_from_record(al)
        elif exc.source_dataset == "sensor_readings.csv":
            al = (
                db.execute(
                    select(SensorLabAlignment)
                    .where(SensorLabAlignment.matched_reading_id == exc.record_id)
                    .order_by(SensorLabAlignment.id.asc())
                )
                .scalars()
                .first()
            )
            if al is not None:
                alignment_record = _serialize_model_row(al)
                alignment_context = _build_alignment_context_from_record(al)
            else:
                alignment_context = _find_nearby_lab_candidate(db, exc, source_record)

        return {
            "finding": finding,
            "exception_record": _serialize_model_row(exc),
            "alignment_record": alignment_record,
            "alignment_context": alignment_context,
            "source_record": source_record,
            "explanation": (
                f"Record {exc.record_id} from {exc.source_dataset} was flagged under "
                f"{exc.exception_category} ({exc.exception_type}): {exc.reason}."
            ),
        }

    if finding_id.startswith("FND-ALIGN-"):
        lab_id = finding_id.removeprefix("FND-ALIGN-")
        al = (
            db.execute(select(SensorLabAlignment).where(SensorLabAlignment.lab_id == lab_id))
            .scalars()
            .first()
        )
        if al is None:
            return None
        finding = _alignment_to_finding(al)
        source_record = _lookup_source_record(db, "lab_results.csv", al.lab_id)
        return {
            "finding": finding,
            "exception_record": None,
            "alignment_record": _serialize_model_row(al),
            "alignment_context": _build_alignment_context_from_record(al),
            "source_record": source_record,
            "explanation": (
                f"Laboratory result {al.lab_id} (sample {al.sample_id}, {al.parameter} in {al.lab_unit or 'N/A'}) "
                f"received alignment status {al.match_status} for the +/-{al.window_minutes}-minute same-unit window. "
                f"This is an observation-pairing status, not a confirmed treatment failure."
            ),
        }

    return None


def get_review_summary(
    db: Session,
    start_date: date | None = None,
    end_date: date | None = None,
    parameter: str | None = None,
) -> dict[str, Any]:
    overview = get_review_overview(db, start_date=start_date, end_date=end_date, parameter=parameter)
    counts = overview["review_counts"]
    measures = overview["summary_measures"]

    if counts["total_findings"] == 0 and measures["valid_sensor_readings_in_scope"] == 0:
        return {
            "overview": overview,
            "interpretation": (
                "No persisted records or review findings match the selected scope. "
                "Data is insufficient to draw operational conclusions; run the ingestion pipeline or widen filters."
            ),
            "observations": [],
            "possible_explanations": [],
            "data_limitations": [
                "No records were found for the active date range or parameter filter."
            ],
        }

    observations = [
        f"{counts['total_findings']:,} total review findings ({counts['high_priority_findings']:,} high-priority) "
        f"identified across {counts['affected_time_periods']:,} time period(s), including "
        f"{counts['repeated_violation_periods']:,} repeated-exception period(s).",
        f"Demonstration threshold exceptions totaled {counts['threshold_violations']:,} "
        f"({measures['threshold_exception_rate_pct']}% of {measures['valid_sensor_readings_in_scope']:,} valid readings in scope).",
        f"Sensor-to-lab alignment matched {measures['sensor_lab_matched_count']:,} of "
        f"{measures['sensor_lab_total_count']:,} lab records ({measures['sensor_lab_alignment_pct']}%).",
    ]

    possible_explanations = [
        "Repeated demonstration threshold breaches in concentrated time windows may reflect transient raw-water turbidity/pH fluctuations or analyzer drift requiring calibration checks.",
        "Unit-mismatched sensor-lab records (e.g., NTU vs FNU) indicate differing optical measurement methods rather than confirmed water-quality failures.",
    ]

    data_limitations = [
        "Operational thresholds are configurable demonstration limits for WTP-01, not statutory regulatory standards.",
        "Co-occurring sensor/lab anomalies and equipment alarms indicate temporal correlation only and do not establish root-cause causation without physical inspection.",
        "Missing and physically invalid observations remain NULL and are excluded from parametric averages.",
    ]

    interpretation = (
        f"Within the selected scope ({overview['active_parameter_filter']}), {counts['threshold_violations']:,} "
        f"demonstration threshold exceptions ({measures['threshold_exception_rate_pct']}% of valid readings) and "
        f"{counts['sensor_lab_unmatched_observations']:,} non-matched sensor-lab observations require operator review "
        f"across {counts['affected_time_periods']:,} time window(s). Primary-value completeness is "
        f"{measures['data_completeness_pct']}% and sensor-lab alignment is {measures['sensor_lab_alignment_pct']}%. "
        f"Unmatched or unit-mismatched lab samples should be investigated for instrument/unit configuration rather than "
        f"assumed to represent treatment failure."
    )

    return {
        "overview": overview,
        "interpretation": interpretation,
        "observations": observations,
        "possible_explanations": possible_explanations,
        "data_limitations": data_limitations,
    }
