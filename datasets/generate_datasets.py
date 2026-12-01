"""
AquaMonitor Phase 01 - Synthetic Dataset Generator
Facility: AquaMonitor Central Water Treatment Plant (WTP-01)
Random Seed: 42 (fixed for full reproducibility)
"""
from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 42
RAW_DIR = Path(__file__).resolve().parent / "raw"

FACILITY_START = datetime(2026, 9, 1, 0, 0, 0, tzinfo=timezone.utc)
FACILITY_DAYS = 30

SENSORS = [
    ("SENS-PH-01", "pH"),
    ("SENS-PH-02", "pH"),
    ("SENS-TURB-01", "Turbidity"),
    ("SENS-TURB-02", "Turbidity"),
    ("SENS-CL-01", "Chlorine residual"),
    ("SENS-CL-02", "Chlorine residual"),
    ("SENS-TEMP-01", "Temperature"),
    ("SENS-TEMP-02", "Temperature"),
    ("SENS-FLOW-01", "Flow rate"),
    ("SENS-FLOW-02", "Flow rate"),
]

EQUIPMENT_IDS = [
    "PUMP-RAW-01",
    "PUMP-RAW-02",
    "MIXER-COAG-01",
    "FILTER-BED-01",
    "FILTER-BED-02",
    "DOSER-CL-01",
    "DOSER-ALUM-01",
    "TURB-ANALYZER-01",
]


def format_timestamp_inconsistent(dt: datetime, rng: np.random.Generator) -> str:
    """Deliberately emit inconsistent timestamp formats across records."""
    choice = rng.random()
    if choice < 0.65:
        return dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    if choice < 0.80:
        return dt.strftime("%Y-%m-%d %H:%M:%S")
    if choice < 0.92:
        return dt.strftime("%m/%d/%Y %I:%M %p")
    return dt.strftime("%d-%m-%Y %H:%M")


def generate_sensor_readings(rng: np.random.Generator) -> pd.DataFrame:
    """Generate 10,000 sensor readings with deliberate data quality scenarios."""
    target_total = 10_000
    duplicate_count = 50
    base_count = target_total - duplicate_count

    records = []
    for i in range(base_count):
        sensor_id, param = SENSORS[i % len(SENSORS)]
        ts = FACILITY_START + timedelta(
            seconds=int(rng.integers(0, FACILITY_DAYS * 86400))
        )

        if param == "pH":
            unit = "pH"
            val = float(np.round(rng.normal(7.25, 0.35), 2))
        elif param == "Turbidity":
            unit = "NTU" if rng.random() < 0.75 else "FNU"
            val = float(np.round(rng.lognormal(mean=-0.6, sigma=0.45), 3))
        elif param == "Chlorine residual":
            unit = "mg/L"
            val = float(np.round(rng.normal(1.15, 0.35), 2))
        elif param == "Temperature":
            if rng.random() < 0.82:
                unit = "C"
                val = float(np.round(rng.normal(21.5, 2.2), 2))
            else:
                unit = "F"
                val = float(np.round(rng.normal(70.7, 4.0), 2))
        else:  # Flow rate
            if rng.random() < 0.80:
                unit = "m3/h"
                val = float(np.round(rng.normal(1875.0, 180.0), 2))
            else:
                unit = "L/s"
                val = float(np.round(rng.normal(520.8, 50.0), 2))

        # Threshold violations (~3%)
        if rng.random() < 0.03:
            if param == "pH":
                val = float(np.round(rng.choice([5.8, 9.1]), 2))
            elif param == "Turbidity":
                val = float(np.round(rng.uniform(1.5, 4.8), 3))
            elif param == "Chlorine residual":
                val = float(np.round(rng.choice([0.08, 4.45]), 2))

        # Invalid physical measurements (~1%)
        if rng.random() < 0.01:
            if param == "pH":
                val = float(np.round(rng.choice([-0.5, 15.6]), 2))
            elif param in ("Turbidity", "Chlorine residual", "Flow rate"):
                val = float(np.round(-abs(val) - 1.0, 2))
            elif param == "Temperature":
                val = -99.9

        # Missing values (~2.5%)
        if rng.random() < 0.025:
            val = np.nan

        records.append(
            {
                "reading_id": f"RD-{i + 1:06d}",
                "sensor_id": sensor_id,
                "timestamp": format_timestamp_inconsistent(ts, rng),
                "parameter": param,
                "value": val,
                "unit": unit,
            }
        )

    df = pd.DataFrame(records)
    dup_indices = rng.choice(len(df), size=duplicate_count, replace=False)
    df_dups = df.iloc[dup_indices].copy()
    df = pd.concat([df, df_dups], ignore_index=True)
    return df


