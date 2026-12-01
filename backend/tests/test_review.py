"""Phase 05 tests for Operator Review, findings, time periods, and evidence retrieval."""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database.session import get_db
from app.main import app
from app.models.base import Base
from app.models.pipeline import (
    IngestionJob,
    QualityException,
    RawLabResult,
    RawSensorReading,
    SensorLabAlignment,
)


def _setup_sqlite():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    return engine, Session


def test_review_empty_database_returns_200_with_limitations() -> None:
    engine, Session = _setup_sqlite()

    def override_get_db():
        db = Session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    try:
        client = TestClient(app)
        for ep in [
            "/api/review/overview",
            "/api/review/findings",
            "/api/review/time-periods",
            "/api/review/summary",
        ]:
            res = client.get(ep)
            assert res.status_code == 200, f"{ep} failed: {res.text}"
        summary = client.get("/api/review/summary").json()
        assert "insufficient" in summary["interpretation"].lower()
        assert client.get("/api/review/evidence/FND-EXC-99999").status_code == 404
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def test_review_invalid_date_range_returns_400() -> None:
    client = TestClient(app)
    for ep in [
        "/api/review/overview?start_date=2026-09-20&end_date=2026-09-01",
        "/api/review/findings?start_date=2026-09-20&end_date=2026-09-01",
        "/api/review/time-periods?start_date=2026-09-20&end_date=2026-09-01",
        "/api/review/summary?start_date=2026-09-20&end_date=2026-09-01",
    ]:
        res = client.get(ep)
        assert res.status_code == 400


