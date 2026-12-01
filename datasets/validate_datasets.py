"""
AquaMonitor Phase 01 - Synthetic Dataset Validation Script
Verifies schema, counts, data types, missing values, duplicates, invalid measurements,
timestamp parsing, unit distributions, identifier consistency, and referential links.
Outputs JSON + Markdown reports under datasets/reports/.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

BASE_DIR = Path(__file__).resolve().parent
RAW_DIR = BASE_DIR / "raw"
REPORTS_DIR = BASE_DIR / "reports"

EXPECTED_SCHEMAS: dict[str, dict[str, Any]] = {
    "sensor_readings.csv": {
        "expected_rows": 10_000,
        "columns": ["reading_id", "sensor_id", "timestamp", "parameter", "value", "unit"],
        "id_col": "reading_id",
    },
    "lab_results.csv": {
        "expected_rows": 1_000,
        "columns": ["lab_id", "sample_id", "timestamp", "parameter", "value", "unit"],
        "id_col": "lab_id",
    },
    "chemical_usage.csv": {
        "expected_rows": 500,
        "columns": ["usage_id", "chemical_name", "quantity", "unit", "timestamp"],
        "id_col": "usage_id",
    },
    "equipment_alarms.csv": {
        "expected_rows": 200,
        "columns": ["alarm_id", "equipment_id", "alarm_type", "severity", "timestamp"],
        "id_col": "alarm_id",
    },
    "maintenance_logs.csv": {
        "expected_rows": 100,
        "columns": ["maintenance_id", "equipment_id", "activity", "timestamp", "status"],
        "id_col": "maintenance_id",
    },
}


def count_invalid_measurements(df: pd.DataFrame, dataset_name: str) -> dict[str, int]:
    """Detect physically invalid measurements without altering raw data."""
    invalid_counts: dict[str, int] = {}
    if dataset_name in ("sensor_readings.csv", "lab_results.csv"):
        vals = pd.to_numeric(df["value"], errors="coerce")
        ph_mask = (df["parameter"] == "pH") & ((vals < 0) | (vals > 14))
        turb_mask = (df["parameter"] == "Turbidity") & (vals < 0)
        cl_mask = (df["parameter"] == "Chlorine residual") & (vals < 0)
        flow_mask = (df["parameter"] == "Flow rate") & (vals < 0)
        temp_mask = (df["parameter"] == "Temperature") & (vals < -50)
        invalid_counts = {
            "ph_out_of_0_14": int(ph_mask.sum()),
            "negative_turbidity": int(turb_mask.sum()),
            "negative_chlorine": int(cl_mask.sum()),
            "negative_flow_rate": int(flow_mask.sum()),
            "implausible_temperature": int(temp_mask.sum()),
            "total_invalid": int(
                (ph_mask | turb_mask | cl_mask | flow_mask | temp_mask).sum()
            ),
        }
    elif dataset_name == "chemical_usage.csv":
        qty = pd.to_numeric(df["quantity"], errors="coerce")
        invalid_counts = {
            "negative_quantity": int((qty < 0).sum()),
            "total_invalid": int((qty < 0).sum()),
        }
    return invalid_counts


def classify_timestamp_formats(series: pd.Series) -> dict[str, Any]:
    """Check timestamp parseability and classify observed format patterns."""
    s = series.astype(str)
    iso_z = int(s.str.match(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$").sum())
    space_dt = int(s.str.match(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$").sum())
    us_ampm = int(s.str.match(r"^\d{2}/\d{2}/\d{4} \d{2}:\d{2} [AP]M$").sum())
    eu_dmy = int(s.str.match(r"^\d{2}-\d{2}-\d{4} \d{2}:\d{2}$").sum())

    parsed = pd.to_datetime(series, format="mixed", errors="coerce", dayfirst=False)
    unparseable = int(parsed.isna().sum())
    return {
        "formats_detected": {
            "iso_8601_utc": iso_z,
            "space_datetime": space_dt,
            "us_slash_12h": us_ampm,
            "day_first_dash": eu_dmy,
        },
        "unparseable_count": unparseable,
    }


def validate_all() -> dict[str, Any]:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    report: dict[str, Any] = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "datasets": {},
        "referential_checks": {},
        "overall_status": "PASS",
    }

    loaded: dict[str, pd.DataFrame] = {}

    for filename, spec in EXPECTED_SCHEMAS.items():
        path = RAW_DIR / filename
        if not path.exists():
            report["datasets"][filename] = {"error": f"Missing file: {path}"}
            report["overall_status"] = "FAIL"
            continue

        df = pd.read_csv(path)
        loaded[filename] = df

        actual_cols = list(df.columns)
        cols_match = actual_cols == spec["columns"]
        row_count = int(len(df))
        count_match = row_count == spec["expected_rows"]

        if not cols_match or not count_match:
            report["overall_status"] = "FAIL"

        missing_by_col = {col: int(df[col].isna().sum()) for col in df.columns}
        exact_dups = int(df.duplicated().sum())
        id_dups = int(df[spec["id_col"]].duplicated().sum())

        ds_info: dict[str, Any] = {
            "record_count": row_count,
            "expected_record_count": spec["expected_rows"],
            "record_count_match": count_match,
            "columns_match": cols_match,
            "columns": actual_cols,
            "dtypes": {col: str(dtype) for col, dtype in df.dtypes.items()},
            "missing_values": missing_by_col,
            "total_missing_cells": sum(missing_by_col.values()),
            "exact_duplicate_rows": exact_dups,
            "duplicate_ids": id_dups,
            "timestamp_analysis": classify_timestamp_formats(df["timestamp"]),
        }

        if "unit" in df.columns:
            ds_info["unit_distribution"] = {
                str(k): int(v) for k, v in df["unit"].value_counts(dropna=False).items()
            }

        invalid_info = count_invalid_measurements(df, filename)
        if invalid_info:
            ds_info["invalid_measurements"] = invalid_info

        if filename == "sensor_readings.csv":
            ds_info["unique_sensors"] = int(df["sensor_id"].nunique())
            ds_info["parameter_distribution"] = {
                str(k): int(v) for k, v in df["parameter"].value_counts().items()
            }
        elif filename == "lab_results.csv":
            unmatched = int(df["sample_id"].astype(str).str.contains("UNMATCHED").sum())
            ds_info["unmatched_sample_count"] = unmatched

        report["datasets"][filename] = ds_info

    # Referential checks
    if "equipment_alarms.csv" in loaded and "maintenance_logs.csv" in loaded:
        alarm_eq = set(loaded["equipment_alarms.csv"]["equipment_id"].dropna().unique())
        maint_eq = set(loaded["maintenance_logs.csv"]["equipment_id"].dropna().unique())
        orphan_maint_eq = sorted(maint_eq - alarm_eq)
        report["referential_checks"]["alarm_to_maintenance_equipment"] = {
            "alarm_equipment_count": len(alarm_eq),
            "maintenance_equipment_count": len(maint_eq),
            "maintenance_equipment_without_alarms": orphan_maint_eq,
            "all_maintenance_equipment_present_in_alarms": len(orphan_maint_eq) == 0,
        }

    json_path = REPORTS_DIR / "validation_report.json"
    json_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    # Generate Markdown Summary
    lines = [
        "# AquaMonitor Phase 01 — Dataset Validation Summary",
        "",
        f"- **Generated At**: `{report['generated_at']}`",
        f"- **Overall Schema & Count Status**: **{report['overall_status']}**",
        "",
        "## Dataset Overview",
        "",
        "| Dataset | Records | Expected | Columns OK | Missing Cells | Exact Duplicates | Invalid Measurements | Unparseable Timestamps |",
        "|---|---:|---:|:---:|---:|---:|---:|---:|",
    ]

    for fname, info in report["datasets"].items():
        if "error" in info:
            lines.append(f"| `{fname}` | - | - | FAIL | - | - | - | - |")
            continue
        inv_total = info.get("invalid_measurements", {}).get("total_invalid", 0)
        unparseable = info["timestamp_analysis"]["unparseable_count"]
        lines.append(
            f"| `{fname}` | {info['record_count']:,} | {info['expected_record_count']:,} | "
            f"{'PASS' if info['columns_match'] else 'FAIL'} | {info['total_missing_cells']} | "
            f"{info['exact_duplicate_rows']} | {inv_total} | {unparseable} |"
        )

    lines.extend(["", "## Unit Distributions & Quality Notes", ""])
    for fname, info in report["datasets"].items():
        if "unit_distribution" in info:
            units_str = ", ".join(f"`{k}`: {v}" for k, v in info["unit_distribution"].items())
            lines.append(f"- **`{fname}` units**: {units_str}")
        if "unmatched_sample_count" in info:
            lines.append(
                f"- **`{fname}` unmatched lab samples**: {info['unmatched_sample_count']}"
            )

    ref = report["referential_checks"].get("alarm_to_maintenance_equipment")
    if ref:
        lines.extend(
            [
                "",
                "## Referential Relationship Check",
                "",
                f"- Equipment IDs in alarms: `{ref['alarm_equipment_count']}`",
                f"- Equipment IDs in maintenance logs: `{ref['maintenance_equipment_count']}`",
                f"- All maintenance equipment IDs present in alarms: `{ref['all_maintenance_equipment_present_in_alarms']}`",
            ]
        )

    md_path = REPORTS_DIR / "validation_summary.md"
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Validation complete: {report['overall_status']}")
    print(f"Reports written to {json_path} and {md_path}")
    return report


if __name__ == "__main__":
    validate_all()
