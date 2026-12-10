"""Tests for the listing-gain prediction heuristic."""

import pytest

from app.core import prediction as pred


class TestHelpers:
    def test_gmp_pct(self):
        assert pred.gmp_pct(215, 657) == pytest.approx(32.7, abs=0.1)

    def test_gmp_pct_missing(self):
        assert pred.gmp_pct(None, 100) is None
        assert pred.gmp_pct(10, None) is None

    def test_subscription_curve_monotonic(self):
        xs = [0.5, 1.5, 3, 10, 30, 70, 150]
        vals = [pred.subscription_to_gain(x) for x in xs]
        assert vals == sorted(vals)  # non-decreasing
        assert pred.subscription_to_gain(0.5) < 0  # undersubscribed is negative
        assert pred.subscription_to_gain(None) is None


class TestPredict:
    def test_no_signals(self):
        r = pred.predict()
        assert r["predicted_listing_gain"] is None
        assert r["rating"] is None
        assert r["confidence"] == "none"

    def test_comparables_only_is_low_confidence(self):
        r = pred.predict(comp_median_listing=20.0)
        assert r["confidence"] == "low"
        assert r["predicted_listing_gain"] == 20.0

    def test_all_signals_high_confidence_when_agreeing(self):
        # GMP ~13.3% (haircut→12), sub 10x→12, comparables 12 — all agree
        r = pred.predict(subscription=10, gmp_rupees=20, issue_price=150, comp_median_listing=12.0)
        assert r["confidence"] == "high"
        assert 9 <= r["predicted_listing_gain"] <= 14
        assert r["rating"] == 3

    def test_undersubscribed_caps_rating(self):
        # Even with a rosy comparable, weak demand caps the rating at 2
        r = pred.predict(subscription=0.2, comp_median_listing=40.0)
        assert r["rating"] <= 2

    def test_strong_gmp_drives_high_rating(self):
        r = pred.predict(subscription=60, gmp_rupees=215, issue_price=657, comp_median_listing=25.0)
        assert r["rating"] >= 4
        assert r["predicted_listing_gain"] > 15

    def test_clamp_and_range(self):
        r = pred.predict(gmp_rupees=1000, issue_price=100, comp_median_listing=100)
        assert r["predicted_listing_gain"] <= 120
        assert r["low"] < r["predicted_listing_gain"] < r["high"]

    def test_outlook_strong(self):
        r = pred.predict(subscription=60, gmp_rupees=215, issue_price=657, comp_median_listing=25.0)
        assert r["outlook_tone"] == "good"
        assert "debut" in r["outlook"].lower()

    def test_outlook_undersubscribed_warns(self):
        r = pred.predict(subscription=0.2, comp_median_listing=40.0)
        assert r["outlook_tone"] == "warn"
        assert "caution" in r["outlook"].lower()

    def test_outlook_is_not_buy_sell_advice(self):
        # The outlook must never tell the user to buy/apply/sell/invest.
        for kw in ("subscription", "gmp_rupees"):
            pass
        r = pred.predict(subscription=10, gmp_rupees=20, issue_price=150, comp_median_listing=12.0)
        banned = ["invest", "buy", "sell", "apply", "avoid"]
        assert not any(b in r["outlook"].lower() for b in banned)

    def test_factors_present(self):
        r = pred.predict(subscription=5, gmp_rupees=10, issue_price=100, comp_median_listing=8)
        signals = {f["signal"] for f in r["factors"]}
        assert signals == {"GMP", "Subscription", "Comparables"}