def test_review_findings_time_periods_alignment_and_evidence() -> None:
    engine, Session = _setup_sqlite()
    with Session() as db:
        job = IngestionJob(
            job_id="job-rev-1",
            status="COMPLETED",
            completed_at=datetime(2026, 9, 15, 12, 0, tzinfo=timezone.utc),
            datasets_processed=5,
            total_rows_loaded=4,
            total_rows_rejected=1,
            metrics_json={
                "data_completeness_percentage": 80.0,
                "cell_completeness_percentage": 96.0,
            },
        )
        db.add(job)
        db.add_all(
            [
                RawSensorReading(
                    reading_id="RD-100",
                    sensor_id="S-TURB-1",
                    raw_timestamp="2026-09-10T10:00:00Z",
                    timestamp_utc=datetime(2026, 9, 10, 10, 0, tzinfo=timezone.utc),
                    parameter="Turbidity",
                    raw_value=2.5,
                    raw_unit="NTU",
                    normalized_value=2.5,
                    normalized_unit="NTU",
                    is_missing=False,
                    is_duplicate=False,
                    duplicate_count=1,
                    is_invalid=False,
                    unit_valid=True,
                    quality_flag="THRESHOLD_VIOLATION",
                    ingestion_job_id="job-rev-1",
                ),
                RawSensorReading(
                    reading_id="RD-101",
                    sensor_id="S-TURB-1",
                    raw_timestamp="2026-09-10T11:30:00Z",
                    timestamp_utc=datetime(2026, 9, 10, 11, 30, tzinfo=timezone.utc),
                    parameter="Turbidity",
                    raw_value=1.3,
                    raw_unit="NTU",
                    normalized_value=1.3,
                    normalized_unit="NTU",
                    is_missing=False,
                    is_duplicate=False,
                    duplicate_count=1,
                    is_invalid=False,
                    unit_valid=True,
                    quality_flag="THRESHOLD_VIOLATION",
                    ingestion_job_id="job-rev-1",
                ),
                RawSensorReading(
                    reading_id="RD-102",
                    sensor_id="S-PH-1",
                    raw_timestamp="2026-09-12T08:00:00Z",
                    timestamp_utc=datetime(2026, 9, 12, 8, 0, tzinfo=timezone.utc),
                    parameter="pH",
                    raw_value=None,
                    raw_unit="pH",
                    normalized_value=None,
                    normalized_unit="pH",
                    is_missing=True,
                    is_duplicate=False,
                    duplicate_count=1,
                    is_invalid=False,
                    unit_valid=True,
                    quality_flag="MISSING_VALUE",
                    ingestion_job_id="job-rev-1",
                ),
                RawLabResult(
                    lab_id="LAB-200",
                    sample_id="SMP-200",
                    raw_timestamp="2026-09-10T10:15:00Z",
                    timestamp_utc=datetime(2026, 9, 10, 10, 15, tzinfo=timezone.utc),
                    parameter="Turbidity",
                    raw_value=0.8,
                    raw_unit="FNU",
                    normalized_value=0.8,
                    normalized_unit="FNU",
                    is_missing=False,
                    is_duplicate=False,
                    duplicate_count=1,
                    is_invalid=False,
                    unit_valid=True,
                    is_unmatched_sample=False,
                    quality_flag="CLEAN",
                    ingestion_job_id="job-rev-1",
                ),
            ]
        )
        db.add_all(
            [
                QualityException(
                    id=1,
                    exception_key="k1",
                    source_dataset="sensor_readings.csv",
                    record_id="RD-100",
                    parameter="Turbidity",
                    observed_value=2.5,
                    unit="NTU",
                    applicable_threshold="Demo target turbidity <= 1.0",
                    timestamp_utc=datetime(2026, 9, 10, 10, 0, tzinfo=timezone.utc),
                    exception_category="PROCESS_THRESHOLD",
                    exception_type="THRESHOLD_VIOLATION",
                    reason="Exceeds demo turbidity limit",
                    ingestion_job_id="job-rev-1",
                ),
                QualityException(
                    id=2,
                    exception_key="k2",
                    source_dataset="sensor_readings.csv",
                    record_id="RD-101",
                    parameter="Turbidity",
                    observed_value=1.3,
                    unit="NTU",
                    applicable_threshold="Demo target turbidity <= 1.0",
                    timestamp_utc=datetime(2026, 9, 10, 11, 30, tzinfo=timezone.utc),
                    exception_category="PROCESS_THRESHOLD",
                    exception_type="THRESHOLD_VIOLATION",
                    reason="Exceeds demo turbidity limit",
                    ingestion_job_id="job-rev-1",
                ),
                QualityException(
                    id=3,
                    exception_key="k3",
                    source_dataset="sensor_readings.csv",
                    record_id="RD-102",
                    parameter="pH",
                    observed_value=None,
                    unit="pH",
                    applicable_threshold=None,
                    timestamp_utc=datetime(2026, 9, 12, 8, 0, tzinfo=timezone.utc),
                    exception_category="DATA_QUALITY",
                    exception_type="MISSING_VALUE",
                    reason="Measurement value is missing (preserved as NULL)",
                    ingestion_job_id="job-rev-1",
                ),
            ]
        )
        db.add(
            SensorLabAlignment(
                lab_id="LAB-200",
                sample_id="SMP-200",
                parameter="Turbidity",
                lab_timestamp_utc=datetime(2026, 9, 10, 10, 15, tzinfo=timezone.utc),
                lab_value=0.8,
                lab_unit="FNU",
                match_status="UNIT_MISMATCH",
                window_minutes=60,
                ingestion_job_id="job-rev-1",
            )
        )
        db.commit()

    def override_get_db():
        db = Session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    try:
        client = TestClient(app)

        ov = client.get("/api/review/overview").json()
        assert ov["review_counts"]["total_findings"] == 4
        assert ov["review_counts"]["threshold_violations"] == 2
        assert ov["review_counts"]["sensor_lab_unmatched_observations"] == 1
        assert ov["summary_measures"]["data_completeness_pct"] == 80.0

        tp = client.get("/api/review/time-periods").json()
        turb_period = next(p for p in tp["items"] if p["parameter"] == "Turbidity")
        assert turb_period["pattern_type"] == "REPEATED_VIOLATION"
        assert turb_period["total_records"] == 2

        ph_period = next(p for p in tp["items"] if p["parameter"] == "pH")
        assert ph_period["pattern_type"] == "ISOLATED_OBSERVATION"

        # Evidence for exception (with non-statutory threshold)
        ev1 = client.get("/api/review/evidence/FND-EXC-1").json()
        assert ev1["finding"]["severity"] == "HIGH"
        assert "non-statutory" in ev1["finding"]["configured_threshold"].lower()
        assert ev1["source_record"]["reading_id"] == "RD-100"

        # Evidence for missing value (NULL preserved)
        ev3 = client.get("/api/review/evidence/FND-EXC-3").json()
        assert ev3["source_record"]["normalized_value"] is None

        # Evidence for UNIT_MISMATCH (NTU vs FNU, not treatment failure)
        ev_al = client.get("/api/review/evidence/FND-ALIGN-LAB-200").json()
        assert ev_al["finding"]["category"] == "SENSOR_LAB_UNIT_MISMATCH"
        assert "not a confirmed treatment failure" in ev_al["explanation"].lower()
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def test_evidence_sensor_alignment_linking_modes() -> None:
    """Verify CONFIRMED_MATCH, NEARBY_UNMATCHED_CANDIDATE, and NO_RELATED_OBSERVATION."""
    engine, Session = _setup_sqlite()
    with Session() as db:
        db.add(
            IngestionJob(
                job_id="job-ev-1",
                status="COMPLETED",
                completed_at=datetime(2026, 9, 15, 12, 0, tzinfo=timezone.utc),
                datasets_processed=5,
                total_rows_loaded=5,
                total_rows_rejected=0,
            )
        )
        db.add_all(
            [
                # 1. Sensor reading with confirmed SensorLabAlignment match
                RawSensorReading(
                    reading_id="RD-M1",
                    sensor_id="SENS-PH-01",
                    raw_timestamp="2026-09-10T10:00:00Z",
                    timestamp_utc=datetime(2026, 9, 10, 10, 0, tzinfo=timezone.utc),
                    parameter="pH",
                    raw_value=8.9,
                    raw_unit="pH",
                    normalized_value=8.9,
                    normalized_unit="pH",
                    is_missing=False,
                    is_duplicate=False,
                    duplicate_count=1,
                    is_invalid=False,
                    unit_valid=True,
                    quality_flag="THRESHOLD_VIOLATION",
                    ingestion_job_id="job-ev-1",
                ),
                # 2. Sensor reading with nearby same-unit lab candidate (NOT in SensorLabAlignment as matched)
                RawSensorReading(
                    reading_id="RD-C1",
                    sensor_id="SENS-TURB-01",
                    raw_timestamp="2026-09-11T10:00:00Z",
                    timestamp_utc=datetime(2026, 9, 11, 10, 0, tzinfo=timezone.utc),
                    parameter="Turbidity",
                    raw_value=2.1,
                    raw_unit="NTU",
                    normalized_value=2.1,
                    normalized_unit="NTU",
                    is_missing=False,
                    is_duplicate=False,
                    duplicate_count=1,
                    is_invalid=False,
                    unit_valid=True,
                    quality_flag="THRESHOLD_VIOLATION",
                    ingestion_job_id="job-ev-1",
                ),
                # 3. Sensor reading with no nearby lab observation
                RawSensorReading(
                    reading_id="RD-N1",
                    sensor_id="SENS-CL-01",
                    raw_timestamp="2026-09-20T10:00:00Z",
                    timestamp_utc=datetime(2026, 9, 20, 10, 0, tzinfo=timezone.utc),
                    parameter="Chlorine residual",
                    raw_value=0.08,
                    raw_unit="mg/L",
                    normalized_value=0.08,
                    normalized_unit="mg/L",
                    is_missing=False,
                    is_duplicate=False,
                    duplicate_count=1,
                    is_invalid=False,
                    unit_valid=True,
                    quality_flag="THRESHOLD_VIOLATION",
                    ingestion_job_id="job-ev-1",
                ),
                RawLabResult(
                    lab_id="LAB-M1",
                    sample_id="SMP-M1",
                    raw_timestamp="2026-09-10T10:10:00Z",
                    timestamp_utc=datetime(2026, 9, 10, 10, 10, tzinfo=timezone.utc),
                    parameter="pH",
                    raw_value=8.85,
                    raw_unit="pH",
                    normalized_value=8.85,
                    normalized_unit="pH",
                    is_missing=False,
                    is_duplicate=False,
                    duplicate_count=1,
                    is_invalid=False,
                    unit_valid=True,
                    is_unmatched_sample=False,
                    quality_flag="CLEAN",
                    ingestion_job_id="job-ev-1",
                ),
                RawLabResult(
                    lab_id="LAB-C1",
                    sample_id="SMP-UNMATCHED-C1",
                    raw_timestamp="2026-09-11T10:20:00Z",
                    timestamp_utc=datetime(2026, 9, 11, 10, 20, tzinfo=timezone.utc),
                    parameter="Turbidity",
                    raw_value=1.9,
                    raw_unit="NTU",
                    normalized_value=1.9,
                    normalized_unit="NTU",
                    is_missing=False,
                    is_duplicate=False,
                    duplicate_count=1,
                    is_invalid=False,
                    unit_valid=True,
                    is_unmatched_sample=True,
                    quality_flag="UNMATCHED_SAMPLE",
                    ingestion_job_id="job-ev-1",
                ),
            ]
        )
        db.add_all(
            [
                QualityException(
                    id=10,
                    exception_key="ev-k1",
                    source_dataset="sensor_readings.csv",
                    record_id="RD-M1",
                    parameter="pH",
                    observed_value=8.9,
                    unit="pH",
                    applicable_threshold="Demo target pH 6.5-8.5",
                    timestamp_utc=datetime(2026, 9, 10, 10, 0, tzinfo=timezone.utc),
                    exception_category="PROCESS_THRESHOLD",
                    exception_type="THRESHOLD_VIOLATION",
                    reason="Value 8.9 pH outside 6.5-8.5",
                    ingestion_job_id="job-ev-1",
                ),
                QualityException(
                    id=11,
                    exception_key="ev-k2",
                    source_dataset="sensor_readings.csv",
                    record_id="RD-C1",
                    parameter="Turbidity",
                    observed_value=2.1,
                    unit="NTU",
                    applicable_threshold="Demo target turbidity <= 1.0",
                    timestamp_utc=datetime(2026, 9, 11, 10, 0, tzinfo=timezone.utc),
                    exception_category="PROCESS_THRESHOLD",
                    exception_type="THRESHOLD_VIOLATION",
                    reason="Value 2.1 NTU outside 0.0-1.0",
                    ingestion_job_id="job-ev-1",
                ),
                QualityException(
                    id=12,
                    exception_key="ev-k3",
                    source_dataset="sensor_readings.csv",
                    record_id="RD-N1",
                    parameter="Chlorine residual",
                    observed_value=0.08,
                    unit="mg/L",
                    applicable_threshold="Demo target chlorine residual 0.2-4.0 mg/L",
                    timestamp_utc=datetime(2026, 9, 20, 10, 0, tzinfo=timezone.utc),
                    exception_category="PROCESS_THRESHOLD",
                    exception_type="THRESHOLD_VIOLATION",
                    reason="Value 0.08 mg/L outside 0.2-4.0",
                    ingestion_job_id="job-ev-1",
                ),
            ]
        )
        db.add(
            SensorLabAlignment(
                lab_id="LAB-M1",
                sample_id="SMP-M1",
                parameter="pH",
                lab_timestamp_utc=datetime(2026, 9, 10, 10, 10, tzinfo=timezone.utc),
                lab_value=8.85,
                lab_unit="pH",
                matched_reading_id="RD-M1",
                matched_sensor_id="SENS-PH-01",
                sensor_timestamp_utc=datetime(2026, 9, 10, 10, 0, tzinfo=timezone.utc),
                sensor_value=8.9,
                sensor_unit="pH",
                time_diff_seconds=600,
                value_diff=-0.05,
                match_status="MATCHED",
                window_minutes=60,
                ingestion_job_id="job-ev-1",
            )
        )
        db.commit()

    def override_get_db():
        db = Session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    try:
        client = TestClient(app)

        ev_m = client.get("/api/review/evidence/FND-EXC-10").json()
        assert ev_m["alignment_record"] is not None
        assert ev_m["alignment_context"]["link_type"] == "CONFIRMED_MATCH"
        assert ev_m["alignment_context"]["time_diff_seconds"] == 600

        ev_c = client.get("/api/review/evidence/FND-EXC-11").json()
        assert ev_c["alignment_record"] is None
        assert ev_c["alignment_context"]["link_type"] == "NEARBY_UNMATCHED_CANDIDATE"
        assert ev_c["alignment_context"]["match_status"] == "UNMATCHED_CANDIDATE"
        assert ev_c["alignment_context"]["lab_id"] == "LAB-C1"

        ev_n = client.get("/api/review/evidence/FND-EXC-12").json()
        assert ev_n["alignment_record"] is None
        assert ev_n["alignment_context"]["link_type"] == "NO_RELATED_OBSERVATION"
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def test_review_report_pdf_empty_and_populated_and_filters() -> None:
    """Verify PDF generation on empty DB, populated DB, date/parameter filters, and invalid inputs."""
    engine, Session = _setup_sqlite()

    def override_get_db():
        db = Session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    try:
        client = TestClient(app)

        # 1. Empty DB returns valid PDF
        empty_res = client.get("/api/review/report?format=pdf")
        assert empty_res.status_code == 200
        assert empty_res.headers["content-type"] == "application/pdf"
        assert empty_res.content.startswith(b"%PDF-")
        assert "aquamonitor_operator_report" in empty_res.headers["content-disposition"]

        # 2. Invalid date range & unsupported format return 400
        assert (
            client.get(
                "/api/review/report?format=pdf&start_date=2026-09-20&end_date=2026-09-01"
            ).status_code
            == 400
        )
        assert client.get("/api/review/report?format=xlsx").status_code == 400

        # 3. Populate minimal records and verify filtered PDF
        with Session() as db:
            db.add(
                IngestionJob(
                    job_id="job-pdf-1",
                    status="COMPLETED",
                    completed_at=datetime(2026, 9, 15, 12, 0, tzinfo=timezone.utc),
                    datasets_processed=5,
                    total_rows_loaded=2,
                    total_rows_rejected=0,
                    metrics_json={
                        "total_records_ingested": 2,
                        "total_canonical_records": 2,
                        "total_canonical_cells": 12,
                        "total_missing_values": 0,
                        "data_completeness_percentage": 100.0,
                        "cell_completeness_percentage": 100.0,
                        "invalid_and_rejected_count": 0,
                        "duplicate_record_count": 0,
                        "datasets": {
                            "sensor_readings.csv": {
                                "total_rows_read": 2,
                                "canonical_rows": 2,
                                "exact_duplicates_removed_from_canonical": 0,
                                "missing_values": 0,
                                "invalid_measurements": 0,
                                "threshold_violations": 1,
                            }
                        },
                    },
                )
            )
            db.add(
                RawSensorReading(
                    reading_id="RD-PDF-1",
                    sensor_id="SENS-TURB-01",
                    raw_timestamp="2026-09-10T10:00:00Z",
                    timestamp_utc=datetime(2026, 9, 10, 10, 0, tzinfo=timezone.utc),
                    parameter="Turbidity",
                    raw_value=2.5,
                    raw_unit="NTU",
                    normalized_value=2.5,
                    normalized_unit="NTU",
                    is_missing=False,
                    is_duplicate=False,
                    duplicate_count=1,
                    is_invalid=False,
                    unit_valid=True,
                    quality_flag="THRESHOLD_VIOLATION",
                    ingestion_job_id="job-pdf-1",
                )
            )
            db.add(
                QualityException(
                    id=50,
                    exception_key="pdf-k1",
                    source_dataset="sensor_readings.csv",
                    record_id="RD-PDF-1",
                    parameter="Turbidity",
                    observed_value=2.5,
                    unit="NTU",
                    applicable_threshold="Demo target turbidity <= 1.0",
                    timestamp_utc=datetime(2026, 9, 10, 10, 0, tzinfo=timezone.utc),
                    exception_category="PROCESS_THRESHOLD",
                    exception_type="THRESHOLD_VIOLATION",
                    reason="Value 2.5 NTU outside 0.0-1.0",
                    ingestion_job_id="job-pdf-1",
                )
            )
            db.commit()

        pop_res = client.get(
            "/api/review/report?format=pdf&start_date=2026-09-01&end_date=2026-09-30&parameter=Turbidity"
        )
        assert pop_res.status_code == 200
        assert pop_res.headers["content-type"] == "application/pdf"
        assert pop_res.content.startswith(b"%PDF-")
        assert len(pop_res.content) > 1500
        assert (
            "aquamonitor_operator_report_2026-09-01_to_2026-09-30_turbidity.pdf"
            in pop_res.headers["content-disposition"]
        )
    finally:
        app.dependency_overrides.clear()
        engine.dispose()
