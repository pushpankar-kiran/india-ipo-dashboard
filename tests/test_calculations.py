"""Unit tests for the calculation core.

These numbers back real decisions, so they are tested explicitly rather than
eyeballed — including the edge cases the spec calls out (missing data, zero
base price, single data points).
"""

import math

import pytest

from app.core import calculations as calc


class TestPctChange:
    def test_gain(self):
        assert calc.pct_change(100, 150) == pytest.approx(50.0)

    def test_loss(self):
        assert calc.pct_change(200, 150) == pytest.approx(-25.0)

    def test_no_change(self):
        assert calc.pct_change(100, 100) == 0.0

    def test_zero_base_returns_none(self):
        # Division by zero must not raise — it is simply undefined.
        assert calc.pct_change(0, 100) is None

    def test_missing_inputs_return_none(self):
        assert calc.pct_change(None, 100) is None
        assert calc.pct_change(100, None) is None


class TestBenchmarkAdjusted:
    def test_outperformance(self):
        assert calc.benchmark_adjusted(12.0, 2.0) == pytest.approx(10.0)

    def test_underperformance(self):
        assert calc.benchmark_adjusted(-5.0, 3.0) == pytest.approx(-8.0)

    def test_missing_side_returns_none(self):
        assert calc.benchmark_adjusted(None, 2.0) is None
        assert calc.benchmark_adjusted(5.0, None) is None


class TestIssueSizeBand:
    @pytest.mark.parametrize(
        "total,expected",
        [
            (50, "<100Cr"),
            (99.99, "<100Cr"),
            (100, "100-500Cr"),
            (499, "100-500Cr"),
            (500, "500-1000Cr"),
            (999.99, "500-1000Cr"),
            (1000, "1000Cr+"),
            (21000, "1000Cr+"),
        ],
    )
    def test_bands(self, total, expected):
        assert calc.issue_size_band(total) == expected

    def test_missing_or_negative(self):
        assert calc.issue_size_band(None) is None
        assert calc.issue_size_band(-5) is None


class TestSubscriptionMultiple:
    def test_basic(self):
        assert calc.subscription_multiple(1000, 100) == pytest.approx(10.0)

    def test_zero_offered_returns_none(self):
        assert calc.subscription_multiple(1000, 0) is None

    def test_missing_returns_none(self):
        assert calc.subscription_multiple(None, 100) is None


class TestListingGain:
    def test_pop(self):
        assert calc.listing_gain(76, 116) == pytest.approx(52.63, abs=0.01)

    def test_discount(self):
        assert calc.listing_gain(100, 90) == pytest.approx(-10.0)


class TestSplitFactor:
    """The split/bonus adjustment that keeps % vs issue correct."""

    def _series(self, pairs):
        import pandas as pd

        if not pairs:
            return pd.Series(dtype=float)
        idx = pd.to_datetime([d for d, _ in pairs])
        return pd.Series([r for _, r in pairs], index=idx)

    def test_no_splits_is_identity(self):
        from datetime import date

        from app.core.prices import split_factor_since

        assert split_factor_since(self._series([]), date(2021, 1, 1)) == 1.0

    def test_bonus_after_listing_counts(self):
        from datetime import date

        from app.core.prices import split_factor_since

        # 5:1 bonus (ratio 6) recorded after listing.
        s = self._series([("2022-11-01", 6.0)])
        assert split_factor_since(s, date(2021, 11, 10)) == pytest.approx(6.0)

    def test_split_before_listing_ignored(self):
        from datetime import date

        from app.core.prices import split_factor_since

        s = self._series([("2020-01-01", 2.0)])
        assert split_factor_since(s, date(2021, 11, 10)) == 1.0

    def test_multiple_splits_multiply(self):
        from datetime import date

        from app.core.prices import split_factor_since

        s = self._series([("2022-01-01", 2.0), ("2023-01-01", 5.0)])
        assert split_factor_since(s, date(2021, 1, 1)) == pytest.approx(10.0)


class TestClampRound:
    def test_rounds(self):
        assert calc.clamp_round(52.6315, 2) == 52.63

    def test_passes_none(self):
        assert calc.clamp_round(None) is None


class TestAggregations:
    def test_mean_ignores_none(self):
        assert calc.mean_or_none([10, None, 20]) == 15.0

    def test_mean_empty_is_none(self):
        assert calc.mean_or_none([None, None]) is None
        assert calc.mean_or_none([]) is None

    def test_median_odd(self):
        assert calc.median_or_none([3, 1, 2]) == 2.0

    def test_median_even(self):
        assert calc.median_or_none([1, 2, 3, 4]) == 2.5

    def test_median_empty_is_none(self):
        assert calc.median_or_none([]) is None

    def test_pct_positive(self):
        assert calc.pct_positive([1, -1, 2, 0]) == pytest.approx(50.0)

    def test_pct_positive_empty(self):
        assert calc.pct_positive([None]) is None

    def test_top_level_sector(self):
        assert calc.top_level_sector("Financials / Fintech") == "Financials"
        assert calc.top_level_sector("Automobile") == "Automobile"
        assert calc.top_level_sector(None) == "Uncategorised"
