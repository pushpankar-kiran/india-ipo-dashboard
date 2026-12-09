"""Price/fundamentals refresh + per-record enrichment.

`enrich()` is the single place that attaches live data and validation flags to
an IPO row — used by both the seed loader and the scheduled refresh, so the two
never drift. `refresh_prices()` re-fetches only rows whose cached prices are
stale (older than PRICE_MAX_AGE_HOURS), keeping "current price" trustworthy
without a full re-seed.

Run as a module:
    python -m app.data.refresh          # refresh only stale rows
    python -m app.data.refresh --all    # force-refresh every row
"""

from __future__ import annotations

import argparse
import logging
from datetime import datetime, timedelta

from sqlmodel import Session, select

from app.config import settings
from app.core import fundamentals as fund_svc
from app.core import prices as price_svc
from app.core import validation
from app.core.models import IPO
from app.db import engine, init_db

logger = logging.getLogger("refresh")


def _listing_gain(ipo: IPO):
    lo = ipo.checkpoints.get("listing_open", {}) if ipo.checkpoints else {}
    return lo.get("pct_vs_issue")


def enrich(ipo: IPO, fetch: bool = True) -> None:
    """Attach live prices/fundamentals (if ``fetch``) and always revalidate.

    Sets ``ipo.needs_review`` to the list of data-quality issues found, so the
    UI can surface them. Never raises on a fetch failure (prices degrade to
    'unavailable').
    """
    if fetch:
        cps = price_svc.fetch_checkpoints(
            ipo.ticker, ipo.issue_price, ipo.listing_date, settings.benchmark_ticker
        )
        if cps:
            ipo.checkpoints = cps
            ipo.current_price = cps.get("current", {}).get("price")
            ipo.price_source = "yfinance"
        else:
            ipo.price_source = "unavailable"
        for key, value in fund_svc.fetch_fundamentals(ipo.ticker).items():
            setattr(ipo, key, value)
        ipo.last_price_refresh = datetime.now()

    ipo.needs_review = validation.validate_record(
        {
            "issue_price": ipo.issue_price,
            "issue_size_cr": ipo.issue_size_cr,
            "open_date": ipo.open_date,
            "close_date": ipo.close_date,
            "listing_date": ipo.listing_date,
            "price_band_min": ipo.price_band_min,
            "price_band_max": ipo.price_band_max,
            "listing_gain": _listing_gain(ipo),
            "has_prices": ipo.price_source == "yfinance",
        }
    )


def refresh_prices(force: bool = False) -> tuple[int, int]:
    """Re-fetch stale rows (or all, if ``force``). Returns (refreshed, total)."""
    init_db()
    cutoff = datetime.now() - timedelta(hours=settings.price_max_age_hours)
    with Session(engine) as session:
        ipos = list(session.exec(select(IPO)))
        stale = [
            i
            for i in ipos
            if force or not i.last_price_refresh or i.last_price_refresh < cutoff
        ]
        for i in stale:
            logger.info("Refreshing %s (%s)", i.company, i.ticker)
            enrich(i, fetch=True)
            session.add(i)
        session.commit()
    return len(stale), len(ipos)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description="Refresh IPO prices & fundamentals.")
    parser.add_argument("--all", action="store_true", help="Force-refresh every row.")
    args = parser.parse_args()
    refreshed, total = refresh_prices(force=args.all)
    logger.info("Refreshed %d of %d rows.", refreshed, total)


if __name__ == "__main__":
    main()
