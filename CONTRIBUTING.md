# Contributing

Thanks for your interest in improving the India IPO Dashboard.

## Development setup

```bash
python -m venv .venv
.venv\Scripts\activate        # Windows  (source .venv/bin/activate on macOS/Linux)
pip install -r requirements.txt
python -m app.data.seed       # load the dataset + fetch prices
python run.py                 # http://127.0.0.1:8000
```

## Ground rules

This project follows a **hybrid** architecture, and one rule matters above all:

> The deterministic core (`app/core/`) owns every number a decision rests on.
> The AI layer (`app/agents/`) only writes prose grounded in that data — it must
> never compute a return or decide a match.

Concretely:

- **Calculations go in `app/core/` and must have unit tests.** Anything that
  produces a figure shown to the user (returns, benchmark adjustment,
  aggregates, similarity scores) needs a test in `tests/`.
- **No secrets in source.** Config comes from environment variables (see
  `.env.example`). Never commit `.env`, `*.db`, or credentials.
- **Scraped / external data is untrusted** — validate before it reaches the DB.
- **No silent failures.** Network code degrades gracefully and logs; the UI
  shows "data unavailable" rather than a broken view.

## Before you open a PR

```bash
pytest -q          # all tests must pass
```

- Keep one logical change per commit with a clear message.
- Update the `README.md` and `CHANGELOG.md` if behaviour or setup changes.
- If you add a calculation, add its test in the same PR.

## Data accuracy

Seed issue prices, sizes and dates are hand-curated from public records and may
contain errors — corrections (with a source) are very welcome. Post-listing
prices come live from Yahoo Finance via `yfinance`.
