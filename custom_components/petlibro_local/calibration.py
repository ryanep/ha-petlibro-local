"""Local reservoir measurement calculations."""

import math
from typing import Any

from .const import RESERVOIR_CAPACITY_ML


def valid_weight(value: Any) -> float | None:
    """Return a nonnegative finite measurement in grams."""
    if not isinstance(value, int | float) or isinstance(value, bool):
        return None
    try:
        weight = float(value)
    except OverflowError:
        return None
    if not math.isfinite(weight) or weight < 0:
        return None
    return weight


def calibrated_volume(weight: float, empty: float, full: float) -> float:
    """Interpolate volume between the two reference measurements."""
    fraction = (weight - empty) / (full - empty)
    return round(max(0, min(1, fraction)) * RESERVOIR_CAPACITY_ML, 1)
