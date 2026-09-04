"""Current fundamentals snapshot via yfinance ``.info``.

IMPORTANT: these are *current* fundamentals (today's trailing P/E, RoE, etc.),
not the at-issue figures the build spec ultimately wants for correlating
financials with IPO outcome. At-issue fundamentals come from the DRHP/RHP and
are the ingestion agent's job in Phase 4. Everything here is clearly stored in
``current_*`` fields so the two are never confused.

Defensive by design: any missing field or failed lookup yields None rather than
raising, so enrichment never breaks a seed run.
"""

from __future__ import annotations

import logging
from typing import Optional

logger = logging.getLogger(__name__)


def _num(value) -> Optional[float]:
    try:
        if value is None:
            return None
        f = float(value)
        # yfinance uses very large sentinels / inf for missing ratios sometimes.
        if f != f or abs(f) == float("inf"):
            return None
        return f
    except (TypeError, ValueError):
        return None


def fetch_fundamentals(ticker: str) -> dict:
    """Return a dict of current fundamentals for one ticker (all keys, None-safe)."""
    blank = {
        "market_cap_cr": None,
        "current_pe": None,
        "current_pb": None,
        "current_roe": None,
        "current_de": None,
        "high_52w": None,
        "low_52w": None,
        "dividend_yield": None,
        "yahoo_sector": None,
        "yahoo_industry": None,
    }
    try:
        import yfinance as yf
    except ImportError:  # pragma: no cover
        return blank

    try:
        info = yf.Ticker(ticker).info or {}
    except Exception as exc:  # network / parse errors: degrade
        logger.warning("Fundamentals fetch failed for %s: %s", ticker, exc)
        return blank

    mcap = _num(info.get("marketCap"))
    roe = _num(info.get("returnOnEquity"))
    de = _num(info.get("debtToEquity"))
    dy = _num(info.get("dividendYield"))
    return {
        # Yahoo market cap is in rupees; store in ₹ crore (1 Cr = 10^7).
        "market_cap_cr": round(mcap / 1e7, 1) if mcap else None,
        "current_pe": _num(info.get("trailingPE")),
        "current_pb": _num(info.get("priceToBook")),
        # returnOnEquity comes as a fraction (0.18 -> 18%).
        "current_roe": round(roe * 100.0, 2) if roe is not None else None,
        # debtToEquity comes as a percentage-style number (e.g. 42.5).
        "current_de": round(de / 100.0, 2) if de is not None else None,
        "high_52w": _num(info.get("fiftyTwoWeekHigh")),
        "low_52w": _num(info.get("fiftyTwoWeekLow")),
        # dividendYield may be fraction or percent depending on yfinance version.
        "dividend_yield": round(dy * 100.0, 2) if dy is not None and dy < 1 else dy,
        "yahoo_sector": info.get("sector"),
        "yahoo_industry": info.get("industry"),
    }
