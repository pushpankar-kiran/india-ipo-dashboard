"""JSON API for the dashboard frontend.

Business logic only — no calculation maths here (that lives in core.calculations,
already baked into the cached checkpoints) and no direct SQL string building
(SQLModel/SQLAlchemy parameterises every query).
"""

from __future__ import annotations

from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import Session, select

from app.agents import compare_agent
from app.core import analytics as analytics_svc
from app.core import calculations as calc
from app.core import prediction as prediction_svc
from app.core import similarity as sim
from app.core import validation as validation_svc
from app.core.models import IPO, UpcomingIPO
from app.db import get_session

router = APIRouter(prefix="/api")

# Time-bucket filter: IPOs that listed within the last N days.
_BUCKET_DAYS = {"1M": 31, "6M": 183, "1Y": 366, "2Y": 731, "3Y+": None}


def _current(ipo: IPO) -> dict:
    return ipo.checkpoints.get("current", {}) if ipo.checkpoints else {}


def _listing(ipo: IPO) -> dict:
    return ipo.checkpoints.get("listing_open", {}) if ipo.checkpoints else {}


def _confidence(ipo: IPO) -> str:
    if ipo.price_source != "yfinance":
        return "low"
    return "review" if ipo.needs_review else "high"


def _summary(ipo: IPO) -> dict:
    cur = _current(ipo)
    listing = _listing(ipo)
    return {
        "id": ipo.id,
        "company": ipo.company,
        "ticker": ipo.ticker,
        "sector": ipo.sector,
        "board": ipo.board.value,
        "issue_price": ipo.issue_price,
        "issue_size_cr": ipo.issue_size_cr,
        "issue_size_band": calc.issue_size_band(ipo.issue_size_cr),
        "listing_date": ipo.listing_date.isoformat() if ipo.listing_date else None,
        "listing_year": ipo.listing_date.year if ipo.listing_date else None,
        "current_price": cur.get("price"),
        "listing_gain_pct": listing.get("pct_vs_issue"),
        "current_pct_vs_issue": cur.get("pct_vs_issue"),
        "current_bench_adj": cur.get("bench_adj"),
        "gmp_listing_eve": ipo.gmp_listing_eve,
        "subscription_overall": ipo.subscription_overall,
        "price_source": ipo.price_source,
        "confidence": _confidence(ipo),
        "review_count": len(ipo.needs_review or []),
    }


def _detail(ipo: IPO) -> dict:
    data = _summary(ipo)
    data.update(
        {
            "price_band_min": ipo.price_band_min,
            "price_band_max": ipo.price_band_max,
            "exchange": ipo.exchange,
            "open_date": ipo.open_date.isoformat() if ipo.open_date else None,
            "close_date": ipo.close_date.isoformat() if ipo.close_date else None,
            "lead_managers": ipo.lead_managers,
            "checkpoints": ipo.checkpoints,
            "needs_review": ipo.needs_review,
            "last_price_refresh": (
                ipo.last_price_refresh.isoformat() if ipo.last_price_refresh else None
            ),
            "fundamentals": {
                "market_cap_cr": ipo.market_cap_cr,
                "current_pe": ipo.current_pe,
                "current_pb": ipo.current_pb,
                "current_roe": ipo.current_roe,
                "current_de": ipo.current_de,
                "high_52w": ipo.high_52w,
                "low_52w": ipo.low_52w,
                "dividend_yield": ipo.dividend_yield,
                "yahoo_industry": ipo.yahoo_industry,
            },
        }
    )
    return data


@router.get("/ipos")
def list_ipos(
    session: Session = Depends(get_session),
    year: Optional[int] = None,
    sector: Optional[str] = None,
    board: Optional[str] = None,
    size_band: Optional[str] = None,
    bucket: Optional[str] = Query(None, description="1M/6M/1Y/2Y/3Y+"),
    q: Optional[str] = None,
    sort: str = "recent",
) -> dict:
    stmt = select(IPO)
    if sector:
        stmt = stmt.where(IPO.sector == sector)
    if board:
        stmt = stmt.where(IPO.board == board)
    if q:
        stmt = stmt.where(IPO.company.ilike(f"%{q}%"))

    ipos = list(session.exec(stmt))

    # Derived filters (year, size band, time bucket) applied in Python since
    # they depend on computed values.
    if year:
        ipos = [i for i in ipos if i.listing_date and i.listing_date.year == year]
    if size_band:
        ipos = [i for i in ipos if calc.issue_size_band(i.issue_size_cr) == size_band]
    if bucket and bucket in _BUCKET_DAYS:
        cutoff_days = _BUCKET_DAYS[bucket]
        if cutoff_days is not None:
            today = date.today()
            ipos = [
                i
                for i in ipos
                if i.listing_date and (today - i.listing_date).days <= cutoff_days
            ]

    rows = [_summary(i) for i in ipos]
    rows = _sort_rows(rows, sort)
    return {"count": len(rows), "results": rows}


