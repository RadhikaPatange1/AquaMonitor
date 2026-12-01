# AquaMonitor Phase 01 — Dataset Validation Summary

- **Generated At**: `2026-11-26T15:33:45.271993+00:00`
- **Overall Schema & Count Status**: **PASS**

## Dataset Overview

| Dataset | Records | Expected | Columns OK | Missing Cells | Exact Duplicates | Invalid Measurements | Unparseable Timestamps |
|---|---:|---:|:---:|---:|---:|---:|---:|
| `sensor_readings.csv` | 10,000 | 10,000 | PASS | 252 | 50 | 97 | 0 |
| `lab_results.csv` | 1,000 | 1,000 | PASS | 14 | 10 | 7 | 0 |
| `chemical_usage.csv` | 500 | 500 | PASS | 10 | 5 | 4 | 0 |
| `equipment_alarms.csv` | 200 | 200 | PASS | 0 | 3 | 0 | 0 |
| `maintenance_logs.csv` | 100 | 100 | PASS | 3 | 2 | 0 | 0 |

## Unit Distributions & Quality Notes

- **`sensor_readings.csv` units**: `mg/L`: 2002, `pH`: 1996, `C`: 1623, `m3/h`: 1601, `NTU`: 1500, `FNU`: 498, `L/s`: 405, `F`: 375
- **`lab_results.csv` units**: `pH`: 253, `mg/L`: 250, `C`: 206, `NTU`: 177, `FNU`: 73, `F`: 41
- **`lab_results.csv` unmatched lab samples**: 39
- **`chemical_usage.csv` units**: `kg`: 348, `L`: 129, `g`: 23

## Referential Relationship Check

- Equipment IDs in alarms: `8`
- Equipment IDs in maintenance logs: `8`
- All maintenance equipment IDs present in alarms: `True`
