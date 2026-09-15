# India IPO Performance Dashboard

Track historical IPO performance, benchmark-adjusted against the Nifty 50, and
(in later phases) compare upcoming IPOs against the past ones that resemble them.

This repository is being built in phases per [`india-ipo-dashboard-spec.md`](india-ipo-dashboard-spec.md).
**You are looking at Phase 1.**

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

## Data accuracy

The seed figures (issue price, dates, issue size) come from public records and
are a **starting point** — verify them against a primary source before relying
on them. Post-listing prices are pulled live from Yahoo Finance and are as
accurate as that source.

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
