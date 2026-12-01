"""Phase 02 unit and API tests for timestamps, units, cleaning, alignment, and endpoints."""
from __future__ import annotations

from datetime import datetime, timezone

import pandas as pd
from fastapi.testclient import TestClient

from app.main import app
from app.processing.alignment import align_sensor_and_lab
from app.processing.cleaning import clean_measurement_dataset
from app.processing.timestamps import parse_timestamp_utc
from app.processing.units import normalize_measurement


def test_timestamp_parsing_formats() -> None:
    dt1, f1 = parse_timestamp_utc("2026-09-24T05:14:54Z")
    dt2, f2 = parse_timestamp_utc("2026-09-03 01:49:16")
    dt3, f3 = parse_timestamp_utc("09/06/2026 01:04 AM")
    dt4, f4 = parse_timestamp_utc("03-09-2026 16:15")
    dt_tz, f_tz = parse_timestamp_utc("2026-09-10T12:00:00+05:30")
    dt_miss, f_miss = parse_timestamp_utc(None)
    dt_bad, f_bad = parse_timestamp_utc("not-a-timestamp")

    assert f1 == "iso_8601_utc" and dt1 == datetime(2026, 9, 24, 5, 14, 54, tzinfo=timezone.utc)
    assert f2 == "space_datetime" and dt2 == datetime(2026, 9, 3, 1, 49, 16, tzinfo=timezone.utc)
    assert f3 == "us_slash_12h" and dt3 == datetime(2026, 9, 6, 1, 4, 0, tzinfo=timezone.utc)
    assert f4 == "day_first_dash" and dt4 == datetime(2026, 9, 3, 16, 15, 0, tzinfo=timezone.utc)
    assert f_tz == "fallback_parsed" and dt_tz == datetime(2026, 9, 10, 6, 30, 0, tzinfo=timezone.utc)
    assert dt_miss is None and f_miss == "missing"
    assert dt_bad is None and f_bad == "unparseable"


def test_unit_normalization_and_ntu_fnu_distinction() -> None:
    ntu = normalize_measurement("Turbidity", 0.75, "NTU")
    fnu = normalize_measurement("Turbidity", 0.75, "FNU")
    assert ntu.valid and ntu.normalized_unit == "NTU" and not ntu.converted
    assert fnu.valid and fnu.normalized_unit == "FNU" and not fnu.converted

    temp_f = normalize_measurement("Temperature", 68.0, "F")
    assert temp_f.valid and temp_f.normalized_unit == "C" and temp_f.normalized_value == 20.0

    flow = normalize_measurement("Flow rate", 100.0, "L/s")
    assert flow.valid and flow.normalized_unit == "m3/h" and flow.normalized_value == 360.0

    bad = normalize_measurement("pH", 7.0, "NTU")
    assert not bad.valid and bad.normalized_unit is None


def test_cleaning_missing_duplicate_invalid_and_threshold() -> None:
    df = pd.DataFrame(
        [
            {"reading_id": "RD-1", "sensor_id": "S1", "timestamp": "2026-09-01T00:00:00Z", "parameter": "pH", "value": 7.1, "unit": "pH"},
            {"reading_id": "RD-1", "sensor_id": "S1", "timestamp": "2026-09-01T00:00:00Z", "parameter": "pH", "value": 7.1, "unit": "pH"},
            {"reading_id": "RD-2", "sensor_id": "S1", "timestamp": "2026-09-01T01:00:00Z", "parameter": "pH", "value": None, "unit": "pH"},
            {"reading_id": "RD-3", "sensor_id": "S1", "timestamp": "2026-09-01T02:00:00Z", "parameter": "pH", "value": 16.0, "unit": "pH"},
            {"reading_id": "RD-4", "sensor_id": "S1", "timestamp": "2026-09-01T03:00:00Z", "parameter": "pH", "value": 9.1, "unit": "pH"},
        ]
    )
    res = clean_measurement_dataset(df, "sensor_readings.csv", "reading_id", is_lab=False)
    assert res.stats["total_rows_read"] == 5
    assert res.stats["canonical_rows"] == 4
    assert res.stats["exact_duplicates_removed_from_canonical"] == 1
    assert res.stats["missing_values"] == 1
    assert res.stats["invalid_measurements"] == 1
    assert res.stats["threshold_violations"] == 1
    # Missing value must remain None, never 0
    rd2 = next(r for r in res.canonical_rows if r["reading_id"] == "RD-2")
    assert rd2["normalized_value"] is None


