"""AI 'similar past IPO' verdict — the one place the LLM is used in Phase 3.

The deterministic similarity engine (core/similarity.py) decides WHICH past IPOs
are comparable and computes their real returns. This agent only writes a short,
grounded prose verdict on top of that data. It is told to use only the numbers
provided and never to invent figures or give buy/sell advice.

If the Claude Agent SDK is unavailable, unauthenticated, or errors, we fall back
to a deterministic template summary so the feature degrades gracefully rather
than breaking — and the response says which path produced it.
"""

from __future__ import annotations

import glob
import logging
import os
import shutil
from pathlib import Path
from typing import Optional

from app.core import calculations as calc

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = (
    "You are a neutral equity IPO analyst. You will be given an upcoming Indian "
    "IPO and (where available) its live GMP and subscription, a transparent "
    "heuristic's predicted listing gain, and a table of the most similar past "
    "IPOs with their ACTUAL returns. Write a concise 2-3 sentence verdict. "
    "Explain what the signals jointly suggest and whether they AGREE or CONFLICT "
    "(e.g. strong GMP but weak subscription). Rules: use ONLY the numbers "
    "provided; never invent prices, targets or figures; do not give "
    "buy/sell/hold advice; note when the sample is tiny or signals are missing."
)


def _find_cli() -> Optional[str]:
    """Locate the claude CLI the SDK should drive, most-reliable source first.

    1. The claude-agent-sdk's own bundled CLI (newer versions ship one).
    2. The legacy Claude desktop-app install (older machines).
    3. Anything named ``claude`` on PATH.
    """
    # 1. SDK-bundled CLI — sits next to the installed package.
    try:
        import claude_agent_sdk

        pkg = Path(claude_agent_sdk.__file__).parent
        for name in ("claude.exe", "claude"):
            bundled = pkg / "_bundled" / name
            if bundled.exists():
                return str(bundled)
    except Exception:
        pass

    # 2. Legacy desktop-app location: .../Claude/claude-code/<version>/claude.exe
    base = Path(os.path.expanduser("~")) / "AppData/Roaming/Claude/claude-code"
    candidates = glob.glob(str(base / "*" / "claude.exe"))
    if candidates:
        def ver_key(p: str):
            try:
                return tuple(int(x) for x in Path(p).parent.name.split("."))
            except ValueError:
                return (0,)

        return max(candidates, key=ver_key)

    # 3. PATH.
    return shutil.which("claude")


def _stats(similar: list[dict]) -> dict:
    listing = [r.get("listing_gain") for r in similar]
    current = [r.get("current_return") for r in similar]
    present = [v for v in listing if v is not None]
    return {
        "n": len(similar),
        "median_listing": calc.median_or_none(listing),
        "median_current": calc.median_or_none(current),
        "pct_positive_listing": calc.pct_positive(listing),
        # Count form, so a 5-IPO sample isn't shown as a falsely precise %.
        "positive_count": sum(1 for v in present if v > 0),
        "positive_of": len(present),
    }


def _table(similar: list[dict]) -> str:
    lines = ["company | sector | issue_size_cr | listing_gain% | return_since_issue% | similarity"]
    for r in similar:
        lines.append(
            f"{r.get('company')} | {r.get('sector')} | {r.get('issue_size_cr')} | "
            f"{r.get('listing_gain')} | {r.get('current_return')} | {r.get('similarity')}"
        )
    return "\n".join(lines)


