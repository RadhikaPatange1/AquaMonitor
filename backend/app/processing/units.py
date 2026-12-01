"""Centralized unit validation and technically justified normalization."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class UnitNormalizationResult:
    valid: bool
    normalized_value: float | None
    normalized_unit: str | None
    converted: bool
    reason: str | None = None


SUPPORTED_PARAMETER_UNITS: dict[str, set[str]] = {
    "pH": {"pH"},
    "Turbidity": {"NTU", "FNU"},
    "Chlorine residual": {"mg/L"},
    "Temperature": {"C", "F"},
    "Flow rate": {"m3/h", "L/s"},
    "Chemical usage": {"kg", "g", "L"},
}


def normalize_measurement(
    parameter: str, value: float | None, unit: str | None
) -> UnitNormalizationResult:
    """
    Validate parameter-unit compatibility and apply only documented conversions.
    IMPORTANT: NTU and FNU are intentionally kept distinct (no cross-conversion).
    Chemical mass (kg/g) and volume (L) are also kept distinct.
    """
    if unit is None or not str(unit).strip():
        return UnitNormalizationResult(
            valid=False,
            normalized_value=None,
            normalized_unit=None,
            converted=False,
            reason="Missing unit",
        )

    clean_unit = str(unit).strip()
    allowed = SUPPORTED_PARAMETER_UNITS.get(parameter)
    if allowed is None or clean_unit not in allowed:
        return UnitNormalizationResult(
            valid=False,
            normalized_value=None,
            normalized_unit=None,
            converted=False,
            reason=f"Unsupported unit '{clean_unit}' for parameter '{parameter}'",
        )

    if value is None:
        # Unit is valid even if measurement value is missing; preserve target unit.
        target_unit = _target_unit(parameter, clean_unit)
        return UnitNormalizationResult(
            valid=True,
            normalized_value=None,
            normalized_unit=target_unit,
            converted=False,
        )

    if parameter == "Temperature" and clean_unit == "F":
        celsius = round((value - 32.0) * (5.0 / 9.0), 3)
        return UnitNormalizationResult(
            valid=True,
            normalized_value=celsius,
            normalized_unit="C",
            converted=True,
        )

    if parameter == "Flow rate" and clean_unit == "L/s":
        m3h = round(value * 3.6, 3)
        return UnitNormalizationResult(
            valid=True,
            normalized_value=m3h,
            normalized_unit="m3/h",
            converted=True,
        )

    if parameter == "Chemical usage" and clean_unit == "g":
        kg = round(value / 1000.0, 4)
        return UnitNormalizationResult(
            valid=True,
            normalized_value=kg,
            normalized_unit="kg",
            converted=True,
        )

    return UnitNormalizationResult(
        valid=True,
        normalized_value=round(float(value), 4),
        normalized_unit=clean_unit,
        converted=False,
    )


def _target_unit(parameter: str, clean_unit: str) -> str:
    if parameter == "Temperature":
        return "C"
    if parameter == "Flow rate":
        return "m3/h"
    if parameter == "Chemical usage" and clean_unit == "g":
        return "kg"
    return clean_unit