def _sort_rows(rows: list[dict], sort: str) -> list[dict]:
    def key_num(row, field):
        v = row.get(field)
        return v if v is not None else float("-inf")

    if sort == "best":
        rows.sort(key=lambda r: key_num(r, "current_pct_vs_issue"), reverse=True)
    elif sort == "worst":
        rows.sort(key=lambda r: -key_num(r, "current_pct_vs_issue"), reverse=True)
    elif sort == "listing_gain":
        rows.sort(key=lambda r: key_num(r, "listing_gain_pct"), reverse=True)
    elif sort == "gmp":
        rows.sort(key=lambda r: key_num(r, "gmp_listing_eve"), reverse=True)
    elif sort == "subscription":
        rows.sort(key=lambda r: key_num(r, "subscription_overall"), reverse=True)
    else:  # recent
        rows.sort(key=lambda r: r.get("listing_date") or "", reverse=True)
    return rows


@router.get("/ipos/{ipo_id}")
def get_ipo(ipo_id: int, session: Session = Depends(get_session)) -> dict:
    ipo = session.get(IPO, ipo_id)
    if not ipo:
        raise HTTPException(status_code=404, detail="IPO not found")
    return _detail(ipo)


def _candidate_rows(session: Session) -> list[dict]:
    """Historical IPOs shaped for the similarity engine."""
    rows = []
    for i in session.exec(select(IPO)):
        cur = i.checkpoints.get("current", {}) if i.checkpoints else {}
        listing = i.checkpoints.get("listing_open", {}) if i.checkpoints else {}
        rows.append(
            {
                "id": i.id,
                "company": i.company,
                "sector": i.sector,
                "board": i.board.value,
                "issue_size_cr": i.issue_size_cr,
                "listing_date": i.listing_date.isoformat() if i.listing_date else None,
                "listing_gain": listing.get("pct_vs_issue"),
                "current_return": cur.get("pct_vs_issue"),
            }
        )
    return rows


def _upcoming_target(u: UpcomingIPO) -> dict:
    return {
        "company": u.company,
        "sector": u.sector,
        "board": u.board.value,
        "issue_size_cr": u.issue_size_cr,
        "gmp": u.gmp,
        "subscription_overall": u.subscription_overall,
    }


def _price_mid(u: UpcomingIPO) -> Optional[float]:
    if u.price_band_min and u.price_band_max:
        return (u.price_band_min + u.price_band_max) / 2.0
    return u.price_band_max or u.price_band_min


def _prediction_for(u: UpcomingIPO, similar: list[dict]) -> dict:
    """Run the deterministic listing-gain heuristic for an upcoming IPO."""
    listing = [s.get("listing_gain") for s in similar]
    return prediction_svc.predict(
        subscription=u.subscription_overall,
        gmp_rupees=u.gmp,
        issue_price=_price_mid(u),
        comp_median_listing=calc.median_or_none(listing),
        comp_pct_positive=calc.pct_positive(listing),
    )


def _upcoming_summary(u: UpcomingIPO, similar: list[dict]) -> dict:
    return {
        "id": u.id,
        "company": u.company,
        "sector": u.sector,
        "board": u.board.value,
        "issue_size_cr": u.issue_size_cr,
        "issue_size_band": calc.issue_size_band(u.issue_size_cr),
        "price_band_min": u.price_band_min,
        "price_band_max": u.price_band_max,
        "open_date": u.open_date.isoformat() if u.open_date else None,
        "close_date": u.close_date.isoformat() if u.close_date else None,
        "expected_listing_date": (
            u.expected_listing_date.isoformat() if u.expected_listing_date else None
        ),
        "status": u.status,
        "phase": _phase(u),
        "gmp": u.gmp,
        "subscription_overall": u.subscription_overall,
        "notes": u.notes,
        "similar": similar,
        "prediction": _prediction_for(u, similar),
    }


def _phase(u: UpcomingIPO) -> str:
    """Lifecycle phase today: open | upcoming | listing | closed."""
    today = date.today()
    if u.open_date and u.close_date:
        if u.open_date <= today <= u.close_date:
            return "open"
        if today < u.open_date:
            return "upcoming"
        # closed for bids
        if u.expected_listing_date and today <= u.expected_listing_date:
            return "listing"
        return "closed"
    return "upcoming"  # announced, no dates yet


