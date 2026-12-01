export interface DatasetStat {
  total_rows_read: number;
  canonical_rows: number;
  exact_duplicates_removed_from_canonical?: number;
  missing_values?: number;
  invalid_measurements?: number;
  unit_failures?: number;
  threshold_violations?: number;
  unmatched_samples?: number;
}

export interface AlignmentSummary {
  total_lab_records: number;
  window_minutes: number;
  match_percentage: number;
  MATCHED: number;
  UNMATCHED_SAMPLE: number;
  NO_WINDOW_MATCH: number;
  UNIT_MISMATCH: number;
  SKIPPED_INVALID_LAB: number;
}

export interface QualitySummaryResponse {
  job_id?: string;
  status?: string;
  data_quality_metrics?: {
    total_records_ingested: number;
    total_canonical_records: number;
    total_canonical_cells?: number;
    total_missing_values?: number;
    data_completeness_percentage: number;
    cell_completeness_percentage?: number;
    invalid_and_rejected_count: number;
    duplicate_record_count: number;
    unit_validation_failures: number;
    unit_conversions_count?: number;
    unit_conversions_by_dataset?: Record<string, number>;
    sensor_lab_matching: AlignmentSummary;
  };
  process_performance_metrics?: {
    threshold_exception_count: number;
    note: string;
  };
  interpretation?: string;
}

export interface ExceptionItem {
  id: number;
  source_dataset: string;
  record_id: string;
  parameter: string;
  observed_value: number | null;
  unit: string | null;
  applicable_threshold: string | null;
  timestamp_utc: string | null;
  exception_category: string;
  exception_type: string;
  reason: string;
}

export interface AlignmentItem {
  lab_id: string;
  sample_id: string;
  parameter: string;
  lab_timestamp_utc: string | null;
  lab_value: number | null;
  lab_unit: string | null;
  matched_reading_id: string | null;
  matched_sensor_id: string | null;
  sensor_timestamp_utc: string | null;
  sensor_value: number | null;
  sensor_unit: string | null;
  time_diff_seconds: number | null;
  value_diff: number | null;
  match_status: string;
  window_minutes: number;
}

export interface PipelineJob {
  job_id: string;
  status: string;
  started_at: string;
  completed_at: string | null;
  datasets_processed: number;
  total_rows_loaded: number;
  total_rows_rejected: number;
  error_message: string | null;
}

export interface AuditLogItem {
  id: number;
  ingestion_job_id: string;
  stage: string;
  dataset_name: string;
  records_in: number;
  records_out: number;
  details: Record<string, unknown> | null;
  created_at: string;
}

export type DatasetKey =
  | "sensor_readings"
  | "lab_results"
  | "chemical_usage"
  | "equipment_alarms"
  | "maintenance_logs";

export interface RawRecordItem {
  id: number;
  reading_id?: string;
  lab_id?: string;
  usage_id?: string;
  alarm_id?: string;
  maintenance_id?: string;
  sensor_id?: string;
  sample_id?: string;
  chemical_name?: string;
  equipment_id?: string;
  alarm_type?: string;
  severity?: string;
  activity?: string;
  status?: string;
  parameter?: string;
  raw_timestamp: string;
  timestamp_utc: string | null;
  raw_value?: number | null;
  raw_quantity?: number | null;
  raw_unit?: string | null;
  normalized_value?: number | null;
  normalized_quantity?: number | null;
  normalized_unit?: string | null;
  is_missing?: boolean;
  is_duplicate?: boolean;
  duplicate_count?: number;
  is_invalid?: boolean;
  unit_valid?: boolean;
  quality_flag: string;
}
