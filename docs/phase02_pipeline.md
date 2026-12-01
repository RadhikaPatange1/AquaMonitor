# AquaMonitor — Phase 02 Data Engineering Pipeline Documentation

## 1. Raw Dataset Schemas (`datasets/raw/`)
1. `sensor_readings.csv` (`10,000` rows): `reading_id`, `sensor_id`, `timestamp`, `parameter`, `value`, `unit`
2. `lab_results.csv` (`1,000` rows): `lab_id`, `sample_id`, `timestamp`, `parameter`, `value`, `unit`
3. `chemical_usage.csv` (`500` rows): `usage_id`, `chemical_name`, `quantity`, `unit`, `timestamp`
4. `equipment_alarms.csv` (`200` rows): `alarm_id`, `equipment_id`, `alarm_type`, `severity`, `timestamp`
5. `maintenance_logs.csv` (`100` rows): `maintenance_id`, `equipment_id`, `activity`, `timestamp`, `status`

All raw CSVs remain unmodified and mounted read-only (`/app/datasets:ro`).

## 2. Cleaning & Timestamp Standardization
- **Timestamps**: Parsed in explicit priority order (`%Y-%m-%dT%H:%M:%SZ`, `%Y-%m-%d %H:%M:%S`, `%m/%d/%Y %I:%M %p`, `%d-%m-%Y %H:%M`) into UTC (`timestamp_utc`), preserving `raw_timestamp`.
- **Missing Values**: Preserved as `NULL` (`is_missing = true`); never filled with `0`.
- **Duplicates**: Exact and ID duplicates are consolidated into canonical rows (`ON CONFLICT DO UPDATE` by business ID) while preserving `duplicate_count` and logging `DUPLICATE_RECORD` exceptions.
- **Invalid Measurements**: Physically impossible values (e.g., `pH < 0` or `> 14`, negative turbidity/chlorine/flow/quantity, `Temperature < -50 C`) are flagged `INVALID_MEASUREMENT` with `normalized_value = NULL` while preserving `raw_value`.

## 3. Unit Normalization Rules (`app/processing/units.py`)
- `Temperature`: `F` → `C` via `(F - 32) * 5/9`.
- `Flow rate`: `L/s` → `m3/h` via `L/s * 3.6`.
- `Chemical usage`: `g` → `kg` via `g / 1000`; `L` remains `L` (volume is not converted to mass without chemical density).
- `Turbidity`: `NTU` and `FNU` are **kept strictly distinct** and never cross-converted.

## 4. Laboratory-to-Sensor Alignment (`app/processing/alignment.py`)
- Explicit `SMP-UNMATCHED-*` samples are classified `UNMATCHED_SAMPLE`.
- Valid lab records are matched to the closest valid sensor reading of the **same parameter and same normalized unit** within `±60 minutes` (`3600s`).
- If only a different unit (e.g., `NTU` vs `FNU`) exists in the window, it is marked `UNIT_MISMATCH`.

## 5. Demonstration Thresholds (`app/processing/thresholds.py`)
Used solely for demonstration monitoring (not statutory standards):
- `pH`: `6.5 – 8.5`
- `Turbidity`: `<= 1.0 NTU/FNU`
- `Chlorine residual`: `0.2 – 4.0 mg/L`
- `Temperature`: `5.0 – 35.0 C`
- `Flow rate`: `500.0 – 3500.0 m3/h`

## 6. Database Schema (`0002_phase02_pipeline_schema`)
Added 9 tables: `ingestion_jobs`, `raw_sensor_readings`, `raw_lab_results`, `raw_chemical_usage`, `raw_equipment_alarms`, `raw_maintenance_logs`, `sensor_lab_alignments`, `quality_exceptions`, `processing_audit_logs`.

## 7. API Endpoints (`/api/pipeline/*`)
- `POST /api/pipeline/run`
- `GET /api/pipeline/status`
- `GET /api/pipeline/history`
- `GET /api/pipeline/datasets`
- `GET /api/pipeline/quality-summary`
- `GET /api/pipeline/exceptions` (paginated, filterable)
- `GET /api/pipeline/records/{dataset}` (paginated)
- `GET /api/pipeline/alignment` (paginated)
