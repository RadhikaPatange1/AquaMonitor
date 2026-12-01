"""Process sensor and laboratory observation alignment."""
from __future__ import annotations

from typing import Any

DEFAULT_WINDOW_MINUTES = 60


def align_sensor_and_lab(
    sensor_rows: list[dict[str, Any]],
    lab_rows: list[dict[str, Any]],
    window_minutes: int = DEFAULT_WINDOW_MINUTES,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """
    Align laboratory results with valid process sensor readings using:
    1. Explicit unmatched sample_id detection (SMP-UNMATCHED-*).
    2. Exact parameter + normalized_unit match within +/- window_minutes.
       (NTU and FNU are never cross-matched.)
    """
    window_seconds = window_minutes * 60

    valid_sensors_by_param: dict[str, list[dict[str, Any]]] = {}
    for s in sensor_rows:
        if (
            s["timestamp_utc"] is not None
            and s["normalized_value"] is not None
            and not s["is_invalid"]
            and s["unit_valid"]
        ):
            valid_sensors_by_param.setdefault(s["parameter"], []).append(s)

    alignments: list[dict[str, Any]] = []
    counts = {
        "MATCHED": 0,
        "UNMATCHED_SAMPLE": 0,
        "NO_WINDOW_MATCH": 0,
        "UNIT_MISMATCH": 0,
        "SKIPPED_INVALID_LAB": 0,
    }

    for lab in lab_rows:
        lab_id = lab["lab_id"]
        sample_id = lab["sample_id"]
        param = lab["parameter"]
        lab_ts = lab["timestamp_utc"]
        lab_val = lab["normalized_value"]
        lab_unit = lab["normalized_unit"]

        if lab.get("is_unmatched_sample"):
            counts["UNMATCHED_SAMPLE"] += 1
            alignments.append(
                _row(lab, None, None, None, "UNMATCHED_SAMPLE", window_minutes)
            )
            continue

        if lab_ts is None or lab_val is None or lab["is_invalid"] or not lab["unit_valid"]:
            counts["SKIPPED_INVALID_LAB"] += 1
            alignments.append(
                _row(lab, None, None, None, "SKIPPED_INVALID_LAB", window_minutes)
            )
            continue

        candidates = valid_sensors_by_param.get(param, [])
        same_unit_best: tuple[float, dict[str, Any]] | None = None
        diff_unit_in_window = False

        for s in candidates:
            diff_sec = abs((lab_ts - s["timestamp_utc"]).total_seconds())
            if diff_sec <= window_seconds:
                if s["normalized_unit"] == lab_unit:
                    if same_unit_best is None or diff_sec < same_unit_best[0]:
                        same_unit_best = (diff_sec, s)
                else:
                    diff_unit_in_window = True

        if same_unit_best is not None:
            diff_sec, best_sensor = same_unit_best
            val_diff = round(float(lab_val) - float(best_sensor["normalized_value"]), 4)
            counts["MATCHED"] += 1
            alignments.append(
                _row(
                    lab,
                    best_sensor,
                    int(round(diff_sec)),
                    val_diff,
                    "MATCHED",
                    window_minutes,
                )
            )
        elif diff_unit_in_window:
            counts["UNIT_MISMATCH"] += 1
            alignments.append(
                _row(lab, None, None, None, "UNIT_MISMATCH", window_minutes)
            )
        else:
            counts["NO_WINDOW_MATCH"] += 1
            alignments.append(
                _row(lab, None, None, None, "NO_WINDOW_MATCH", window_minutes)
            )

    total_lab = len(lab_rows)
    match_pct = round((counts["MATCHED"] / total_lab) * 100, 2) if total_lab else 0.0
    summary = {
        "total_lab_records": total_lab,
        "window_minutes": window_minutes,
        "match_percentage": match_pct,
        **counts,
    }
    return alignments, summary


def _row(
    lab: dict[str, Any],
    sensor: dict[str, Any] | None,
    time_diff_seconds: int | None,
    value_diff: float | None,
    match_status: str,
    window_minutes: int,
) -> dict[str, Any]:
    return {
        "lab_id": lab["lab_id"],
        "sample_id": lab["sample_id"],
        "parameter": lab["parameter"],
        "lab_timestamp_utc": lab["timestamp_utc"],
        "lab_value": lab["normalized_value"],
        "lab_unit": lab["normalized_unit"],
        "matched_reading_id": sensor["reading_id"] if sensor else None,
        "matched_sensor_id": sensor["sensor_id"] if sensor else None,
        "sensor_timestamp_utc": sensor["timestamp_utc"] if sensor else None,
        "sensor_value": sensor["normalized_value"] if sensor else None,
        "sensor_unit": sensor["normalized_unit"] if sensor else None,
        "time_diff_seconds": time_diff_seconds,
        "value_diff": value_diff,
        "match_status": match_status,
        "window_minutes": window_minutes,
    }
