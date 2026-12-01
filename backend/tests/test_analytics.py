"""Phase 03 tests for analytics endpoints, date filtering, empty datasets, and unit separation."""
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
    RawChemicalUsage,
    RawEquipmentAlarm,
    RawMaintenanceLog,
    RawSensorReading,
)


def _setup_sqlite_db():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    return engine, Session


def test_analytics_empty_database_returns_200() -> None:
    engine, Session = _setup_sqlite_db()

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
            "/api/analytics/overview",
            "/api/analytics/water-quality-trends",
            "/api/analytics/sensors",
            "/api/analytics/chemical-consumption",
            "/api/analytics/equipment-alarms",
            "/api/analytics/data-quality",
            "/api/analytics/process-correlation",
        ]:
            res = client.get(ep)
            assert res.status_code == 200, f"{ep} failed: {res.text}"
        assert client.get("/api/analytics/overview").json()["total_sensor_readings"] == 0
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def test_analytics_invalid_date_range_returns_400() -> None:
    client = TestClient(app)
    res = client.get("/api/analytics/overview?start_date=2026-09-20&end_date=2026-09-01")
    assert res.status_code == 400


def test_analytics_unit_separation_and_date_filtering() -> None:
    engine, Session = _setup_sqlite_db()
    with Session() as db:
        job = IngestionJob(
            job_id="job-1",
            status="COMPLETED",
            completed_at=datetime(2026, 9, 15, 12, 0, tzinfo=timezone.utc),
            datasets_processed=5,
            total_rows_loaded=4,
            total_rows_rejected=0,
            metrics_json={
                "data_completeness_percentage": 100.0,
                "cell_completeness_percentage": 100.0,
                "total_canonical_records": 4,
                "total_missing_values": 0,
            },
        )
        db.add(job)
        db.add_all(
            [
                RawSensorReading(
                    reading_id="R1",
                    sensor_id="SENS-TURB-01",
                    raw_timestamp="2026-09-05T10:00:00Z",
                    timestamp_utc=datetime(2026, 9, 5, 10, 0, tzinfo=timezone.utc),
                    parameter="Turbidity",
                    raw_value=0.5,
                    raw_unit="NTU",
                    normalized_value=0.5,
                    normalized_unit="NTU",
                    quality_flag="CLEAN",
                    ingestion_job_id="job-1",
                ),
                RawSensorReading(
                    reading_id="R2",
                    sensor_id="SENS-TURB-02",
                    raw_timestamp="2026-09-15T10:00:00Z",
                    timestamp_utc=datetime(2026, 9, 15, 10, 0, tzinfo=timezone.utc),
                    parameter="Turbidity",
                    raw_value=1.5,
                    raw_unit="FNU",
                    normalized_value=1.5,
                    normalized_unit="FNU",
                    quality_flag="CLEAN",
                    ingestion_job_id="job-1",
                ),
                RawChemicalUsage(
                    usage_id="C1",
                    chemical_name="Alum",
                    raw_quantity=50.0,
                    raw_unit="kg",
                    normalized_quantity=50.0,
                    normalized_unit="kg",
                    raw_timestamp="2026-09-05T10:00:00Z",
                    timestamp_utc=datetime(2026, 9, 5, 10, 0, tzinfo=timezone.utc),
                    quality_flag="CLEAN",
                    ingestion_job_id="job-1",
                ),
                RawChemicalUsage(
                    usage_id="C2",
                    chemical_name="Hypochlorite",
                    raw_quantity=20.0,
                    raw_unit="L",
                    normalized_quantity=20.0,
                    normalized_unit="L",
                    raw_timestamp="2026-09-05T11:00:00Z",
                    timestamp_utc=datetime(2026, 9, 5, 11, 0, tzinfo=timezone.utc),
                    quality_flag="CLEAN",
                    ingestion_job_id="job-1",
                ),
                RawEquipmentAlarm(
                    alarm_id="A1",
                    equipment_id="PUMP-RAW-01",
                    alarm_type="HIGH_TURBIDITY",
                    severity="HIGH",
                    raw_timestamp="2026-09-05T10:05:00Z",
                    timestamp_utc=datetime(2026, 9, 5, 10, 5, tzinfo=timezone.utc),
                    quality_flag="CLEAN",
                    ingestion_job_id="job-1",
                ),
                RawMaintenanceLog(
                    maintenance_id="M1",
                    equipment_id="PUMP-RAW-01",
                    activity="Inspection",
                    raw_timestamp="2026-09-05T12:00:00Z",
                    timestamp_utc=datetime(2026, 9, 5, 12, 0, tzinfo=timezone.utc),
                    status="Completed",
                    quality_flag="CLEAN",
                    ingestion_job_id="job-1",
                ),
                QualityException(
                    exception_key="k1",
                    source_dataset="sensor_readings.csv",
                    record_id="R2",
                    parameter="Turbidity",
                    observed_value=1.5,
                    unit="FNU",
                    exception_category="PROCESS_THRESHOLD",
                    exception_type="THRESHOLD_VIOLATION",
                    reason="Demo limit",
                    ingestion_job_id="job-1",
                ),
            ]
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

        # Verify NTU and FNU remain separate averages
        ov = client.get("/api/analytics/overview").json()
        assert ov["total_sensor_readings"] == 2
        units = {(a["parameter"], a["unit"]): a["average"] for a in ov["averages_by_parameter_unit"]}
        assert units[("Turbidity", "NTU")] == 0.5
        assert units[("Turbidity", "FNU")] == 1.5

        # Verify date filtering
        ov_filtered = client.get("/api/analytics/overview?start_date=2026-09-01&end_date=2026-09-10").json()
        assert ov_filtered["total_sensor_readings"] == 1

        # Verify kg and L remain separate in chemical consumption
        chem = client.get("/api/analytics/chemical-consumption").json()
        unit_totals = {u["unit"]: u["total_quantity"] for u in chem["unit_totals"]}
        assert unit_totals == {"kg": 50.0, "L": 20.0}

        # Verify equipment alarms & process correlation
        alarms = client.get("/api/analytics/equipment-alarms").json()
        assert alarms["total_alarms"] == 1
        corr = client.get("/api/analytics/process-correlation").json()
        assert len(corr["equipment_correlation"]) == 1
        assert "does not imply causation" in corr["methodology_note"]
    finally:
        app.dependency_overrides.clear()
        engine.dispose()