def generate_lab_results(rng: np.random.Generator) -> pd.DataFrame:
    """Generate 1,000 lab results including unmatched samples and unit variations."""
    target_total = 1_000
    duplicate_count = 10
    base_count = target_total - duplicate_count
    params = ["pH", "Turbidity", "Chlorine residual", "Temperature"]

    records = []
    for i in range(base_count):
        param = params[i % len(params)]
        ts = FACILITY_START + timedelta(
            seconds=int(rng.integers(0, FACILITY_DAYS * 86400))
        )
        is_unmatched = rng.random() < 0.05
        sample_id = (
            f"SMP-UNMATCHED-{i + 1:04d}"
            if is_unmatched
            else f"SMP-WTP01-{(i // 4) + 1:04d}"
        )

        if param == "pH":
            unit = "pH"
            val = float(np.round(rng.normal(7.22, 0.25), 2))
        elif param == "Turbidity":
            unit = "NTU" if rng.random() < 0.70 else "FNU"
            val = float(np.round(rng.lognormal(mean=-0.7, sigma=0.4), 3))
        elif param == "Chlorine residual":
            unit = "mg/L"
            val = float(np.round(rng.normal(1.10, 0.28), 2))
        else:
            unit = "C" if rng.random() < 0.85 else "F"
            val = float(
                np.round(rng.normal(21.2, 1.8) if unit == "C" else rng.normal(70.2, 3.2), 2)
            )

        if rng.random() < 0.01:
            val = -5.0 if param != "pH" else 16.2
        if rng.random() < 0.015:
            val = np.nan

        records.append(
            {
                "lab_id": f"LAB-{i + 1:05d}",
                "sample_id": sample_id,
                "timestamp": format_timestamp_inconsistent(ts, rng),
                "parameter": param,
                "value": val,
                "unit": unit,
            }
        )

    df = pd.DataFrame(records)
    dup_indices = rng.choice(len(df), size=duplicate_count, replace=False)
    df = pd.concat([df, df.iloc[dup_indices].copy()], ignore_index=True)
    return df


def generate_chemical_usage(rng: np.random.Generator) -> pd.DataFrame:
    """Generate 500 chemical usage records."""
    target_total = 500
    duplicate_count = 5
    base_count = target_total - duplicate_count
    chemicals = [
        ("Aluminum Sulfate (Alum)", ("kg", "L")),
        ("Sodium Hypochlorite", ("L", "kg")),
        ("Polyaluminum Chloride", ("kg", "L")),
        ("Sodium Hydroxide", ("kg", "L")),
        ("Flocculant Polymer", ("kg", "g")),
    ]

    records = []
    for i in range(base_count):
        chem_name, units = chemicals[i % len(chemicals)]
        unit = str(rng.choice(units, p=[0.8, 0.2]))
        ts = FACILITY_START + timedelta(
            seconds=int(rng.integers(0, FACILITY_DAYS * 86400))
        )
        qty = float(np.round(rng.uniform(12.0, 240.0), 2))
        if unit == "g":
            qty = float(np.round(rng.uniform(500.0, 4500.0), 1))
        if rng.random() < 0.01:
            qty = -15.0
        if rng.random() < 0.02:
            qty = np.nan

        records.append(
            {
                "usage_id": f"CHM-{i + 1:05d}",
                "chemical_name": chem_name,
                "quantity": qty,
                "unit": unit,
                "timestamp": format_timestamp_inconsistent(ts, rng),
            }
        )

    df = pd.DataFrame(records)
    dup_indices = rng.choice(len(df), size=duplicate_count, replace=False)
    df = pd.concat([df, df.iloc[dup_indices].copy()], ignore_index=True)
    return df


