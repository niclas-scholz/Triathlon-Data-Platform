"""Shared display formatting."""

from __future__ import annotations

import math
from typing import Any


def format_duration(value: Any) -> str:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return "—"
    total_minutes = round(float(value) / 60)
    hours, minutes = divmod(total_minutes, 60)
    return f"{hours:02d}:{minutes:02d}"
