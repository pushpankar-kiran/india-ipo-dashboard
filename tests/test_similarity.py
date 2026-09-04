"""Tests for the deterministic similarity engine."""

from app.core import similarity as sim


TARGET = {"sector": "Financials / Fintech", "board": "mainboard", "issue_size_cr": 3000}


class TestScore:
    def test_exact_sector_same_board_same_band(self):
        cand = {"sector": "Financials / Fintech", "board": "mainboard", "issue_size_cr": 2500}
        # 60 (exact sector) + 15 (board) + 25 (same 1000Cr+ band)
        assert sim.similarity_score(TARGET, cand) == 100.0

    def test_same_top_level_sector(self):
        cand = {"sector": "Financials / NBFC", "board": "mainboard", "issue_size_cr": 2500}
        # 40 (same top-level) + 15 + 25
        assert sim.similarity_score(TARGET, cand) == 80.0

    def test_different_sector_adjacent_band(self):
        cand = {"sector": "Consumer / Retail", "board": "mainboard", "issue_size_cr": 700}
        # 0 sector + 15 board + 12 (adjacent band: 1000Cr+ vs 500-1000Cr)
        assert sim.similarity_score(TARGET, cand) == 27.0

    def test_nothing_in_common(self):
        cand = {"sector": "Consumer / Retail", "board": "sme", "issue_size_cr": 50}
        # different sector, different board, band gap 3 -> 0
        assert sim.similarity_score(TARGET, cand) == 0.0

    def test_missing_size_scores_no_size_points(self):
        cand = {"sector": "Financials / Fintech", "board": "mainboard", "issue_size_cr": None}
        assert sim.similarity_score(TARGET, cand) == 75.0  # 60 + 15 + 0


class TestRank:
    def test_orders_and_limits(self):
        cands = [
            {"company": "A", "sector": "Financials / Fintech", "board": "mainboard", "issue_size_cr": 2900},
            {"company": "B", "sector": "Financials / NBFC", "board": "mainboard", "issue_size_cr": 2500},
            {"company": "C", "sector": "Consumer / Retail", "board": "sme", "issue_size_cr": 40},  # score 0 -> excluded
            {"company": "D", "sector": "Financials / Fintech", "board": "sme", "issue_size_cr": 3000},
        ]
        out = sim.rank_similar(TARGET, cands, n=5)
        names = [c["company"] for c in out]
        assert "C" not in names          # zero score excluded
        assert names[0] == "A"           # exact sector + board + band, closest size
        assert out[0]["similarity"] == 100.0

    def test_n_limit(self):
        cands = [
            {"company": str(i), "sector": "Financials / Fintech", "board": "mainboard", "issue_size_cr": 3000}
            for i in range(10)
        ]
        assert len(sim.rank_similar(TARGET, cands, n=3)) == 3
