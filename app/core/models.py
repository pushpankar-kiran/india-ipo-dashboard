"""Database schema — the one contract every layer agrees on.

Phase 1 populates only the factual, verifiable fields (identity, pricing,
dates, price checkpoints from yfinance). The sentiment / fundamentals fields
are declared now but stay nullable until the ingestion agent fills them in
Phase 4, so the schema never has to change under the data.
"""

from __future__ import annotations

from datetime import date, datetime
from enum import Enum
from typing import Optional

from sqlalchemy import Column
from sqlalchemy.types import JSON
from sqlmodel import Field, SQLModel


class Board(str, Enum):
    mainboard = "mainboard"
    sme = "sme"


class IPO(SQLModel, table=True):
    """One IPO issue and its cached price performance."""

    id: Optional[int] = Field(default=None, primary_key=True)

    # --- Identity ---
    company: str = Field(index=True)
    ticker: str = Field(index=True)  # Yahoo symbol incl. suffix, e.g. ZOMATO.NS
    exchange: str = "NSE"  # NSE / BSE / both
    sector: str = Field(default="Uncategorised", index=True)
    board: Board = Field(default=Board.mainboard, index=True)

    # --- Pricing (factual) ---
    price_band_min: Optional[float] = None
    price_band_max: Optional[float] = None
    issue_price: float
    face_value: Optional[float] = None
    lot_size: Optional[int] = None

    # --- Issue size (₹ crore) ---
    issue_size_cr: Optional[float] = None
    fresh_issue_cr: Optional[float] = None
    ofs_cr: Optional[float] = None

    # --- Dates ---
    open_date: Optional[date] = None
    close_date: Optional[date] = None
    allotment_date: Optional[date] = None
    listing_date: date = Field(index=True)

    # --- Parties / reference ---
    registrar: Optional[str] = None
    lead_managers: list = Field(default_factory=list, sa_column=Column(JSON))
    drhp_url: Optional[str] = None
    objects_summary: Optional[str] = None

    # --- Demand & sentiment (Phase 4, nullable for now) ---
    gmp_listing_eve: Optional[float] = None
    subscription_overall: Optional[float] = None
    subscription_retail: Optional[float] = None
    subscription_nii: Optional[float] = None
    subscription_qib: Optional[float] = None
    anchor_amount_cr: Optional[float] = None

    # --- Fundamentals (Phase 2/4, nullable for now) ---
    pe_at_issue: Optional[float] = None
    roe: Optional[float] = None
    debt_equity: Optional[float] = None
    revenue_growth_yoy: Optional[float] = None
    promoter_pre: Optional[float] = None
    promoter_post: Optional[float] = None
    lockin_expiry: Optional[date] = None

    # --- Current fundamentals snapshot (from yfinance .info; NOT at-issue) ---
    market_cap_cr: Optional[float] = None
    current_pe: Optional[float] = None
    current_pb: Optional[float] = None
    current_roe: Optional[float] = None
    current_de: Optional[float] = None
    high_52w: Optional[float] = None
    low_52w: Optional[float] = None
    dividend_yield: Optional[float] = None
    yahoo_sector: Optional[str] = None
    yahoo_industry: Optional[str] = None

    # --- Cached price performance (computed by prices.py, refreshed on a schedule) ---
    # checkpoints: {label: {"price": float, "pct_vs_issue": float,
    #                       "pct_vs_prev": float, "bench_adj": float}}
    checkpoints: dict = Field(default_factory=dict, sa_column=Column(JSON))
    current_price: Optional[float] = None
    price_source: Optional[str] = None  # e.g. "yfinance" or "unavailable"
    last_price_refresh: Optional[datetime] = None

    # --- Data quality ---
    # Fields the ingestion agent flagged as low-confidence and needing review.
    needs_review: list = Field(default_factory=list, sa_column=Column(JSON))


class UpcomingIPO(SQLModel, table=True):
    """An announced / open / recently-closed IPO not yet in the historical set.

    These have no post-listing prices yet, so their value is comparative: the
    similarity engine matches them against the historical `IPO` records.
    """

    id: Optional[int] = Field(default=None, primary_key=True)

    company: str = Field(index=True)
    sector: str = Field(default="Uncategorised", index=True)
    board: Board = Field(default=Board.mainboard, index=True)

    price_band_min: Optional[float] = None
    price_band_max: Optional[float] = None
    lot_size: Optional[int] = None
    issue_size_cr: Optional[float] = None

    open_date: Optional[date] = None
    close_date: Optional[date] = None
    expected_listing_date: Optional[date] = None

    # announced -> open -> closed -> listed / withdrawn
    status: str = Field(default="announced", index=True)
    gmp: Optional[float] = None  # latest grey-market premium in ₹, if known
    subscription_overall: Optional[float] = None  # overall times-subscribed, if known
    notes: Optional[str] = None