def generate_equipment_alarms(rng: np.random.Generator) -> pd.DataFrame:
    """Generate 200 equipment alarm records."""
    target_total = 200
    duplicate_count = 3
    base_count = target_total - duplicate_count
    alarm_types = [
        "HIGH_TURBIDITY",
        "LOW_CHLORINE_RESIDUAL",
        "PH_OUT_OF_RANGE",
        "PUMP_PRESSURE_DROP",
        "DOSING_RATE_DEVIATION",
        "FILTER_HEAD_LOSS",
    ]
    severities = ["LOW", "MEDIUM", "HIGH", "CRITICAL"]

    records = []
    for i in range(base_count):
        eq_id = EQUIPMENT_IDS[i % len(EQUIPMENT_IDS)]
        ts = FACILITY_START + timedelta(
            seconds=int(rng.integers(0, FACILITY_DAYS * 86400))
        )
        records.append(
            {
                "alarm_id": f"ALM-{i + 1:05d}",
                "equipment_id": eq_id,
                "alarm_type": str(rng.choice(alarm_types)),
                "severity": str(rng.choice(severities, p=[0.25, 0.40, 0.25, 0.10])),
                "timestamp": format_timestamp_inconsistent(ts, rng),
            }
        )

    df = pd.DataFrame(records)
    dup_indices = rng.choice(len(df), size=duplicate_count, replace=False)
    df = pd.concat([df, df.iloc[dup_indices].copy()], ignore_index=True)
    return df


def generate_maintenance_logs(
    rng: np.random.Generator, alarms_df: pd.DataFrame
) -> pd.DataFrame:
    """Generate 100 maintenance logs linked to equipment alarms."""
    target_total = 100
    duplicate_count = 2
    base_count = target_total - duplicate_count
    activities = [
        "Sensor calibration",
        "Dosing pump inspection",
        "Filter media backwash",
        "Valve seal replacement",
        "Analyzer optical cleaning",
        "Impeller alignment check",
    ]
    statuses = ["Completed", "In Progress", "Scheduled"]

    high_alarms = alarms_df[alarms_df["severity"].isin(["HIGH", "CRITICAL"])]
    records = []
    for i in range(base_count):
        if i < len(high_alarms) and rng.random() < 0.85:
            row = high_alarms.iloc[i]
            eq_id = row["equipment_id"]
            base_ts = pd.to_datetime(row["timestamp"], format="mixed", dayfirst=False)
            ts = base_ts.to_pydatetime() + timedelta(hours=int(rng.integers(1, 18)))
        else:
            eq_id = EQUIPMENT_IDS[i % len(EQUIPMENT_IDS)]
            ts = FACILITY_START + timedelta(
                seconds=int(rng.integers(0, FACILITY_DAYS * 86400))
            )

        status = str(rng.choice(statuses, p=[0.70, 0.15, 0.15]))
        if rng.random() < 0.02:
            status = np.nan

        records.append(
            {
                "maintenance_id": f"MNT-{i + 1:05d}",
                "equipment_id": eq_id,
                "activity": str(rng.choice(activities)),
                "timestamp": format_timestamp_inconsistent(ts, rng),
                "status": status,
            }
        )

    df = pd.DataFrame(records)
    dup_indices = rng.choice(len(df), size=duplicate_count, replace=False)
    df = pd.concat([df, df.iloc[dup_indices].copy()], ignore_index=True)
    return df


def main() -> None:
    os.makedirs(RAW_DIR, exist_ok=True)
    rng = np.random.default_rng(SEED)

    sensor_df = generate_sensor_readings(rng)
    lab_df = generate_lab_results(rng)
    chem_df = generate_chemical_usage(rng)
    alarms_df = generate_equipment_alarms(rng)
    maint_df = generate_maintenance_logs(rng, alarms_df)

    outputs = {
        "sensor_readings.csv": sensor_df,
        "lab_results.csv": lab_df,
        "chemical_usage.csv": chem_df,
        "equipment_alarms.csv": alarms_df,
        "maintenance_logs.csv": maint_df,
    }
    for filename, df in outputs.items():
        path = RAW_DIR / filename
        df.to_csv(path, index=False)
        print(f"Generated {path.name}: {len(df)} rows, {len(df.columns)} columns")


if __name__ == "__main__":
    main()
