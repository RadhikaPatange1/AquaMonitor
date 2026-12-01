export interface ParameterAverage {
  parameter: string;
  unit: string;
  count: number;
  average: number | null;
  min_value: number | null;
  max_value: number | null;
}

export interface OverviewResponse {
  date_range: {
    start_date: string | null;
    end_date: string | null;
    available_min_date: string | null;
    available_max_date: string | null;
  };
  active_parameter_filter: string;
  total_sensor_readings: number;
  averages_by_parameter_unit: ParameterAverage[];
  completeness: {
    primary_value_completeness_pct: number | null;
    cell_level_completeness_pct: number | null;
    total_canonical_records: number | null;
    total_missing_values: number | null;
  };
  last_updated: string | null;
}

export interface TrendPoint {
  date: string;
  avg: number;
  min: number;
  max: number;
  count: number;
  unit: string;
}

export interface WaterQualityTrendsResponse {
  series: {
    turbidity_ntu: TrendPoint[];
    turbidity_fnu: TrendPoint[];
    ph: TrendPoint[];
    temperature: TrendPoint[];
    flow_rate: TrendPoint[];
    chlorine_residual: TrendPoint[];
  };
}

export interface SensorAnalyticsResponse {
  sensors: {
    sensor_id: string;
    parameter: string;
    unit: string;
    total_readings: number;
    valid_readings: number;
    missing_count: number;
    invalid_count: number;
    availability_pct: number;
    avg_value: number | null;
  }[];
  parameter_distribution: {
    label: string;
    parameter: string;
    unit: string;
    count: number;
  }[];
  daily_volume: {
    date: string;
    total_readings: number;
    valid_readings: number;
  }[];
}

export interface ChemicalConsumptionResponse {
  by_chemical_unit: {
    chemical_name: string;
    unit: string;
    event_count: number;
    total_quantity: number;
    avg_quantity: number;
  }[];
  daily_trends: {
    date: string;
    kg: number;
    L: number;
  }[];
  unit_totals: {
    unit: string;
    event_count: number;
    total_quantity: number;
  }[];
  note: string;
}

export interface EquipmentAlarmsResponse {
  total_alarms: number;
  severity_distribution: { severity: string; count: number }[];
  by_equipment: { equipment_id: string; count: number }[];
  daily_alarms: { date: string; count: number }[];
  maintenance_summary: {
    total_logs: number;
    by_status: { status: string; count: number }[];
  };
}

export interface DataQualityResponse {
  completeness: {
    primary_value_completeness_pct: number | null;
    cell_level_completeness_pct: number | null;
    total_canonical_records: number | null;
    total_canonical_cells: number | null;
    total_missing_values: number | null;
  };
  counts: {
    total_records_ingested: number | null;
    duplicate_record_count: number | null;
    invalid_and_rejected_count: number | null;
    unit_validation_failures: number | null;
    threshold_exception_count: number | null;
  };
  exceptions_breakdown: { category: string; type: string; count: number }[];
  sensor_lab_alignment: { status: string; count: number }[];
}

export interface ProcessCorrelationResponse {
  daily_correlation: {
    date: string;
    alarms_count: number;
    maintenance_count: number;
    threshold_breaches: number;
    avg_turbidity_ntu: number | null;
  }[];
  equipment_correlation: {
    equipment_id: string;
    alarm_count: number;
    high_critical_alarms: number;
    maintenance_count: number;
  }[];
  methodology_note: string;
}
