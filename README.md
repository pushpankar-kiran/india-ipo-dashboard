# India IPO Performance Dashboard

[![CI](https://github.com/pushpankar-kiran/india-ipo-dashboard/actions/workflows/ci.yml/badge.svg)](https://github.com/pushpankar-kiran/india-ipo-dashboard/actions/workflows/ci.yml)
[![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Code style: FastAPI](https://img.shields.io/badge/API-FastAPI-009688.svg)](https://fastapi.tiangolo.com/)

Track historical IPO performance, benchmark-adjusted against the Nifty 50,
compare upcoming IPOs against the past ones that resemble them, and get an
AI-written verdict grounded in those comparables.

Built in phases per [`india-ipo-dashboard-spec.md`](india-ipo-dashboard-spec.md).
**Phases 1–3 are complete** (100+ IPOs, tested core, analytics, and the AI
comparison layer).

## Screenshots

| Dashboard & Market Pulse | Price timeline & fundamentals | AI "similar past IPO" verdict |
|---|---|---|
| ![Dashboard](docs/screenshots/01-dashboard.png) | ![IPO detail](docs/screenshots/02-detail.png) | ![AI verdict](docs/screenshots/03-ai-verdict.png) |

## Architecture

A **hybrid** design: a deterministic, unit-tested core owns every number a
decision rests on, and (from Phase 3+) a Claude Agent SDK layer handles the
messy, judgement-heavy work — data ingestion and "similar IPO" comparison.
The AI layer never computes a return; it only proposes structured data that is
validated before the tested core does the maths.

```
app/
├── core/
│   ├── calculations.py   # pure, tested maths — single source of truth for every number
│   ├── models.py         # SQLModel schema (the contract every layer agrees on)
│   └── prices.py         # yfinance price checkpoints (only network-touching core module)
├── api/routes.py         # FastAPI JSON API (parameterised queries only)
├── data/
│   ├── seed_ipos.json    # curated starting dataset
│   └── seed.py           # loader + price refresh
├── config.py             # env-driven settings
├── db.py                 # engine / session
└── main.py               # FastAPI app + static hosting
static/                   # vanilla-JS dashboard (no build step)
tests/                    # pytest — calculations are tested explicitly
```

## What Phase 1 does

- A curated dataset of 100 recent mainboard IPOs, 2021–2026 (extend `seed_ipos.json` freely).
- Post-listing **price checkpoints** from yfinance: listing open/close, Day 5,
  Day 10, 1M, 6M, 1Y, current — each with % vs issue, % vs previous, and a
  **benchmark-adjusted** figure vs the Nifty 50 over the same window.
- A **filter/sort UI**: search, sector, year, board, issue-size band, time
  bucket (1M/6M/1Y/2Y/3Y+), and a raw-vs-benchmark-adjusted toggle.
- A detail drawer showing the full timeline per IPO.

GMP, subscription and fundamentals fields exist in the schema but are empty
until the Phase 4 ingestion agent fills them.

## Setup

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env        # optional — sensible defaults work out of the box
```

## Load data

```bash
python -m app.data.seed              # load seed + fetch prices from yfinance
python -m app.data.seed --no-prices  # offline: load records without prices
```

Re-running is idempotent (IPOs are matched on ticker and updated in place).

### Keeping prices fresh

```bash
python -m app.data.refresh        # re-fetch only rows with stale prices (>24h)
python -m app.data.refresh --all  # force-refresh every row
```

The server also refreshes stale rows automatically on startup (in the
background), and the UI shows a "prices as of …" timestamp so you always know
how current the data is. Schedule `python -m app.data.refresh` daily (Windows
Task Scheduler / cron) to keep it current unattended.

## Run

```bash
python run.py
```

Then open <http://127.0.0.1:8000>.

## Test

```bash
pytest
```

The calculation core is covered explicitly, including the edge cases the spec
calls out (missing data, zero base price, single data points).

## Data integrity & transparency

Every record is run through a validation layer (`app/core/validation.py`) at
load and refresh time. The key check **cross-verifies each hand-entered issue
price against the actual listing-day price from Yahoo Finance** — an implausible
listing gain almost always means a wrong issue price. Any record that fails a
check carries visible "needs review" flags instead of being silently trusted.

- Each IPO shows a **confidence** badge (high / review / low) and its data
  **provenance** in the detail drawer: prices & fundamentals are live from
  yfinance; issue price / size / dates are hand-curated.
- `GET /api/data-quality` returns a full transparency report — coverage,
  freshness, confidence breakdown, and every flagged record.

The seed figures (issue price, dates, issue size) are still a hand-curated
**starting point** — the cross-check confirms they're *consistent* with live
prices, not that every rupee is audited. Verify against a primary source before
relying on them for decisions. Post-listing prices and fundamentals are pulled
live from Yahoo Finance and are as accurate as that source.

## Configuration

All settings come from the environment (see `.env.example`). Nothing secret is
hardcoded, and `.env` is git-ignored from the first commit.

| Variable | Default | Meaning |
|---|---|---|
| `DATABASE_URL` | `sqlite:///./ipo.db` | SQLAlchemy DB URL |
| `BENCHMARK_TICKER` | `^NSEI` | Benchmark index (Nifty 50) |
| `PRICE_MAX_AGE_HOURS` | `24` | Cache staleness threshold |
| `HOST` / `PORT` | `127.0.0.1` / `8000` | Server bind |

## Disclaimer

This is a personal analytics project, **not investment advice**. Post-listing
prices come from Yahoo Finance; issue prices, issue sizes and dates in the seed
dataset are hand-curated from public records and should be verified against a
primary source before being relied upon. The AI "similar past IPO" verdict is a
grounded summary of historical comparables, not a recommendation or forecast.

## License

[MIT](LICENSE) © 2026 Pushpankar Kiran
