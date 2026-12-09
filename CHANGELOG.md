# Changelog

All notable changes to this project are documented here.
The format is loosely based on [Keep a Changelog](https://keepachangelog.com/).

## [0.4.0] — 2026-12 — Trustworthiness: validation, freshness & transparency

### Added
- **Validation layer** (`app/core/validation.py`): every record is checked for
  consistency at load/refresh time, including a cross-check of each hand-entered
  issue price against the actual listing-day price from yfinance. Failures
  surface as visible "needs review" flags.
- **Automatic price freshness**: stale rows (>24h) refresh in the background on
  server startup; `python -m app.data.refresh` re-fetches stale rows on demand
  (`--all` forces every row). The UI shows a "prices as of …" timestamp.
- **Transparency**: a confidence badge (high/review/low) and data provenance in
  the detail drawer, plus a `GET /api/data-quality` report.

## [0.3.0] — 2026-09 — Phase 3: Upcoming module & AI comparison

### Added
- Deterministic **similarity engine** (`app/core/similarity.py`) scoring past
  IPOs by sector, board, and issue-size band.
- **Upcoming IPO module** — announced issues surfaced as cards, each matched to
  its most similar past IPOs.
- **AI "similar past IPO" verdict** via the Claude Agent SDK, grounded strictly
  on the comparison data (no buy/sell advice), with a deterministic fallback if
  the SDK is unavailable.
- `/api/upcoming` and `/api/upcoming/{id}/verdict` endpoints.

## [0.2.0] — 2026-09 — Phase 2: Fundamentals & analytics

### Added
- **Current fundamentals** snapshot per IPO from yfinance (market cap, P/E, P/B,
  RoE, D/E, 52-week range), shown in the detail drawer.
- **Market Pulse** analytics view: overall, by-year and by-sector aggregates
  (`app/core/analytics.py`).

## [0.1.0] — 2026-09 — Phase 1: Foundation

### Added
- FastAPI + SQLite (SQLModel) backend, vanilla-JS dashboard (no build step).
- Tested calculation core: % change, benchmark-adjusted return vs Nifty 50,
  issue-size bands, and split/bonus adjustment.
- ~100 curated mainboard IPOs (2021–2026) with live price checkpoints via
  yfinance.
- Filter / sort UI, benchmark-adjusted toggle, and per-IPO timeline drawer.