def test_sensor_lab_alignment_respects_ntu_fnu_and_window() -> None:
    t0 = datetime(2026, 9, 10, 12, 0, 0, tzinfo=timezone.utc)
    t_close = datetime(2026, 9, 10, 12, 20, 0, tzinfo=timezone.utc)
    t_far = datetime(2026, 9, 10, 15, 0, 0, tzinfo=timezone.utc)

    sensors = [
        {"reading_id": "RD-1", "sensor_id": "S-TURB", "timestamp_utc": t_close, "parameter": "Turbidity", "normalized_value": 0.45, "normalized_unit": "NTU", "is_invalid": False, "unit_valid": True},
        {"reading_id": "RD-2", "sensor_id": "S-PH", "timestamp_utc": t_far, "parameter": "pH", "normalized_value": 7.2, "normalized_unit": "pH", "is_invalid": False, "unit_valid": True},
    ]
    labs = [
        {"lab_id": "L-1", "sample_id": "SMP-1", "timestamp_utc": t0, "parameter": "Turbidity", "normalized_value": 0.48, "normalized_unit": "NTU", "is_invalid": False, "unit_valid": True, "is_unmatched_sample": False},
        {"lab_id": "L-2", "sample_id": "SMP-2", "timestamp_utc": t0, "parameter": "Turbidity", "normalized_value": 0.50, "normalized_unit": "FNU", "is_invalid": False, "unit_valid": True, "is_unmatched_sample": False},
        {"lab_id": "L-3", "sample_id": "SMP-UNMATCHED-1", "timestamp_utc": t0, "parameter": "pH", "normalized_value": 7.1, "normalized_unit": "pH", "is_invalid": False, "unit_valid": True, "is_unmatched_sample": True},
        {"lab_id": "L-4", "sample_id": "SMP-4", "timestamp_utc": t0, "parameter": "pH", "normalized_value": 7.1, "normalized_unit": "pH", "is_invalid": False, "unit_valid": True, "is_unmatched_sample": False},
    ]

    alignments, summary = align_sensor_and_lab(sensors, labs, window_minutes=60)
    by_id = {a["lab_id"]: a for a in alignments}
    assert by_id["L-1"]["match_status"] == "MATCHED"
    assert by_id["L-2"]["match_status"] == "UNIT_MISMATCH"  # FNU must NOT match NTU
    assert by_id["L-3"]["match_status"] == "UNMATCHED_SAMPLE"
    assert by_id["L-4"]["match_status"] == "NO_WINDOW_MATCH"
    assert summary["MATCHED"] == 1


def test_unknown_dataset_endpoint_returns_404() -> None:
    client = TestClient(app)
    res = client.get("/api/pipeline/records/nonexistent_table")
    assert res.status_code == 404


def test_record_explorer_filters_and_unit_conversion_counts() -> None:
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool

    from app.models.base import Base
    from app.models.pipeline import IngestionJob, RawSensorReading
    from app.services.pipeline_service import get_records_paginated, get_unit_conversion_counts

    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    try:
        with Session() as db:
            db.add(
                IngestionJob(
                    job_id="job-pipe-1",
                    status="COMPLETED",
                    datasets_processed=5,
                    total_rows_loaded=3,
                    total_rows_rejected=0,
                )
            )
            db.add_all(
                [
                    RawSensorReading(
                        reading_id="RD-C1",
                        sensor_id="SENS-TEMP-01",
                        raw_timestamp="2026-09-01T10:00:00Z",
                        timestamp_utc=datetime(2026, 9, 1, 10, 0, tzinfo=timezone.utc),
                        parameter="Temperature",
                        raw_value=68.0,
                        raw_unit="F",
                        normalized_value=20.0,
                        normalized_unit="C",
                        is_missing=False,
                        is_duplicate=False,
                        duplicate_count=1,
                        is_invalid=False,
                        unit_valid=True,
                        quality_flag="CLEAN",
                        ingestion_job_id="job-pipe-1",
                    ),
                    RawSensorReading(
                        reading_id="RD-CF1",
                        sensor_id="SENS-TEMP-01",
                        raw_timestamp="2026-09-01T11:00:00Z",
                        timestamp_utc=datetime(2026, 9, 1, 11, 0, tzinfo=timezone.utc),
                        parameter="Temperature",
                        raw_value=23.0,
                        raw_unit="F",
                        normalized_value=-5.0,
                        normalized_unit="C",
                        is_missing=False,
                        is_duplicate=False,
                        duplicate_count=1,
                        is_invalid=False,
                        unit_valid=True,
                        quality_flag="THRESHOLD_VIOLATION",
                        ingestion_job_id="job-pipe-1",
                    ),
                    RawSensorReading(
                        reading_id="RD-N1",
                        sensor_id="SENS-PH-01",
                        raw_timestamp="2026-09-01T12:00:00Z",
                        timestamp_utc=datetime(2026, 9, 1, 12, 0, tzinfo=timezone.utc),
                        parameter="pH",
                        raw_value=7.2,
                        raw_unit="pH",
                        normalized_value=7.2,
                        normalized_unit="pH",
                        is_missing=False,
                        is_duplicate=False,
                        duplicate_count=1,
                        is_invalid=False,
                        unit_valid=True,
                        quality_flag="CLEAN",
                        ingestion_job_id="job-pipe-1",
                    ),
                ]
            )
            db.commit()

            conv = get_unit_conversion_counts(db)
            assert conv["sensor_readings.csv"] == 2
            assert conv["total"] == 2

            res_conv = get_records_paginated(db, "sensor_readings", converted_only=True)
            assert res_conv["total"] == 2

            res_both = get_records_paginated(
                db, "sensor_readings", converted_only=True, flagged_only=True, search="CF1"
            )
            assert res_both["total"] == 1
            assert res_both["items"][0]["reading_id"] == "RD-CF1"
    finally:
        engine.dispose()
