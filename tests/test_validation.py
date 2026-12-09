"""Tests for the data-integrity validation layer."""

from datetime import date

from app.core import validation as v


def _base():
    return {
        "issue_price": 100.0,
        "issue_size_cr": 500.0,
        "open_date": date(2024, 1, 1),
        "close_date": date(2024, 1, 3),
        "listing_date": date(2024, 1, 8),
        "price_band_min": 95.0,
        "price_band_max": 100.0,
        "listing_gain": 12.0,
        "has_prices": True,
    }


class TestValidateRecord:
    def test_clean_record(self):
        assert v.validate_record(_base()) == []

    def test_missing_issue_price(self):
        r = _base(); r["issue_price"] = 0
        assert any("issue price" in i for i in v.validate_record(r))

    def test_date_order(self):
        r = _base(); r["close_date"] = date(2023, 12, 1)
        assert any("open date is after close date" in i for i in v.validate_record(r))

    def test_price_outside_band(self):
        r = _base(); r["issue_price"] = 120.0
        assert any("outside the stated price band" in i for i in v.validate_record(r))

    def test_listing_gain_outlier(self):
        r = _base(); r["listing_gain"] = 300.0
        assert any("outlier" in i for i in v.validate_record(r))

    def test_listing_gain_within_bounds_ok(self):
        r = _base(); r["listing_gain"] = 150.0
        assert v.validate_record(r) == []

    def test_no_prices_flagged(self):
        r = _base(); r["has_prices"] = False
        assert any("no live price data" in i for i in v.validate_record(r))


class TestConfidence:
    def test_high(self):
        assert v.confidence(_base()) == "high"

    def test_review(self):
        r = _base(); r["listing_gain"] = 500.0
        assert v.confidence(r) == "review"

    def test_low_without_prices(self):
        r = _base(); r["has_prices"] = False
        assert v.confidence(r) == "low"
