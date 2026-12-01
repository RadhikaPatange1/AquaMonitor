"""Timestamp parsing and UTC standardization utilities."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Tuple

import pandas as pd

EXPLICIT_FORMATS: list[tuple[str, str]] = [
    ("%Y-%m-%dT%H:%M:%SZ", "iso_8601_utc"),
    ("%Y-%m-%d %H:%M:%S", "space_datetime"),
    ("%m/%d/%Y %I:%M %p", "us_slash_12h"),
    ("%d-%m-%Y %H:%M", "day_first_dash"),
]


def parse_timestamp_utc(raw_value: object) -> Tuple[datetime | None, str]:
    """
    Parse a raw timestamp string into a timezone-aware UTC datetime.
    Returns (datetime_utc, format_label). Returns (None, 'unparseable') on failure.
    """
    if raw_value is None or (isinstance(raw_value, float) and pd.isna(raw_value)):
        return None, "missing"

    text = str(raw_value).strip()
    if not text:
        return None, "missing"

    for fmt, label in EXPLICIT_FORMATS:
        try:
            dt = datetime.strptime(text, fmt)
            return dt.replace(tzinfo=timezone.utc), label
        except ValueError:
            continue

    try:
        parsed = pd.to_datetime(text, utc=True, errors="raise")
        return parsed.to_pydatetime(), "fallback_parsed"
    except Exception:
        return None, "unparseable"
