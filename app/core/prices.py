"""Post-listing price checkpoints via yfinance.

This is the only network-touching part of the core. It is deliberately
defensive: a failed or empty fetch returns an empty result and never raises
into the app. The pure maths lives in ``calculations``; this module only
*sources* prices and hands them to those functions.
"""

from __future__ import annotations

import logging
from datetime import date, datetime, timedelta
from typing import Optional

from app.core import calculations as calc

logger = logging.getLogger(__name__)

# Checkpoint label -> trading-day offset from the listing day (0 = listing day).
# Calendar windows (1M/6M/1Y) are handled separately below.
_DAY_OFFSETS = {
    "day_5": 5,
    "day_10": 10,
}
_MONTH_WINDOWS = {
    "month_1": 30,
    "month_6": 182,
    "year_1": 365,
}


def split_factor_since(splits, listing_date: date) -> float:
    """Product of all split/bonus ratios recorded after ``listing_date``.

    ``splits`` is a yfinance splits Series (date-indexed ratios). A 5:1 bonus
    is recorded by Yahoo as a 6.0 ratio. Returns 1.0 when there are none, so
    the issue price is left untouched for IPOs that never split.
    """
    factor = 1.0
    if splits is None or len(splits) == 0:
        return factor
    for ts, ratio in splits.items():
        try:
            when = ts.date()
        except AttributeError:
            continue
        if when > listing_date and ratio:
            factor *= float(ratio)
    return factor


def _adjust_issue_price(tk, issue_price: float, listing_date: date) -> float:
    """Restate the nominal issue price onto the split-adjusted price basis."""
    try:
        factor = split_factor_since(tk.splits, listing_date)
    except Exception:  # splits unavailable: fall back to nominal
        return issue_price
    return issue_price / factor if factor else issue_price


def _nearest_on_or_after(hist, target: date):
    """First row whose index date is >= target; None if none exist."""
    for ts, row in hist.iterrows():
        if ts.date() >= target:
            return ts.date(), float(row["Close"])
    return None


def fetch_checkpoints(
    ticker: str,
    issue_price: float,
    listing_date: date,
    benchmark_ticker: str = "^NSEI",
) -> dict:
    """Return the cached-shape checkpoint dict for one IPO.

    On any failure returns ``{}`` — the caller treats an empty dict as
    "price data unavailable" rather than crashing.
    """
    try:
        import yfinance as yf
    except ImportError:  # pragma: no cover - yfinance is a hard dependency
        logger.warning("yfinance not installed; skipping price fetch")
        return {}

    try:
        end = datetime.now().date() + timedelta(days=1)
        tk = yf.Ticker(ticker)
        stock = tk.history(
            start=listing_date.isoformat(), end=end.isoformat(), auto_adjust=False
        )
        if stock.empty:
            logger.info("No price history for %s", ticker)
            return {}

        # yfinance back-adjusts the historical OHLC for later splits AND bonus
        # issues (Yahoo models a bonus as a split). The price series is therefore
        # on an adjusted basis, but the issue price is a fixed nominal number, so
        # we put the issue price on the same basis by dividing out every split
        # that occurred after listing. Without this, an IPO that later did a
        # bonus/split shows wildly wrong % changes (e.g. Nykaa's 5:1 bonus).
        adjusted_issue = _adjust_issue_price(tk, issue_price, listing_date)

        bench = yf.Ticker(benchmark_ticker).history(
            start=listing_date.isoformat(), end=end.isoformat(), auto_adjust=False
        )
    except Exception as exc:  # network / parsing / symbol errors: degrade, don't crash
        logger.warning("Price fetch failed for %s: %s", ticker, exc)
        return {}

    first_ts = stock.index[0]
    listing_open = float(stock.iloc[0]["Open"])
    listing_close = float(stock.iloc[0]["Close"])
    day1_high = float(stock.iloc[0]["High"])
    day1_low = float(stock.iloc[0]["Low"])
    bench_listing = float(bench.iloc[0]["Close"]) if not bench.empty else None

    def bench_pct_to(target_date: date) -> Optional[float]:
        if bench.empty or bench_listing is None:
            return None
        hit = _nearest_on_or_after(bench, target_date)
        if hit is None:
            return None
        return calc.pct_change(bench_listing, hit[1])

    checkpoints: dict = {}
    prev_price: Optional[float] = adjusted_issue

    def add(label: str, price: Optional[float], target_date: Optional[date]):
        nonlocal prev_price
        if price is None:
            return
        pct_issue = calc.pct_change(adjusted_issue, price)
        pct_prev = calc.pct_change(prev_price, price)
        # Benchmark move over the window from LISTING to this checkpoint,
        # compared against the stock's move over the same window.
        bench_adj = None
        if target_date is not None:
            stock_since_listing = calc.pct_change(listing_open, price)
            bench_adj = calc.benchmark_adjusted(
                stock_since_listing, bench_pct_to(target_date)
            )
        checkpoints[label] = {
            "price": calc.clamp_round(price),
            "pct_vs_issue": calc.clamp_round(pct_issue),
            "pct_vs_prev": calc.clamp_round(pct_prev),
            "bench_adj": calc.clamp_round(bench_adj),
        }
        prev_price = price

    # Baseline + listing day.
    add("listing_open", listing_open, first_ts.date())
    add("listing_close", listing_close, first_ts.date())
    checkpoints["day_1_range"] = {
        "high": calc.clamp_round(day1_high),
        "low": calc.clamp_round(day1_low),
    }

    # Trading-day-offset checkpoints (Day 5, Day 10).
    for label, offset in _DAY_OFFSETS.items():
        if len(stock) > offset:
            row = stock.iloc[offset]
            add(label, float(row["Close"]), stock.index[offset].date())

    # Calendar-window checkpoints (1M / 6M / 1Y).
    for label, days in _MONTH_WINDOWS.items():
        target = listing_date + timedelta(days=days)
        if target <= datetime.now().date():
            hit = _nearest_on_or_after(stock, target)
            if hit is not None:
                add(label, hit[1], hit[0])

    # Current price = most recent close.
    current = float(stock.iloc[-1]["Close"])
    add("current", current, stock.index[-1].date())

    return checkpoints
