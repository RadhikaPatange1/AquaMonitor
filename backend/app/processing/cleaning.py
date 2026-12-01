"""Data cleaning, duplicate detection, and exception extraction."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

import pandas as pd

from app.processing.thresholds import check_operational_threshold, is_physically_valid
from app.processing.timestamps import parse_timestamp_utc
from app.processing.units import normalize_measurement


@dataclass
class CleanedDatasetResult:
    dataset_name: str
    total_rows_read: int
    canonical_rows: list[dict[str, Any]] = field(default_factory=list)
    exceptions: list[dict[str, Any]] = field(default_factory=list)
    stats: dict[str, Any] = field(default_factory=dict)


def _safe_float(val: object) -> float | None:
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return None
    try:
        num = float(val)
        return None if pd.isna(num) else num
    except (TypeError, ValueError):
        return None


def _safe_str(val: object) -> str | None:
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return None
    text = str(val).strip()
    return text if text else None


def clean_measurement_dataset(
    df: pd.DataFrame,
    dataset_name: str,
    id_col: str,
    is_lab: bool = False,
) -> CleanedDatasetResult:
    """Clean sensor_readings.csv or lab_results.csv while preserving raw values."""
    total_rows = int(len(df))
    exact_dups = int(df.duplicated().sum())
    id_counts = df[id_col].value_counts().to_dict()

    deduped = df.drop_duplicates(subset=[id_col], keep="first").copy()

    missing_count = 0
    invalid_count = 0
    unit_failures = 0
    threshold_violations = 0
    unmatched_samples = 0
    unparseable_ts = 0
    ts_formats: dict[str, int] = {}

    canonical_rows: list[dict[str, Any]] = []
    exceptions: list[dict[str, Any]] = []

    for _, row in deduped.iterrows():
        rec_id = str(row[id_col]).strip()
        dup_total = int(id_counts.get(rec_id, 1))
        is_dup = dup_total > 1

        raw_ts = _safe_str(row.get("timestamp"))
        ts_utc, ts_fmt = parse_timestamp_utc(raw_ts)
        ts_formats[ts_fmt] = ts_formats.get(ts_fmt, 0) + 1
        if ts_utc is None:
            unparseable_ts += 1

        param = str(row.get("parameter", "")).strip()
        raw_val = _safe_float(row.get("value"))
        raw_unit = _safe_str(row.get("unit"))
        is_missing = raw_val is None
        if is_missing:
            missing_count += 1

        norm = normalize_measurement(param, raw_val, raw_unit)
        if not norm.valid:
            unit_failures += 1

        phys_valid = is_physically_valid(param, norm.normalized_value)
        if not phys_valid:
            invalid_count += 1

        thresh = check_operational_threshold(param, norm.normalized_value) if norm.valid else None
        if thresh is not None:
            threshold_violations += 1

        sample_id = _safe_str(row.get("sample_id")) if is_lab else None
        is_unmatched = bool(is_lab and sample_id and "UNMATCHED" in sample_id.upper())
        if is_unmatched:
            unmatched_samples += 1

        flags: list[str] = []
        if is_missing:
            flags.append("MISSING_VALUE")
        if is_dup:
            flags.append("DUPLICATE_RECORD")
        if not phys_valid:
            flags.append("INVALID_MEASUREMENT")
        if not norm.valid:
            flags.append("UNKNOWN_UNIT")
        if is_unmatched:
            flags.append("UNMATCHED_SAMPLE")
        if thresh is not None:
            flags.append("THRESHOLD_VIOLATION")

        quality_flag = ",".join(flags) if flags else "CLEAN"

        base_row: dict[str, Any] = {
            id_col: rec_id,
            "raw_timestamp": raw_ts or "",
            "timestamp_utc": ts_utc,
            "parameter": param,
            "raw_value": raw_val,
            "raw_unit": raw_unit,
            "normalized_value": norm.normalized_value if phys_valid else None,
            "normalized_unit": norm.normalized_unit,
            "is_missing": is_missing,
            "is_duplicate": is_dup,
            "duplicate_count": dup_total,
            "is_invalid": not phys_valid,
            "unit_valid": norm.valid,
            "quality_flag": quality_flag,
        }
        if is_lab:
            base_row["sample_id"] = sample_id or ""
            base_row["is_unmatched_sample"] = is_unmatched
        else:
            base_row["sensor_id"] = str(row.get("sensor_id", "")).strip()

        canonical_rows.append(base_row)

        # Record structured exceptions
        if is_missing:
            exceptions.append(
                _build_exception(
                    dataset_name, rec_id, param, None, raw_unit, None, ts_utc,
                    "DATA_QUALITY", "MISSING_VALUE", "Measurement value is missing (preserved as NULL)",
                )
            )
        if is_dup:
            exceptions.append(
                _build_exception(
                    dataset_name, rec_id, param, raw_val, raw_unit, None, ts_utc,
                    "DATA_QUALITY", "DUPLICATE_RECORD", f"Appears {dup_total} times in raw CSV",
                )
            )
        if not phys_valid:
            exceptions.append(
                _build_exception(
                    dataset_name, rec_id, param, raw_val, raw_unit, "Physical bounds", ts_utc,
                    "DATA_QUALITY", "INVALID_MEASUREMENT", "Outside physical domain bounds",
                )
            )
        if not norm.valid:
            exceptions.append(
                _build_exception(
                    dataset_name, rec_id, param, raw_val, raw_unit, None, ts_utc,
                    "DATA_QUALITY", "UNKNOWN_UNIT", norm.reason or "Unsupported unit",
                )
            )
        if is_unmatched:
            exceptions.append(
                _build_exception(
                    dataset_name, rec_id, param, raw_val, raw_unit, None, ts_utc,
                    "DATA_QUALITY", "UNMATCHED_SAMPLE", f"Unmatched laboratory sample_id {sample_id}",
                )
            )
        if thresh is not None:
            exceptions.append(
                _build_exception(
                    dataset_name, rec_id, param, norm.normalized_value, norm.normalized_unit,
                    thresh.label, ts_utc, "PROCESS_THRESHOLD", "THRESHOLD_VIOLATION",
                    f"Value {norm.normalized_value} {norm.normalized_unit} outside {thresh.low}–{thresh.high}",
                )
            )

    return CleanedDatasetResult(
        dataset_name=dataset_name,
        total_rows_read=total_rows,
        canonical_rows=canonical_rows,
        exceptions=exceptions,
        stats={
            "total_rows_read": total_rows,
            "canonical_rows": len(canonical_rows),
            "exact_duplicates_removed_from_canonical": exact_dups,
            "missing_values": missing_count,
            "invalid_measurements": invalid_count,
            "unit_failures": unit_failures,
            "threshold_violations": threshold_violations,
            "unmatched_samples": unmatched_samples,
            "unparseable_timestamps": unparseable_ts,
            "timestamp_formats": ts_formats,
        },
    )


def clean_chemical_usage(df: pd.DataFrame) -> CleanedDatasetResult:
    """Clean chemical_usage.csv."""
    total_rows = int(len(df))
    exact_dups = int(df.duplicated().sum())
    id_counts = df["usage_id"].value_counts().to_dict()
    deduped = df.drop_duplicates(subset=["usage_id"], keep="first").copy()

    missing_count = 0
    invalid_count = 0
    unit_failures = 0
    canonical_rows: list[dict[str, Any]] = []
    exceptions: list[dict[str, Any]] = []

    for _, row in deduped.iterrows():
        rec_id = str(row["usage_id"]).strip()
        dup_total = int(id_counts.get(rec_id, 1))
        is_dup = dup_total > 1
        chem_name = str(row.get("chemical_name", "")).strip()
        raw_qty = _safe_float(row.get("quantity"))
        raw_unit = _safe_str(row.get("unit"))
        raw_ts = _safe_str(row.get("timestamp"))
        ts_utc, _ = parse_timestamp_utc(raw_ts)

        is_missing = raw_qty is None
        if is_missing:
            missing_count += 1

        norm = normalize_measurement("Chemical usage", raw_qty, raw_unit)
        if not norm.valid:
            unit_failures += 1

        phys_valid = is_physically_valid("Chemical usage", norm.normalized_value)
        if not phys_valid:
            invalid_count += 1

        flags: list[str] = []
        if is_missing:
            flags.append("MISSING_VALUE")
        if is_dup:
            flags.append("DUPLICATE_RECORD")
        if not phys_valid:
            flags.append("INVALID_MEASUREMENT")
        if not norm.valid:
            flags.append("UNKNOWN_UNIT")

        canonical_rows.append(
            {
                "usage_id": rec_id,
                "chemical_name": chem_name,
                "raw_quantity": raw_qty,
                "raw_unit": raw_unit,
                "normalized_quantity": norm.normalized_value if phys_valid else None,
                "normalized_unit": norm.normalized_unit,
                "raw_timestamp": raw_ts or "",
                "timestamp_utc": ts_utc,
                "is_missing": is_missing,
                "is_duplicate": is_dup,
                "duplicate_count": dup_total,
                "is_invalid": not phys_valid,
                "unit_valid": norm.valid,
                "quality_flag": ",".join(flags) if flags else "CLEAN",
            }
        )

        if is_missing:
            exceptions.append(
                _build_exception(
                    "chemical_usage.csv", rec_id, chem_name, None, raw_unit, None, ts_utc,
                    "DATA_QUALITY", "MISSING_VALUE", "Chemical quantity is missing",
                )
            )
        if is_dup:
            exceptions.append(
                _build_exception(
                    "chemical_usage.csv", rec_id, chem_name, raw_qty, raw_unit, None, ts_utc,
                    "DATA_QUALITY", "DUPLICATE_RECORD", f"Appears {dup_total} times in raw CSV",
                )
            )
        if not phys_valid:
            exceptions.append(
                _build_exception(
                    "chemical_usage.csv", rec_id, chem_name, raw_qty, raw_unit, ">= 0", ts_utc,
                    "DATA_QUALITY", "INVALID_MEASUREMENT", "Negative chemical quantity",
                )
            )

    return CleanedDatasetResult(
        dataset_name="chemical_usage.csv",
        total_rows_read=total_rows,
        canonical_rows=canonical_rows,
        exceptions=exceptions,
        stats={
            "total_rows_read": total_rows,
            "canonical_rows": len(canonical_rows),
            "exact_duplicates_removed_from_canonical": exact_dups,
            "missing_values": missing_count,
            "invalid_measurements": invalid_count,
            "unit_failures": unit_failures,
        },
    )


def clean_operational_events(
    df: pd.DataFrame, dataset_name: str, id_col: str
) -> CleanedDatasetResult:
    """Clean equipment_alarms.csv or maintenance_logs.csv."""
    total_rows = int(len(df))
    exact_dups = int(df.duplicated().sum())
    id_counts = df[id_col].value_counts().to_dict()
    deduped = df.drop_duplicates(subset=[id_col], keep="first").copy()

    missing_count = 0
    canonical_rows: list[dict[str, Any]] = []
    exceptions: list[dict[str, Any]] = []

    for _, row in deduped.iterrows():
        rec_id = str(row[id_col]).strip()
        dup_total = int(id_counts.get(rec_id, 1))
        is_dup = dup_total > 1
        raw_ts = _safe_str(row.get("timestamp"))
        ts_utc, _ = parse_timestamp_utc(raw_ts)

        flags: list[str] = []
        if is_dup:
            flags.append("DUPLICATE_RECORD")
            exceptions.append(
                _build_exception(
                    dataset_name, rec_id, str(row.get("equipment_id", "")), None, None, None,
                    ts_utc, "DATA_QUALITY", "DUPLICATE_RECORD", f"Appears {dup_total} times in raw CSV",
                )
            )

        if dataset_name == "equipment_alarms.csv":
            canonical_rows.append(
                {
                    "alarm_id": rec_id,
                    "equipment_id": str(row.get("equipment_id", "")).strip(),
                    "alarm_type": str(row.get("alarm_type", "")).strip(),
                    "severity": str(row.get("severity", "")).strip(),
                    "raw_timestamp": raw_ts or "",
                    "timestamp_utc": ts_utc,
                    "is_duplicate": is_dup,
                    "duplicate_count": dup_total,
                    "quality_flag": ",".join(flags) if flags else "CLEAN",
                }
            )
        else:
            status_val = _safe_str(row.get("status"))
            is_missing = status_val is None
            if is_missing:
                missing_count += 1
                flags.append("MISSING_VALUE")
                exceptions.append(
                    _build_exception(
                        dataset_name, rec_id, str(row.get("equipment_id", "")), None, None, None,
                        ts_utc, "DATA_QUALITY", "MISSING_VALUE", "Maintenance status is missing",
                    )
                )
            canonical_rows.append(
                {
                    "maintenance_id": rec_id,
                    "equipment_id": str(row.get("equipment_id", "")).strip(),
                    "activity": str(row.get("activity", "")).strip(),
                    "raw_timestamp": raw_ts or "",
                    "timestamp_utc": ts_utc,
                    "status": status_val,
                    "is_missing": is_missing,
                    "is_duplicate": is_dup,
                    "duplicate_count": dup_total,
                    "quality_flag": ",".join(flags) if flags else "CLEAN",
                }
            )

    return CleanedDatasetResult(
        dataset_name=dataset_name,
        total_rows_read=total_rows,
        canonical_rows=canonical_rows,
        exceptions=exceptions,
        stats={
            "total_rows_read": total_rows,
            "canonical_rows": len(canonical_rows),
            "exact_duplicates_removed_from_canonical": exact_dups,
            "missing_values": missing_count,
        },
    )


def _build_exception(
    source_dataset: str,
    record_id: str,
    parameter: str,
    observed_value: float | None,
    unit: str | None,
    applicable_threshold: str | None,
    timestamp_utc: datetime | None,
    exception_category: str,
    exception_type: str,
    reason: str,
) -> dict[str, Any]:
    return {
        "exception_key": f"{source_dataset}:{record_id}:{exception_type}",
        "source_dataset": source_dataset,
        "record_id": record_id,
        "parameter": parameter,
        "observed_value": observed_value,
        "unit": unit,
        "applicable_threshold": applicable_threshold,
        "timestamp_utc": timestamp_utc,
        "exception_category": exception_category,
        "exception_type": exception_type,
        "reason": reason,
        "review_status": "OPEN",
    }
