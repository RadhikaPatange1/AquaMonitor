export interface ReviewOverview {
  date_range: {
    start_date: string | null;
    end_date: string | null;
    available_min_date: string | null;
    available_max_date: string | null;
  };
  active_parameter_filter: string;
  review_counts: {
    total_findings: number;
    high_priority_findings: number;
    affected_time_periods: number;
    repeated_violation_periods: number;
    sensor_lab_unmatched_observations: number;
    review_required_records: number;
    threshold_violations: number;
  };
  summary_measures: {
    data_completeness_pct: number | null;
    cell_completeness_pct: number | null;
    sensor_lab_alignment_pct: number;
    sensor_lab_matched_count: number;
    sensor_lab_total_count: number;
    threshold_exception_count: number;
    threshold_exception_rate_pct: number;
    valid_sensor_readings_in_scope: number;
  };
  alignment_breakdown: Record<string, number>;
  threshold_policy_note: string;
}

export interface ReviewSummaryResponse {
  overview: ReviewOverview;
  interpretation: string;
  observations: string[];
  possible_explanations: string[];
  data_limitations: string[];
}

export interface ReviewFinding {
  finding_id: string;
  source_type: string;
  category: string;
  title: string;
  description: string;
  severity: "HIGH" | "MEDIUM" | "LOW";
  first_observed_at: string | null;
  last_observed_at: string | null;
  parameter: string;
  unit: string | null;
  supporting_record_ids: string[];
  observed_values: (number | null)[];
  configured_threshold: string | null;
  threshold_type: string;
  source_dataset: string;
  recommended_investigation: string;
}

export interface TimePeriodItem {
  period_id: string;
  parameter: string;
  start_time: string | null;
  end_time: string | null;
  total_records: number;
  threshold_violations: number;
  data_quality_issues: number;
  pattern_type: "REPEATED_VIOLATION" | "ISOLATED_OBSERVATION";
  severity: "HIGH" | "MEDIUM" | "LOW";
  supporting_record_ids: string[];
  summary: string;
}

export interface AlignmentContext {
  link_type:
    | "CONFIRMED_MATCH"
    | "NEARBY_UNMATCHED_CANDIDATE"
    | "NO_CONFIRMED_MATCH"
    | "NO_RELATED_OBSERVATION";
  match_status?: string | null;
  lab_id?: string | null;
  sample_id?: string | null;
  matched_reading_id?: string | null;
  matched_sensor_id?: string | null;
  lab_value?: number | null;
  lab_unit?: string | null;
  sensor_value?: number | null;
  sensor_unit?: string | null;
  time_diff_seconds?: number | null;
  value_diff?: number | null;
  window_minutes?: number | null;
  note: string;
}

export interface EvidenceDetailResponse {
  finding: ReviewFinding;
  exception_record: Record<string, unknown> | null;
  alignment_record: Record<string, unknown> | null;
  alignment_context?: AlignmentContext | null;
  source_record: Record<string, unknown> | null;
  explanation: string;
}
