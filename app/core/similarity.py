"""Deterministic 'similar past IPO' matching.

Given a target IPO (sector, board, issue size), score every historical IPO for
similarity and return the closest ones. This is pure, tested code — the numbers
and the ranking are deterministic. The AI layer (agents/) only writes a prose
verdict *on top of* this output; it never decides the matches or the stats.

Scoring (max 100):
  sector    exact sub-sector match      +60
            same top-level sector       +40   (e.g. both 'Financials / ...')
  board     same board (mainboard/SME)  +15
  size      same issue-size band        +25
            adjacent issue-size band    +12
Ties are broken by closeness of issue size (in ₹cr).
"""

from __future__ import annotations

from typing import Optional

from app.core import calculations as calc

_BAND_ORDER = ["<100Cr", "100-500Cr", "500-1000Cr", "1000Cr+"]


def _band_index(size_cr: Optional[float]) -> Optional[int]:
    band = calc.issue_size_band(size_cr)
    return _BAND_ORDER.index(band) if band in _BAND_ORDER else None


def _size_component(target_cr: Optional[float], cand_cr: Optional[float]) -> float:
    ti, ci = _band_index(target_cr), _band_index(cand_cr)
    if ti is None or ci is None:
        return 0.0
    gap = abs(ti - ci)
    if gap == 0:
        return 25.0
    if gap == 1:
        return 12.0
    return 0.0


def similarity_score(target: dict, cand: dict) -> float:
    """Score how similar ``cand`` is to ``target`` (0–100). Pure function."""
    score = 0.0

    t_sector = (target.get("sector") or "").strip().lower()
    c_sector = (cand.get("sector") or "").strip().lower()
    if t_sector and c_sector:
        if t_sector == c_sector:
            score += 60.0
        elif calc.top_level_sector(t_sector) == calc.top_level_sector(c_sector):
            score += 40.0

    if target.get("board") and target.get("board") == cand.get("board"):
        score += 15.0

    score += _size_component(target.get("issue_size_cr"), cand.get("issue_size_cr"))
    return round(score, 1)


def rank_similar(target: dict, candidates: list[dict], n: int = 5) -> list[dict]:
    """Return the top ``n`` candidates by similarity, each with its score.

    Candidates with a zero score (nothing in common) are excluded. Each returned
    dict is the original candidate plus a ``similarity`` key.
    """
    scored = []
    for c in candidates:
        s = similarity_score(target, c)
        if s <= 0:
            continue
        size_gap = abs((target.get("issue_size_cr") or 0) - (c.get("issue_size_cr") or 0))
        scored.append((s, -size_gap, c))
    scored.sort(key=lambda t: (t[0], t[1]), reverse=True)
    out = []
    for s, _gap, c in scored[:n]:
        enriched = dict(c)
        enriched["similarity"] = s
        out.append(enriched)
    return out
