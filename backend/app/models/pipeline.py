"""Phase 02 SQLAlchemy ORM models for ingestion, cleaning, alignment, and audit."""
from __future__ import annotations

from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class IngestionJob(Base):
    __tablename__ = "ingestion_jobs"

    job_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    datasets_processed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_rows_loaded: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_rows_rejected: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    metrics_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)


class RawSensorReading(Base):
    __tablename__ = "raw_sensor_readings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    reading_id: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    sensor_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    raw_timestamp: Mapped[str] = mapped_column(String(64), nullable=False)
    timestamp_utc: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    parameter: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    raw_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    raw_unit: Mapped[str | None] = mapped_column(String(24), nullable=True)
    normalized_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    normalized_unit: Mapped[str | None] = mapped_column(String(24), nullable=True)
    is_missing: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_duplicate: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    duplicate_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_invalid: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    unit_valid: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    quality_flag: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    ingestion_job_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("ingestion_jobs.job_id", ondelete="CASCADE"), nullable=False
    )


class RawLabResult(Base):
    __tablename__ = "raw_lab_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    lab_id: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    sample_id: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    raw_timestamp: Mapped[str] = mapped_column(String(64), nullable=False)
    timestamp_utc: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    parameter: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    raw_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    raw_unit: Mapped[str | None] = mapped_column(String(24), nullable=True)
    normalized_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    normalized_unit: Mapped[str | None] = mapped_column(String(24), nullable=True)
    is_missing: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_duplicate: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    duplicate_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_invalid: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    unit_valid: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_unmatched_sample: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    quality_flag: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    ingestion_job_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("ingestion_jobs.job_id", ondelete="CASCADE"), nullable=False
    )


class RawChemicalUsage(Base):
    __tablename__ = "raw_chemical_usage"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    usage_id: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    chemical_name: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    raw_quantity: Mapped[float | None] = mapped_column(Float, nullable=True)
    raw_unit: Mapped[str | None] = mapped_column(String(24), nullable=True)
    normalized_quantity: Mapped[float | None] = mapped_column(Float, nullable=True)
    normalized_unit: Mapped[str | None] = mapped_column(String(24), nullable=True)
    raw_timestamp: Mapped[str] = mapped_column(String(64), nullable=False)
    timestamp_utc: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    is_missing: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_duplicate: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    duplicate_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_invalid: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    unit_valid: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    quality_flag: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    ingestion_job_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("ingestion_jobs.job_id", ondelete="CASCADE"), nullable=False
    )


class RawEquipmentAlarm(Base):
    __tablename__ = "raw_equipment_alarms"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    alarm_id: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    equipment_id: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    alarm_type: Mapped[str] = mapped_column(String(64), nullable=False)
    severity: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    raw_timestamp: Mapped[str] = mapped_column(String(64), nullable=False)
    timestamp_utc: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    is_duplicate: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    duplicate_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    quality_flag: Mapped[str] = mapped_column(String(120), nullable=False)
    ingestion_job_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("ingestion_jobs.job_id", ondelete="CASCADE"), nullable=False
    )


class RawMaintenanceLog(Base):
    __tablename__ = "raw_maintenance_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    maintenance_id: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    equipment_id: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    activity: Mapped[str] = mapped_column(String(120), nullable=False)
    raw_timestamp: Mapped[str] = mapped_column(String(64), nullable=False)
    timestamp_utc: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    is_missing: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_duplicate: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    duplicate_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    quality_flag: Mapped[str] = mapped_column(String(120), nullable=False)
    ingestion_job_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("ingestion_jobs.job_id", ondelete="CASCADE"), nullable=False
    )


class SensorLabAlignment(Base):
    __tablename__ = "sensor_lab_alignments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    lab_id: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    sample_id: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    parameter: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    lab_timestamp_utc: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    lab_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    lab_unit: Mapped[str | None] = mapped_column(String(24), nullable=True)
    matched_reading_id: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    matched_sensor_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    sensor_timestamp_utc: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    sensor_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    sensor_unit: Mapped[str | None] = mapped_column(String(24), nullable=True)
    time_diff_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    value_diff: Mapped[float | None] = mapped_column(Float, nullable=True)
    match_status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    window_minutes: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    ingestion_job_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("ingestion_jobs.job_id", ondelete="CASCADE"), nullable=False
    )


class QualityException(Base):
    __tablename__ = "quality_exceptions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    exception_key: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    source_dataset: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    record_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    parameter: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    observed_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    unit: Mapped[str | None] = mapped_column(String(24), nullable=True)
    applicable_threshold: Mapped[str | None] = mapped_column(String(80), nullable=True)
    timestamp_utc: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    exception_category: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    exception_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    review_status: Mapped[str] = mapped_column(String(24), default="OPEN", nullable=False)
    ingestion_job_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("ingestion_jobs.job_id", ondelete="CASCADE"), nullable=False
    )


class ProcessingAuditLog(Base):
    __tablename__ = "processing_audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ingestion_job_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("ingestion_jobs.job_id", ondelete="CASCADE"), nullable=False, index=True
    )
    stage: Mapped[str] = mapped_column(String(48), nullable=False)
    dataset_name: Mapped[str] = mapped_column(String(48), nullable=False)
    records_in: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    records_out: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    details_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
