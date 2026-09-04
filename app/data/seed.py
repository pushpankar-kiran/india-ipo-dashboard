"""Load the curated seed dataset and refresh cached prices.

Run as a module:

    python -m app.data.seed            # load seed + fetch prices
    python -m app.data.seed --no-prices  # load seed only (offline)

Re-running is idempotent: an IPO already present (matched on ticker) is
updated in place, not duplicated.

NOTE: the seed figures (issue price, dates, issue size) are drawn from public
records and are provided as a STARTING dataset. Verify them against a primary
source before relying on them for decisions — this is exactly the curation the
build spec's Phase 1 expects.
"""

from __future__ import annotations

import argparse
import json
import logging
from datetime import date, datetime
from pathlib import Path

from sqlmodel import Session, select

from app.config import settings
from app.core import fundamentals as fund_svc
from app.core import prices as price_svc
from app.core.models import IPO, Board, UpcomingIPO
from app.db import engine, init_db

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
logger = logging.getLogger("seed")

SEED_FILE = Path(__file__).with_name("seed_ipos.json")
UPCOMING_FILE = Path(__file__).with_name("upcoming_ipos.json")


def _parse_date(value):
    return date.fromisoformat(value) if value else None


def load_seed(refresh_prices: bool = True) -> None:
    init_db()
    records = json.loads(SEED_FILE.read_text(encoding="utf-8"))
    logger.info("Loaded %d seed records", len(records))

    with Session(engine) as session:
        for rec in records:
            existing = session.exec(
                select(IPO).where(IPO.ticker == rec["ticker"])
            ).first()
            ipo = existing or IPO(
                company=rec["company"],
                ticker=rec["ticker"],
                issue_price=rec["issue_price"],
                listing_date=_parse_date(rec["listing_date"]),
            )
            ipo.company = rec["company"]
            ipo.sector = rec.get("sector", "Uncategorised")
            ipo.board = Board(rec.get("board", "mainboard"))
            ipo.exchange = rec.get("exchange", "NSE")
            ipo.issue_price = rec["issue_price"]
            ipo.price_band_min = rec.get("price_band_min")
            ipo.price_band_max = rec.get("price_band_max")
            ipo.issue_size_cr = rec.get("issue_size_cr")
            ipo.listing_date = _parse_date(rec["listing_date"])
            ipo.open_date = _parse_date(rec.get("open_date"))
            ipo.close_date = _parse_date(rec.get("close_date"))

            if refresh_prices:
                logger.info("Fetching prices for %s (%s)", ipo.company, ipo.ticker)
                cps = price_svc.fetch_checkpoints(
                    ipo.ticker,
                    ipo.issue_price,
                    ipo.listing_date,
                    settings.benchmark_ticker,
                )
                if cps:
                    ipo.checkpoints = cps
                    ipo.current_price = cps.get("current", {}).get("price")
                    ipo.price_source = "yfinance"
                else:
                    ipo.price_source = "unavailable"
                ipo.last_price_refresh = datetime.now()

                # Current fundamentals snapshot (best-effort).
                for key, value in fund_svc.fetch_fundamentals(ipo.ticker).items():
                    setattr(ipo, key, value)

            session.add(ipo)
        session.commit()
    logger.info("Seed complete.")


def load_upcoming() -> None:
    """Load the announced/upcoming IPO list (no price fetch needed)."""
    init_db()
    if not UPCOMING_FILE.exists():
        return
    records = json.loads(UPCOMING_FILE.read_text(encoding="utf-8"))
    logger.info("Loaded %d upcoming records", len(records))
    with Session(engine) as session:
        for rec in records:
            existing = session.exec(
                select(UpcomingIPO).where(UpcomingIPO.company == rec["company"])
            ).first()
            ipo = existing or UpcomingIPO(company=rec["company"])
            ipo.company = rec["company"]
            ipo.sector = rec.get("sector", "Uncategorised")
            ipo.board = Board(rec.get("board", "mainboard"))
            ipo.price_band_min = rec.get("price_band_min")
            ipo.price_band_max = rec.get("price_band_max")
            ipo.lot_size = rec.get("lot_size")
            ipo.issue_size_cr = rec.get("issue_size_cr")
            ipo.open_date = _parse_date(rec.get("open_date"))
            ipo.close_date = _parse_date(rec.get("close_date"))
            ipo.expected_listing_date = _parse_date(rec.get("expected_listing_date"))
            ipo.status = rec.get("status", "announced")
            ipo.gmp = rec.get("gmp")
            ipo.notes = rec.get("notes")
            session.add(ipo)
        session.commit()
    logger.info("Upcoming load complete.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Load IPO seed data.")
    parser.add_argument(
        "--no-prices",
        action="store_true",
        help="Skip yfinance price fetch (offline load).",
    )
    parser.add_argument(
        "--upcoming-only",
        action="store_true",
        help="Load only the upcoming IPO list (no historical, no prices).",
    )
    args = parser.parse_args()
    if not args.upcoming_only:
        load_seed(refresh_prices=not args.no_prices)
    load_upcoming()


if __name__ == "__main__":
    main()
