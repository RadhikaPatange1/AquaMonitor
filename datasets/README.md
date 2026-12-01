# AquaMonitor Phase 01 — Synthetic Datasets

## Reproducibility
- Generator script: `datasets/generate_datasets.py`
- Validation script: `datasets/validate_datasets.py`
- Random seed: `42` (`numpy.random.default_rng(42)`)
- Simulated facility: **AquaMonitor Central Water Treatment Plant (`WTP-01`)** over a 30-day window (`2026-09-01` to `2026-09-30`).

## Datasets Generated (`datasets/raw/`)
1. `sensor_readings.csv` (10,000 rows): `reading_id`, `sensor_id`, `timestamp`, `parameter`, `value`, `unit`
2. `lab_results.csv` (1,000 rows): `lab_id`, `sample_id`, `timestamp`, `parameter`, `value`, `unit`
3. `chemical_usage.csv` (500 rows): `usage_id`, `chemical_name`, `quantity`, `unit`, `timestamp`
4. `equipment_alarms.csv` (200 rows): `alarm_id`, `equipment_id`, `alarm_type`, `severity`, `timestamp`
5. `maintenance_logs.csv` (100 rows): `maintenance_id`, `equipment_id`, `activity`, `timestamp`, `status`

## Deliberate Data Quality Scenarios
- **Missing values**: Preserved as empty/NaN (never replaced with zero).
- **Duplicate rows**: Exact duplicate rows retained inside target counts.
- **Invalid measurements**: Out-of-bounds physical values (e.g., negative turbidity/chlorine/flow/quantity, pH outside 0–14) retained and flagged in validation reports.
- **Inconsistent timestamp formats**: Mix of ISO-8601 UTC, space-separated, US 12-hour, and day-first formats.
- **Distinct measurement units**: Both `NTU` and `FNU` for turbidity (kept distinct, not assumed interchangeable), `C`/`F` for temperature, `m3/h`/`L/s` for flow rate, and `kg`/`L`/`g` for chemical usage.
- **Unmatched lab samples**: ~5% `SMP-UNMATCHED-*` identifiers in `lab_results.csv`.
- **Alarm-maintenance linkage**: Maintenance logs reference coherent `equipment_id` values following high/critical alarms.
