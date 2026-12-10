"""Listing-gain prediction — a transparent, deterministic heuristic.

This is the "logic" behind an upcoming IPO's verdict. It is NOT a trained model
or financial advice: it is an explainable weighted blend of the three signals
that actually carry information about listing-day performance, each of which is
optional (the blend renormalises over whatever is present):

  1. GMP (grey market premium)  — the market's own live price for the premium;
     the strongest direct signal. Haircut slightly because GMP tends to overstate.
  2. Subscription multiple       — demand; higher oversubscription has historically
     correlated with bigger listing pops, undersubscription with weak/discount debuts.
  3. Comparable base rate        — the median listing gain of the most similar past
     IPOs (the prior when live signals are missing).

Every number that goes in comes out again in ``factors`` so the verdict can show
its working. Pure functions, fully unit-tested.
"""

from __future__ import annotations

from typing import Optional

from app.core import calculations as calc

# Weights for each signal when blending (renormalised over those present).
_W_GMP = 0.50
_W_SUB = 0.20
_W_COMP = 0.30

# GMP overstates the real listing pop somewhat; apply a haircut.
_GMP_HAIRCUT = 0.90


def gmp_pct(gmp_rupees: Optional[float], issue_price: Optional[float]) -> Optional[float]:
    """Grey-market premium as a % of the issue price."""
    if gmp_rupees is None or not issue_price:
        return None
    return gmp_rupees / issue_price * 100.0


def subscription_to_gain(sub: Optional[float]) -> Optional[float]:
    """Map an overall subscription multiple to an expected listing gain (%).

    A deliberately coarse, monotonic step curve — oversubscription is a positive
    but saturating signal; undersubscription (<1x) is a clear negative.
    """
    if sub is None:
        return None
    if sub < 1:
        return -8.0
    if sub < 2:
        return 2.0
    if sub < 5:
        return 6.0
    if sub < 15:
        return 12.0
    if sub < 50:
        return 22.0
    if sub < 100:
        return 32.0
    return 40.0


def _outlook(rating: int, confidence: str, sub: Optional[float]) -> tuple[str, str]:
    """A plain-language read of the LISTING-DAY signals (not investment advice).

    Returns (text, tone) where tone is good | neutral | warn, describing the
    expected debut — never a buy/sell/apply recommendation.
    """
    if sub is not None and sub < 1:
        return ("Weak demand so far — soft debut signals, treat with caution.", "warn")
    text, tone = {
        5: ("Signals point to a strong listing-day debut.", "good"),
        4: ("Signals lean positive for the debut.", "good"),
        3: ("Signals are moderate and mixed.", "neutral"),
        2: ("Signals are soft for the debut.", "warn"),
        1: ("Signals point to a weak debut.", "warn"),
    }.get(rating, ("Not enough signal to read the debut.", "neutral"))
    if confidence == "low":
        text += " Based on limited data."
    return text, tone


def _rating(gain: float, sub: Optional[float]) -> int:
    """Map a predicted gain to 1–5 stars; undersubscribed issues are capped."""
    if gain <= -5:
        stars = 1
    elif gain < 5:
        stars = 2
    elif gain < 15:
        stars = 3
    elif gain < 30:
        stars = 4
    else:
        stars = 5
    if sub is not None and sub < 1:  # weak demand overrides an optimistic read
        stars = min(stars, 2)
    return stars


def predict(
    subscription: Optional[float] = None,
    gmp_rupees: Optional[float] = None,
    issue_price: Optional[float] = None,
    comp_median_listing: Optional[float] = None,
    comp_pct_positive: Optional[float] = None,
) -> dict:
    """Return a listing-gain prediction with rating, confidence and factors."""
    factors: list[dict] = []
    estimates: list[tuple[float, float]] = []  # (weight, estimate)

    g_pct = gmp_pct(gmp_rupees, issue_price)
    if g_pct is not None:
        est = g_pct * _GMP_HAIRCUT
        estimates.append((_W_GMP, est))
        factors.append({"signal": "GMP", "value": f"{g_pct:+.1f}%", "implies": round(est, 1)})

    sub_est = subscription_to_gain(subscription)
    if sub_est is not None:
        estimates.append((_W_SUB, sub_est))
        factors.append({"signal": "Subscription", "value": f"{subscription:.2f}x", "implies": sub_est})

    if comp_median_listing is not None:
        estimates.append((_W_COMP, comp_median_listing))
        factors.append({"signal": "Comparables", "value": f"median {comp_median_listing:+.1f}%", "implies": round(comp_median_listing, 1)})

    if not estimates:
        return {
            "predicted_listing_gain": None,
            "low": None,
            "high": None,
            "rating": None,
            "confidence": "none",
            "factors": [],
            "outlook": "Not enough signal to read the debut.",
            "outlook_tone": "neutral",
            "disclaimer": "No GMP, subscription or comparable data — no prediction.",
        }

    total_w = sum(w for w, _ in estimates)
    gain = sum(w * e for w, e in estimates) / total_w
    gain = max(-40.0, min(120.0, gain))  # clamp to a sane range

    # Confidence: how many independent signals, and do they agree?
    n = len(estimates)
    spread = max(e for _, e in estimates) - min(e for _, e in estimates)
    if n >= 3 and spread <= 20:
        confidence = "high"
    elif n >= 2:
        confidence = "medium"
    else:
        confidence = "low"

    band = {"high": 8.0, "medium": 12.0, "low": 18.0}[confidence]
    rating = _rating(gain, subscription)
    outlook, outlook_tone = _outlook(rating, confidence, subscription)

    return {
        "predicted_listing_gain": calc.clamp_round(gain, 1),
        "low": calc.clamp_round(gain - band, 1),
        "high": calc.clamp_round(gain + band, 1),
        "rating": rating,
        "confidence": confidence,
        "factors": factors,
        "outlook": outlook,
        "outlook_tone": outlook_tone,
        "disclaimer": "Transparent heuristic from GMP + subscription + comparables. Not investment advice.",
    }
