"""Aggregate analytics over the IPO dataset — the 'market pulse' numbers.

Pure functions operating on lightweight row dicts, so they are unit-testable
without a database. Each row is expected to carry at least:
    listing_gain, current_return, listing_year, sector
Missing values are tolerated (ignored in averages) rather than fatal.
"""

from __future__ import annotations

from collections import defaultdict

from app.core import calculations as calc


def _bucket_stats(rows: list[dict]) -> dict:
    listing = [r.get("listing_gain") for r in rows]
    current = [r.get("current_return") for r in rows]
    return {
        "count": len(rows),
        "avg_listing_gain": calc.mean_or_none(listing),
        "median_listing_gain": calc.median_or_none(listing),
        "pct_positive_listing": calc.pct_positive(listing),
        "avg_current_return": calc.mean_or_none(current),
    }


def overall(rows: list[dict]) -> dict:
    stats = _bucket_stats(rows)
    ranked = [r for r in rows if r.get("current_return") is not None]
    ranked.sort(key=lambda r: r["current_return"], reverse=True)
    stats["best"] = _brief(ranked[0]) if ranked else None
    stats["worst"] = _brief(ranked[-1]) if ranked else None
    return stats


def _brief(row: dict) -> dict:
    return {
        "company": row.get("company"),
        "current_return": row.get("current_return"),
        "listing_gain": row.get("listing_gain"),
    }


def by_year(rows: list[dict]) -> list[dict]:
    groups: dict[int, list[dict]] = defaultdict(list)
    for r in rows:
        if r.get("listing_year") is not None:
            groups[r["listing_year"]].append(r)
    out = []
    for year in sorted(groups, reverse=True):
        entry = {"year": year}
        entry.update(_bucket_stats(groups[year]))
        out.append(entry)
    return out


def by_sector(rows: list[dict], min_count: int = 1) -> list[dict]:
    groups: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        groups[calc.top_level_sector(r.get("sector"))].append(r)
    out = []
    for sector, grp in groups.items():
        if len(grp) < min_count:
            continue
        entry = {"sector": sector}
        entry.update(_bucket_stats(grp))
        out.append(entry)
    # Most represented sectors first, then best average listing gain.
    out.sort(key=lambda e: (e["count"], e["avg_listing_gain"] or -999), reverse=True)
    return out


def summary(rows: list[dict]) -> dict:
    return {
        "overall": overall(rows),
        "by_year": by_year(rows),
        "by_sector": by_sector(rows),
    }