def _fallback_verdict(
    upcoming: dict, similar: list[dict], stats: dict, prediction: Optional[dict] = None
) -> str:
    if not similar:
        return (
            "No closely comparable past IPOs were found in the dataset, so no "
            "peer-based read is available yet."
        )
    ml = stats["median_listing"]
    mc = stats["median_current"]
    pp = stats["pct_positive_listing"]
    parts = []
    if prediction and prediction.get("predicted_listing_gain") is not None:
        parts.append(
            f"Heuristic estimate: ~{prediction['predicted_listing_gain']:+.0f}% on listing "
            f"({prediction['rating']}/5, {prediction['confidence']} confidence)."
        )
    parts.append(
        f"Across {stats['n']} comparable past IPO(s) in {upcoming.get('sector')}, "
        f"the median listing gain was {ml if ml is not None else 'n/a'}% and the "
        f"median return since issue was {mc if mc is not None else 'n/a'}%."
    )
    if stats.get("positive_of"):
        parts.append(
            f"{stats['positive_count']} of {stats['positive_of']} opened above their issue price."
        )
    parts.append("(Deterministic summary — AI verdict unavailable.)")
    return " ".join(parts)


def _signals_block(upcoming: dict, prediction: Optional[dict]) -> str:
    lines = []
    gmp = upcoming.get("gmp")
    sub = upcoming.get("subscription_overall")
    lines.append(f"GMP: {('Rs' + str(gmp)) if gmp is not None else 'n/a'}")
    lines.append(f"Overall subscription: {(str(sub) + 'x') if sub is not None else 'n/a'}")
    if prediction and prediction.get("predicted_listing_gain") is not None:
        lines.append(
            f"Heuristic predicted listing gain: {prediction['predicted_listing_gain']:+.1f}% "
            f"(range {prediction['low']:+.0f}..{prediction['high']:+.0f}%), "
            f"rating {prediction['rating']}/5, confidence {prediction['confidence']}"
        )
    return " | ".join(lines)


async def generate_verdict(
    upcoming: dict,
    similar: list[dict],
    prediction: Optional[dict] = None,
    model: str = "sonnet",
) -> dict:
    """Return {'verdict', 'source', 'model', 'stats'} for an upcoming IPO."""
    stats = _stats(similar)
    result = {"stats": stats, "model": None, "source": "fallback"}

    if not similar:
        result["verdict"] = _fallback_verdict(upcoming, similar, stats, prediction)
        return result

    try:
        from claude_agent_sdk import (
            AssistantMessage,
            ClaudeAgentOptions,
            TextBlock,
            query,
        )
    except ImportError:
        logger.info("claude_agent_sdk not installed; using fallback verdict")
        result["verdict"] = _fallback_verdict(upcoming, similar, stats, prediction)
        return result

    cli = _find_cli()
    if not cli:
        logger.warning("claude.exe not found; using fallback verdict")
        result["verdict"] = _fallback_verdict(upcoming, similar, stats, prediction)
        return result

    prompt = (
        f"UPCOMING IPO: {upcoming.get('company')} | sector {upcoming.get('sector')} "
        f"| board {upcoming.get('board')} | issue size ~Rs{upcoming.get('issue_size_cr')} cr\n\n"
        f"LIVE SIGNALS: {_signals_block(upcoming, prediction)}\n\n"
        f"MOST SIMILAR PAST IPOs (actual outcomes):\n{_table(similar)}\n\n"
        "Write the 2-3 sentence verdict."
    )
    options = ClaudeAgentOptions(
        system_prompt=_SYSTEM_PROMPT,
        model=model,
        allowed_tools=[],
        max_turns=1,
        permission_mode="bypassPermissions",
        cli_path=cli,
    )

    try:
        text = ""
        async for msg in query(prompt=prompt, options=options):
            if isinstance(msg, AssistantMessage):
                for block in msg.content:
                    if isinstance(block, TextBlock):
                        text += block.text
        text = text.strip()
        if text:
            result["verdict"] = text
            result["source"] = "ai"
            result["model"] = model
            return result
        logger.warning("Empty AI verdict; using fallback")
    except Exception as exc:  # auth expired, timeout, subprocess error, etc.
        logger.warning("AI verdict failed (%s); using fallback", exc)

    result["verdict"] = _fallback_verdict(upcoming, similar, stats, prediction)
    return result
