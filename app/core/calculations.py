"""Pure, deterministic calculation functions.

This module is the single source of truth for every number the dashboard
reports. It contains NO I/O, NO database access and NO network calls — only
pure functions of their inputs, so each one is trivially unit-testable and
provably correct. Nothing here may ever be produced by an LLM at runtime.

All monetary inputs are plain floats (rupees). All percentages are returned
as numbers where 12.5 means "+12.5%", not 0.125.
"""

from __future__ import annotations

from typing import Optional

# Issue-size bands in crore (₹Cr), per the build spec.
_SIZE_BANDS = (
    (100.0, "<100Cr"),
    (500.0, "100-500Cr"),
    (1000.0, "500-1000Cr"),
)
_SIZE_BAND_TOP = "1000Cr+"


def pct_change(from_price: Optional[float], to_price: Optional[float]) -> Optional[float]:
    """Percentage change from ``from_price`` to ``to_price``.

    Returns ``None`` when either input is missing or the base price is zero
    (division would be undefined). A +50% move returns ``50.0``.
    """
    if from_price is None or to_price is None:
        return None
    if from_price == 0:
        return None
    return (to_price - from_price) / from_price * 100.0


def benchmark_adjusted(
    stock_pct: Optional[float], benchmark_pct: Optional[float]
) -> Optional[float]:
    """Return the stock's outperformance over its benchmark, in points.

    ``benchmark_adjusted(12.0, 2.0) == 10.0`` — the IPO beat the index by 10
    points over the same window. Returns ``None`` if either side is unknown.
    """
    if stock_pct is None or benchmark_pct is None:
        return None
    return stock_pct - benchmark_pct


def issue_size_band(total_cr: Optional[float]) -> Optional[str]:
    """Classify a total issue size (in ₹ crore) into a filter band."""
    if total_cr is None or total_cr < 0:
        return None
    for ceiling, label in _SIZE_BANDS:
        if total_cr < ceiling:
            return label
    return _SIZE_BAND_TOP


def listing_gain(issue_price: Optional[float], listing_open: Optional[float]) -> Optional[float]:
    """Listing-day pop: % change of the opening print vs the issue price."""
    return pct_change(issue_price, listing_open)


def subscription_multiple(
    shares_bid_for: Optional[float], shares_offered: Optional[float]
) -> Optional[float]:
    """Times-subscribed = shares bid for / shares offered to that category.

    Returns ``None`` when data is missing or nothing was offered.
    """
    if shares_bid_for is None or shares_offered is None:
        return None
    if shares_offered == 0:
        return None
    return shares_bid_for / shares_offered


def clamp_round(value: Optional[float], digits: int = 2) -> Optional[float]:
    """Round for display, passing ``None`` through unchanged."""
    if value is None:
        return None
    return round(value, digits)


# --- Aggregation helpers (used by the analytics layer) ---------------------
# These ignore missing values rather than letting a single None poison a whole
# average, and return None for an empty set instead of raising.


def _present(values):
    return [v for v in values if v is not None]


def mean_or_none(values, digits: int = 2) -> Optional[float]:
    """Mean of the non-None values, or None if there are none."""
    present = _present(values)
    if not present:
        return None
    return round(sum(present) / len(present), digits)


def median_or_none(values, digits: int = 2) -> Optional[float]:
    """Median of the non-None values, or None if there are none."""
    present = sorted(_present(values))
    n = len(present)
    if n == 0:
        return None
    mid = n // 2
    if n % 2:
        return round(present[mid], digits)
    return round((present[mid - 1] + present[mid]) / 2, digits)


def pct_positive(values, digits: int = 1) -> Optional[float]:
    """Percentage of the non-None values that are strictly greater than zero."""
    present = _present(values)
    if not present:
        return None
    wins = sum(1 for v in present if v > 0)
    return round(wins / len(present) * 100.0, digits)


def top_level_sector(sector: Optional[str]) -> str:
    """Collapse 'Financials / Fintech' -> 'Financials' for sector rollups."""
    if not sector:
        return "Uncategorised"
    return sector.split("/")[0].strip()
