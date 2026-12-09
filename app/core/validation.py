"""Record-level data validation — the integrity layer.

Pure, tested functions that check one IPO record for internal consistency and
return a list of human-readable issues. The seed/refresh pipeline runs these
and stores any issues on the record's ``needs_review`` field, so questionable
data is *visible in the UI* rather than silently trusted.

The most important check is the issue-price cross-check: the hand-entered issue
price is validated against the ACTUAL listing-day price fetched from yfinance.
An implausible listing gain almost always means a wrong issue price.
"""

from __future__ import annotations

from typing import Optional

# A listing gain outside this range is treated as an outlier to verify.
# Real Indian IPOs have listed anywhere from ~-40% to ~+160%; we allow headroom.
LISTING_GAIN_LOW = -45.0
LISTING_GAIN_HIGH = 210.0


def validate_record(rec: dict) -> list[str]:
    """Return a list of data-quality issues for one record (empty = clean).

    Expected keys (all optional except where checked): issue_price,
    issue_size_cr, open_date, close_date, listing_date, price_band_min,
    price_band_max, listing_gain (listing-day % vs issue, from live prices),
    has_prices (bool).
    """
    issues: list[str] = []

    ip = rec.get("issue_price")
    if ip is None or ip <= 0:
        issues.append("issue price is missing or non-positive")

    sz = rec.get("issue_size_cr")
    if sz is not None and sz <= 0:
        issues.append("issue size is non-positive")

    od, cd, ld = rec.get("open_date"), rec.get("close_date"), rec.get("listing_date")
    if od and cd and od > cd:
        issues.append("open date is after close date")
    if cd and ld and cd > ld:
        issues.append("close date is after listing date")

    bmin, bmax = rec.get("price_band_min"), rec.get("price_band_max")
    if bmin and bmax and bmin > bmax:
        issues.append("price band min is above max")
    if ip and bmin and bmax and not (bmin <= ip <= bmax):
        issues.append("issue price falls outside the stated price band")

    # The key cross-check: issue price vs. the real listing-day price.
    lg = rec.get("listing_gain")
    if lg is not None and (lg < LISTING_GAIN_LOW or lg > LISTING_GAIN_HIGH):
        issues.append(
            f"listing gain {lg:+.0f}% is an outlier — verify the issue price"
        )

    if rec.get("has_prices") is False:
        issues.append("no live price data available for this ticker")

    return issues


def confidence(rec: dict) -> str:
    """Coarse confidence label for a record: 'high' | 'review' | 'low'."""
    if rec.get("has_prices") is False:
        return "low"
    return "review" if validate_record(rec) else "high"
