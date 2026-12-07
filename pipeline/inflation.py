"""Inflation-adjustment helpers for comparing dollar values across periods.

STATUS: proposal implemented as pure functions with unit tests. NOT yet called by build_data.py, so no
published figure changes. See analysis/INFLATION_ADJUSTMENT.md for the method, its sources and the
decisions still needed.

These functions contain NO price-index values. The index values (annual averages of a CPI series) must be
retrieved from the Bureau of Labor Statistics at run time, recorded in meta.json with the retrieval date, and
passed in. If they cannot be retrieved, real-dollar columns should be omitted, never guessed or set to zero.
"""
import math

import numpy as np


def adjustment_factor(cpi_target_year, cpi_source_year):
    """Multiplier that converts dollars of the source year into dollars of the target year.

    factor = CPI(target year) / CPI(source year), using annual-average values of the SAME index series.
    """
    for name, v in (("cpi_target_year", cpi_target_year), ("cpi_source_year", cpi_source_year)):
        if v is None or not math.isfinite(float(v)) or float(v) <= 0:
            raise ValueError(f"{name} must be a positive, finite number (got {v!r})")
    return float(cpi_target_year) / float(cpi_source_year)


def to_target_dollars(values, factor):
    """Convert source-year dollar values to target-year dollars. Missing values stay missing."""
    if not math.isfinite(float(factor)) or float(factor) <= 0:
        raise ValueError(f"factor must be positive and finite (got {factor!r})")
    return values * float(factor)


def pct_change(new, old):
    """Percent change new vs old; undefined (NaN) where old is missing or not positive."""
    new = np.asarray(new, dtype=float) if not hasattr(new, "where") else new
    old_s = old.where(old > 0) if hasattr(old, "where") else np.where(np.asarray(old, dtype=float) > 0, old, np.nan)
    return (new / old_s - 1) * 100


def real_pct_change(new_value, old_value, factor):
    """Percent change in purchasing power between two periods.

    new_value is already in target-year dollars; old_value is in source-year dollars; factor converts
    source -> target. Equivalent to ((1 + nominal_change) / factor - 1) * 100.
    """
    return pct_change(new_value, to_target_dollars(old_value, factor))
