"""Tests for the aggregate analytics layer."""

from app.core import analytics


ROWS = [
    {"company": "A", "sector": "Financials / Fintech", "listing_year": 2024, "listing_gain": 10.0, "current_return": 50.0},
    {"company": "B", "sector": "Financials / NBFC", "listing_year": 2024, "listing_gain": -5.0, "current_return": -20.0},
    {"company": "C", "sector": "Consumer / Retail", "listing_year": 2023, "listing_gain": 30.0, "current_return": 100.0},
    {"company": "D", "sector": "Consumer / Retail", "listing_year": 2023, "listing_gain": None, "current_return": None},
]


class TestOverall:
    def test_counts_and_means(self):
        o = analytics.overall(ROWS)
        assert o["count"] == 4
        # listing gains present: 10, -5, 30 -> mean 11.67
        assert o["avg_listing_gain"] == 11.67
        # 2 of 3 present listing gains are positive
        assert o["pct_positive_listing"] == 66.7

    def test_best_and_worst(self):
        o = analytics.overall(ROWS)
        assert o["best"]["company"] == "C"   # +100%
        assert o["worst"]["company"] == "B"  # -20%

    def test_empty(self):
        o = analytics.overall([])
        assert o["count"] == 0
        assert o["best"] is None
        assert o["avg_listing_gain"] is None


class TestByYear:
    def test_groups_desc(self):
        rows = analytics.by_year(ROWS)
        assert [r["year"] for r in rows] == [2024, 2023]
        y2024 = next(r for r in rows if r["year"] == 2024)
        assert y2024["count"] == 2
        assert y2024["avg_listing_gain"] == 2.5  # (10 + -5)/2


class TestBySector:
    def test_rollup_to_top_level(self):
        rows = analytics.by_sector(ROWS)
        sectors = {r["sector"]: r for r in rows}
        # Financials/Fintech + Financials/NBFC roll into "Financials"
        assert sectors["Financials"]["count"] == 2
        assert sectors["Consumer"]["count"] == 2

    def test_min_count_filter(self):
        rows = analytics.by_sector(ROWS, min_count=3)
        assert rows == []
