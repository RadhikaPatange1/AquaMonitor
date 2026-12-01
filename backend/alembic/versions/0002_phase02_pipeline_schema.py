"""Phase 02 data engineering pipeline schema

Revision ID: 0002_phase02_pipeline_schema
Revises: 0001_initial_schema
Create Date: 2026-11-26
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "0002_phase02_pipeline_schema"
down_revision: Union[str, None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "ingestion_jobs",
        sa.Column("job_id", sa.String(length=36), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("datasets_processed", sa.Integer(), nullable=False),
        sa.Column("total_rows_loaded", sa.Integer(), nullable=False),
        sa.Column("total_rows_rejected", sa.Integer(), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("metrics_json", sa.JSON(), nullable=True),
        sa.PrimaryKeyConstraint("job_id"),
    )
    op.create_index("ix_ingestion_jobs_status", "ingestion_jobs", ["status"])

    op.create_table(
        "raw_sensor_readings",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("reading_id", sa.String(length=32), nullable=False),
        sa.Column("sensor_id", sa.String(length=32), nullable=False),
        sa.Column("raw_timestamp", sa.String(length=64), nullable=False),
        sa.Column("timestamp_utc", sa.DateTime(timezone=True), nullable=True),
        sa.Column("parameter", sa.String(length=48), nullable=False),
        sa.Column("raw_value", sa.Float(), nullable=True),
        sa.Column("raw_unit", sa.String(length=24), nullable=True),
        sa.Column("normalized_value", sa.Float(), nullable=True),
        sa.Column("normalized_unit", sa.String(length=24), nullable=True),
        sa.Column("is_missing", sa.Boolean(), nullable=False),
        sa.Column("is_duplicate", sa.Boolean(), nullable=False),
        sa.Column("duplicate_count", sa.Integer(), nullable=False),
        sa.Column("is_invalid", sa.Boolean(), nullable=False),
        sa.Column("unit_valid", sa.Boolean(), nullable=False),
        sa.Column("quality_flag", sa.String(length=120), nullable=False),
        sa.Column("ingestion_job_id", sa.String(length=36), nullable=False),
        sa.ForeignKeyConstraint(["ingestion_job_id"], ["ingestion_jobs.job_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("reading_id"),
    )
    op.create_index("ix_raw_sensor_readings_reading_id", "raw_sensor_readings", ["reading_id"])
    op.create_index("ix_raw_sensor_readings_sensor_id", "raw_sensor_readings", ["sensor_id"])
    op.create_index("ix_raw_sensor_readings_timestamp_utc", "raw_sensor_readings", ["timestamp_utc"])
    op.create_index("ix_raw_sensor_readings_parameter", "raw_sensor_readings", ["parameter"])
    op.create_index("ix_raw_sensor_readings_quality_flag", "raw_sensor_readings", ["quality_flag"])

    op.create_table(
        "raw_lab_results",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("lab_id", sa.String(length=32), nullable=False),
        sa.Column("sample_id", sa.String(length=48), nullable=False),
        sa.Column("raw_timestamp", sa.String(length=64), nullable=False),
        sa.Column("timestamp_utc", sa.DateTime(timezone=True), nullable=True),
        sa.Column("parameter", sa.String(length=48), nullable=False),
        sa.Column("raw_value", sa.Float(), nullable=True),
        sa.Column("raw_unit", sa.String(length=24), nullable=True),
        sa.Column("normalized_value", sa.Float(), nullable=True),
        sa.Column("normalized_unit", sa.String(length=24), nullable=True),
        sa.Column("is_missing", sa.Boolean(), nullable=False),
        sa.Column("is_duplicate", sa.Boolean(), nullable=False),
        sa.Column("duplicate_count", sa.Integer(), nullable=False),
        sa.Column("is_invalid", sa.Boolean(), nullable=False),
        sa.Column("unit_valid", sa.Boolean(), nullable=False),
        sa.Column("is_unmatched_sample", sa.Boolean(), nullable=False),
        sa.Column("quality_flag", sa.String(length=120), nullable=False),
        sa.Column("ingestion_job_id", sa.String(length=36), nullable=False),
        sa.ForeignKeyConstraint(["ingestion_job_id"], ["ingestion_jobs.job_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("lab_id"),
    )
    op.create_index("ix_raw_lab_results_lab_id", "raw_lab_results", ["lab_id"])
    op.create_index("ix_raw_lab_results_sample_id", "raw_lab_results", ["sample_id"])
    op.create_index("ix_raw_lab_results_timestamp_utc", "raw_lab_results", ["timestamp_utc"])
    op.create_index("ix_raw_lab_results_parameter", "raw_lab_results", ["parameter"])
    op.create_index("ix_raw_lab_results_quality_flag", "raw_lab_results", ["quality_flag"])

    op.create_table(
        "raw_chemical_usage",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("usage_id", sa.String(length=32), nullable=False),
        sa.Column("chemical_name", sa.String(length=80), nullable=False),
        sa.Column("raw_quantity", sa.Float(), nullable=True),
        sa.Column("raw_unit", sa.String(length=24), nullable=True),
        sa.Column("normalized_quantity", sa.Float(), nullable=True),
        sa.Column("normalized_unit", sa.String(length=24), nullable=True),
        sa.Column("raw_timestamp", sa.String(length=64), nullable=False),
        sa.Column("timestamp_utc", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_missing", sa.Boolean(), nullable=False),
        sa.Column("is_duplicate", sa.Boolean(), nullable=False),
        sa.Column("duplicate_count", sa.Integer(), nullable=False),
        sa.Column("is_invalid", sa.Boolean(), nullable=False),
        sa.Column("unit_valid", sa.Boolean(), nullable=False),
        sa.Column("quality_flag", sa.String(length=120), nullable=False),
        sa.Column("ingestion_job_id", sa.String(length=36), nullable=False),
        sa.ForeignKeyConstraint(["ingestion_job_id"], ["ingestion_jobs.job_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("usage_id"),
    )
    op.create_index("ix_raw_chemical_usage_usage_id", "raw_chemical_usage", ["usage_id"])
    op.create_index("ix_raw_chemical_usage_chemical_name", "raw_chemical_usage", ["chemical_name"])
    op.create_index("ix_raw_chemical_usage_timestamp_utc", "raw_chemical_usage", ["timestamp_utc"])
    op.create_index("ix_raw_chemical_usage_quality_flag", "raw_chemical_usage", ["quality_flag"])

    op.create_table(
        "raw_equipment_alarms",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("alarm_id", sa.String(length=32), nullable=False),
        sa.Column("equipment_id", sa.String(length=48), nullable=False),
        sa.Column("alarm_type", sa.String(length=64), nullable=False),
        sa.Column("severity", sa.String(length=24), nullable=False),
        sa.Column("raw_timestamp", sa.String(length=64), nullable=False),
        sa.Column("timestamp_utc", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_duplicate", sa.Boolean(), nullable=False),
        sa.Column("duplicate_count", sa.Integer(), nullable=False),
        sa.Column("quality_flag", sa.String(length=120), nullable=False),
        sa.Column("ingestion_job_id", sa.String(length=36), nullable=False),
        sa.ForeignKeyConstraint(["ingestion_job_id"], ["ingestion_jobs.job_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("alarm_id"),
    )
    op.create_index("ix_raw_equipment_alarms_alarm_id", "raw_equipment_alarms", ["alarm_id"])
    op.create_index("ix_raw_equipment_alarms_equipment_id", "raw_equipment_alarms", ["equipment_id"])
    op.create_index("ix_raw_equipment_alarms_severity", "raw_equipment_alarms", ["severity"])
    op.create_index("ix_raw_equipment_alarms_timestamp_utc", "raw_equipment_alarms", ["timestamp_utc"])

    op.create_table(
        "raw_maintenance_logs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("maintenance_id", sa.String(length=32), nullable=False),
        sa.Column("equipment_id", sa.String(length=48), nullable=False),
        sa.Column("activity", sa.String(length=120), nullable=False),
        sa.Column("raw_timestamp", sa.String(length=64), nullable=False),
        sa.Column("timestamp_utc", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=True),
        sa.Column("is_missing", sa.Boolean(), nullable=False),
        sa.Column("is_duplicate", sa.Boolean(), nullable=False),
        sa.Column("duplicate_count", sa.Integer(), nullable=False),
        sa.Column("quality_flag", sa.String(length=120), nullable=False),
        sa.Column("ingestion_job_id", sa.String(length=36), nullable=False),
        sa.ForeignKeyConstraint(["ingestion_job_id"], ["ingestion_jobs.job_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("maintenance_id"),
    )
    op.create_index("ix_raw_maintenance_logs_maintenance_id", "raw_maintenance_logs", ["maintenance_id"])
    op.create_index("ix_raw_maintenance_logs_equipment_id", "raw_maintenance_logs", ["equipment_id"])
    op.create_index("ix_raw_maintenance_logs_timestamp_utc", "raw_maintenance_logs", ["timestamp_utc"])

    op.create_table(
        "sensor_lab_alignments",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("lab_id", sa.String(length=32), nullable=False),
        sa.Column("sample_id", sa.String(length=48), nullable=False),
        sa.Column("parameter", sa.String(length=48), nullable=False),
        sa.Column("lab_timestamp_utc", sa.DateTime(timezone=True), nullable=True),
        sa.Column("lab_value", sa.Float(), nullable=True),
        sa.Column("lab_unit", sa.String(length=24), nullable=True),
        sa.Column("matched_reading_id", sa.String(length=32), nullable=True),
        sa.Column("matched_sensor_id", sa.String(length=32), nullable=True),
        sa.Column("sensor_timestamp_utc", sa.DateTime(timezone=True), nullable=True),
        sa.Column("sensor_value", sa.Float(), nullable=True),
        sa.Column("sensor_unit", sa.String(length=24), nullable=True),
        sa.Column("time_diff_seconds", sa.Integer(), nullable=True),
        sa.Column("value_diff", sa.Float(), nullable=True),
        sa.Column("match_status", sa.String(length=32), nullable=False),
        sa.Column("window_minutes", sa.Integer(), nullable=False),
        sa.Column("ingestion_job_id", sa.String(length=36), nullable=False),
        sa.ForeignKeyConstraint(["ingestion_job_id"], ["ingestion_jobs.job_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("lab_id"),
    )
    op.create_index("ix_sensor_lab_alignments_lab_id", "sensor_lab_alignments", ["lab_id"])
    op.create_index("ix_sensor_lab_alignments_match_status", "sensor_lab_alignments", ["match_status"])

    op.create_table(
        "quality_exceptions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("exception_key", sa.String(length=120), nullable=False),
        sa.Column("source_dataset", sa.String(length=48), nullable=False),
        sa.Column("record_id", sa.String(length=32), nullable=False),
        sa.Column("parameter", sa.String(length=64), nullable=False),
        sa.Column("observed_value", sa.Float(), nullable=True),
        sa.Column("unit", sa.String(length=24), nullable=True),
        sa.Column("applicable_threshold", sa.String(length=80), nullable=True),
        sa.Column("timestamp_utc", sa.DateTime(timezone=True), nullable=True),
        sa.Column("exception_category", sa.String(length=32), nullable=False),
        sa.Column("exception_type", sa.String(length=32), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("review_status", sa.String(length=24), nullable=False),
        sa.Column("ingestion_job_id", sa.String(length=36), nullable=False),
        sa.ForeignKeyConstraint(["ingestion_job_id"], ["ingestion_jobs.job_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("exception_key"),
    )
    op.create_index("ix_quality_exceptions_source_dataset", "quality_exceptions", ["source_dataset"])
    op.create_index("ix_quality_exceptions_category", "quality_exceptions", ["exception_category"])
    op.create_index("ix_quality_exceptions_type", "quality_exceptions", ["exception_type"])

    op.create_table(
        "processing_audit_logs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("ingestion_job_id", sa.String(length=36), nullable=False),
        sa.Column("stage", sa.String(length=48), nullable=False),
        sa.Column("dataset_name", sa.String(length=48), nullable=False),
        sa.Column("records_in", sa.Integer(), nullable=False),
        sa.Column("records_out", sa.Integer(), nullable=False),
        sa.Column("details_json", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["ingestion_job_id"], ["ingestion_jobs.job_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_processing_audit_logs_job_id", "processing_audit_logs", ["ingestion_job_id"])


def downgrade() -> None:
    op.drop_table("processing_audit_logs")
    op.drop_table("quality_exceptions")
    op.drop_table("sensor_lab_alignments")
    op.drop_table("raw_maintenance_logs")
    op.drop_table("raw_equipment_alarms")
    op.drop_table("raw_chemical_usage")
    op.drop_table("raw_lab_results")
    op.drop_table("raw_sensor_readings")
    op.drop_table("ingestion_jobs")