@router.get("/upcoming")
def list_upcoming(
    session: Session = Depends(get_session),
    show: str = Query("active", description="active = open + upcoming; all = every row"),
) -> dict:
    ups = list(session.exec(select(UpcomingIPO)))
    candidates = _candidate_rows(session)
    results = [
        _upcoming_summary(u, sim.rank_similar(_upcoming_target(u), candidates, n=5))
        for u in ups
    ]
    if show != "all":
        results = [r for r in results if r["phase"] in ("open", "upcoming")]
    # Open ones first (soonest to close), then upcoming (soonest to open).
    order = {"open": 0, "upcoming": 1, "listing": 2, "closed": 3}
    results.sort(
        key=lambda r: (
            order.get(r["phase"], 9),
            (r["close_date"] if r["phase"] == "open" else r["open_date"]) or "",
        )
    )
    return {"count": len(results), "results": results}


@router.get("/upcoming/{uid}/verdict")
async def upcoming_verdict(uid: int, session: Session = Depends(get_session)) -> dict:
    u = session.get(UpcomingIPO, uid)
    if not u:
        raise HTTPException(status_code=404, detail="Upcoming IPO not found")
    similar = sim.rank_similar(_upcoming_target(u), _candidate_rows(session), n=5)
    pred = _prediction_for(u, similar)
    result = await compare_agent.generate_verdict(_upcoming_target(u), similar, prediction=pred)
    result["prediction"] = pred
    return result


@router.get("/analytics")
def analytics(session: Session = Depends(get_session)) -> dict:
    """Market-pulse aggregates over the whole dataset."""
    ipos = list(session.exec(select(IPO)))
    rows = []
    for i in ipos:
        cur = i.checkpoints.get("current", {}) if i.checkpoints else {}
        listing = i.checkpoints.get("listing_open", {}) if i.checkpoints else {}
        rows.append(
            {
                "company": i.company,
                "sector": i.sector,
                "listing_year": i.listing_date.year if i.listing_date else None,
                "listing_gain": listing.get("pct_vs_issue"),
                "current_return": cur.get("pct_vs_issue"),
            }
        )
    return analytics_svc.summary(rows)


@router.get("/meta")
def meta(session: Session = Depends(get_session)) -> dict:
    """Distinct values for building filter dropdowns, plus data freshness."""
    ipos = list(session.exec(select(IPO)))
    sectors = sorted({i.sector for i in ipos if i.sector})
    years = sorted({i.listing_date.year for i in ipos if i.listing_date}, reverse=True)
    bands = [b for b in ["<100Cr", "100-500Cr", "500-1000Cr", "1000Cr+"]]
    refreshes = [i.last_price_refresh for i in ipos if i.last_price_refresh]
    return {
        "sectors": sectors,
        "years": years,
        "size_bands": bands,
        "buckets": list(_BUCKET_DAYS.keys()),
        "total": len(ipos),
        "prices_as_of": max(refreshes).isoformat() if refreshes else None,
        "needs_review_count": sum(1 for i in ipos if i.needs_review),
    }


@router.get("/data-quality")
def data_quality(session: Session = Depends(get_session)) -> dict:
    """Transparency report: coverage, freshness, and every flagged record."""
    ipos = list(session.exec(select(IPO)))
    total = len(ipos)
    priced = [i for i in ipos if i.price_source == "yfinance"]
    flagged = [i for i in ipos if i.needs_review]
    refreshes = [i.last_price_refresh for i in ipos if i.last_price_refresh]
    return {
        "total": total,
        "with_live_prices": len(priced),
        "with_issue_size": sum(1 for i in ipos if i.issue_size_cr is not None),
        "flagged_count": len(flagged),
        "prices_as_of": max(refreshes).isoformat() if refreshes else None,
        "oldest_price_refresh": min(refreshes).isoformat() if refreshes else None,
        "confidence_breakdown": {
            "high": sum(1 for i in ipos if _confidence(i) == "high"),
            "review": sum(1 for i in ipos if _confidence(i) == "review"),
            "low": sum(1 for i in ipos if _confidence(i) == "low"),
        },
        "flagged": [
            {"company": i.company, "ticker": i.ticker, "issues": i.needs_review}
            for i in flagged
        ],
        "provenance": {
            "prices_and_fundamentals": "yfinance (live market data)",
            "issue_price_size_dates": "hand-curated from public records (verify before relying)",
        },
    }
