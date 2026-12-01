"""
Physical validity bounds and configurable demonstration operational thresholds.
NOTE: Operational thresholds below are demonstration limits for WTP-01 monitoring
and are not represented as official statutory/regulatory standards.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ThresholdSpec:
    low: float
    high: float
    unit: str
    label: str


PHYSICAL_BOUNDS: dict[str, tuple[float, float]] = {
    "pH": (0.0, 14.0),
    "Turbidity": (0.0, 1000.0),
    "Chlorine residual": (0.0, 50.0),
    "Temperature": (-50.0, 100.0),
    "Flow rate": (0.0, 50000.0),
    "Chemical usage": (0.0, 100000.0),
}

DEMO_OPERATIONAL_THRESHOLDS: dict[str, ThresholdSpec] = {
    "pH": ThresholdSpec(6.5, 8.5, "pH", "Demo target pH 6.5–8.5"),
    "Turbidity": ThresholdSpec(0.0, 1.0, "NTU/FNU", "Demo target turbidity <= 1.0"),
    "Chlorine residual": ThresholdSpec(
        0.2, 4.0, "mg/L", "Demo target chlorine residual 0.2–4.0 mg/L"
    ),
    "Temperature": ThresholdSpec(5.0, 35.0, "C", "Demo target temperature 5.0–35.0 C"),
    "Flow rate": ThresholdSpec(500.0, 3500.0, "m3/h", "Demo target flow 500–3500 m3/h"),
}


def is_physically_valid(parameter: str, normalized_value: float | None) -> bool:
    """Return True if value is within physical bounds (or None)."""
    if normalized_value is None:
        return True
    bounds = PHYSICAL_BOUNDS.get(parameter)
    if bounds is None:
        return True
    return bounds[0] <= normalized_value <= bounds[1]


def check_operational_threshold(
    parameter: str, normalized_value: float | None
) -> ThresholdSpec | None:
    """Return ThresholdSpec if a physically valid measurement breaches demo limits."""
    if normalized_value is None:
        return None
    if not is_physically_valid(parameter, normalized_value):
        return None
    spec = DEMO_OPERATIONAL_THRESHOLDS.get(parameter)
    if spec is None:
        return None
    if normalized_value < spec.low or normalized_value > spec.high:
        return spec
    return None
