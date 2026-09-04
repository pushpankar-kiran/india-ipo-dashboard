# India IPO Performance Dashboard — Build Spec

Use this as the working spec to hand to Claude Code. It merges your original requirements with the gaps identified, organized so you can build in phases.

---

## 1. Core Purpose

Track historical IPO performance across time buckets, compare upcoming IPOs against similar past ones, and support go/no-go decisions using benchmark-adjusted, sector-aware data — not just raw price movement.

---

## 2. Data Model — Per IPO Record

### A. Pre-Listing Details
- Company name, sector/industry (standardized taxonomy, e.g. NSE sector classification)
- Mainboard or SME classification
- Price band (min–max), final issue price
- Lot size
- Issue size — fresh issue amount, offer-for-sale amount, total
- Face value
- IPO open date, close date, allotment date, listing date
- Listing exchange(s): NSE / BSE / both
- Registrar name
- Lead manager(s) / merchant banker(s)
- DRHP/RHP link (for reference, not scraping full text)
- Objects of the issue (short summary — what funds will be used for)

### B. Demand & Sentiment Indicators
- **Grey Market Premium (GMP)** — daily GMP leading up to listing, and GMP on listing eve
- **Subscription data** — subscription multiple by category: Retail, NII/HNI, QIB, Employee, Overall
- Anchor investor allocation amount and key anchor names
- Number of applications received (if available)

### C. Fundamentals (for correlating financials with outcome)
- Revenue growth (YoY, last 2–3 years)
- PAT (profit after tax) trend
- P/E ratio at issue price
- RoE
- Debt/Equity ratio
- Promoter shareholding — pre-issue % and post-issue %
- Promoter lock-in expiry date(s) — flag this on the timeline, since expiry often triggers price drops

### D. Price Performance Timeline
For each checkpoint, capture: **absolute price, % change from issue price, % change from previous checkpoint, and benchmark-adjusted % change (vs Nifty 50 / sector index over same window)**

| Checkpoint | Fields |
|---|---|
| Issue price | baseline |
| Listing day open | price, % gain/loss vs issue |
| Listing day close | price, % change |
| Day 1 high/low | price range, intraday volatility |
| Day 5 | price, % change |
| Day 10 | price, % change |
| 1 month | price, % change |
| 6 months | price, % change |
| 1 year | price, % change |
| Current price | price, % change since issue, % change since listing |
| Benchmark (Nifty/Sensex/sector index) | same-window % change for comparison |

### E. Classification Tags (for filtering/comparison)
- Sector/Industry
- Mainboard vs SME
- Issue size band (e.g. <100Cr, 100–500Cr, 500–1000Cr, 1000Cr+)
- Lead manager
- Listing year

---

## 3. Filters & Views

- **Time bucket filter**: 1M / 6M / 1Y / 2Y / 3Y+ (as originally specified)
- Sector/industry filter
- Mainboard vs SME toggle
- Issue size band filter
- Sort by: best performer, worst performer, highest GMP, highest subscription, most recent
- **Benchmark-adjusted view toggle** — show raw returns vs. show returns relative to Nifty/sector index
- Search by company name

---

## 4. Upcoming IPO Module

- List of IPOs currently open or announced (open date, close date, expected listing date)
- Price band, lot size, issue size
- Live GMP (if data source supports it)
- Live subscription status (if data source supports it)
- **"Compare to similar past IPOs"** — auto-surface 3–5 historical IPOs matching sector + issue size band, showing how they performed at each checkpoint. This is your key differentiator vs. existing GMP-only trackers.
- Watchlist + basic alert (open/close/listing date reminders)

---

## 5. Analytics/Insights Layer (optional but high-value)

- Sector-wise average return at each checkpoint (e.g. "Tech IPOs average +12% by Day 10 vs market -2%")
- Correlation view: GMP level vs actual listing-day gain (does high GMP reliably predict pop?)
- Subscription multiple vs listing-day return correlation
- Lead manager track record (average return across IPOs they've managed)

---

## 6. Data Sourcing — Decide This First

No free official API exists for Indian IPO issue-level data (GMP, subscription, fundamentals). Options:

1. **Scrape** sites like Chittorgarh, IPO Watch, InvestorGain — check each site's ToS/robots.txt before automating; some restrict scraping and rate-limit aggressively.
2. **Manual/semi-manual entry** — maintain a spreadsheet/DB you update weekly; slower but zero legal/technical risk.
3. **yfinance (`.NS` / `.BO` suffix)** — reliable and free for *post-listing* price history (Day 1 through current). This part doesn't need scraping.
4. **NSE's unofficial public endpoints** — usable for some listing-day and corporate data, but undocumented and can break without notice.
5. **Hybrid (recommended)**: yfinance for price checkpoints + manual/periodic entry for GMP, subscription, and fundamentals (these change less often and are harder to scrape reliably).

This decision determines your architecture (scheduler + scraper + DB vs. simpler manual-update flow) — settle it before UI work starts.

---

## 7. Competitor Positioning (what to differentiate on)

| Tool | Strength | Gap you can fill |
|---|---|---|
| Chittorgarh / IPOMatrix | Deepest historical archive, financials, anchor data | No personalized comparative analysis or custom visual filtering |
| IPO Watch / IPO Ji / IPO Premium | Live GMP, subscription tracking, alerts | Weak on long-term post-listing performance analysis |
| InvestorGain / Chanakya Ni Pothi | Real-time multi-center GMP | GMP only — no structured return tracking over time |
| Groww / INDmoney IPO section | Clean UI, easy apply | Basic historical view, no benchmark-adjusted returns |
| Trendlyne | Good post-listing charts | Paywalled for deeper analytics |

**Your edge:** benchmark-adjusted returns + custom time-bucket filtering + automatic "similar past IPO" comparison for upcoming issues, in one personal dashboard — nobody combines all three.

---

## 8. Features From International IPO Platforms (US: Renaissance Capital, IPOScoop, Stock Analysis)

These aren't common in Indian IPO trackers but are worth borrowing:

- **Predicted performance rating** — IPOScoop's "SCOOP Rating" gives upcoming IPOs a simple 1–5 star estimate of opening-day performance based on analyst consensus. You could build a lightweight version of this using your own GMP + subscription + sector-average data instead of analyst input.
- **Filing status pipeline** — track IPOs through stages: confidentially filed → publicly filed (DRHP submitted) → priced → listed → withdrawn/postponed. Most India-focused trackers only show "upcoming" and "listed"; showing withdrawn/postponed IPOs too gives a fuller picture of market sentiment.
- **Multi-metric historical comparison** — Renaissance Capital's IPO Pro compares a new IPO against past ones across ~26 metrics simultaneously (valuation, growth, margins, sector). Your "similar past IPO" feature (Section 4) should aim for this depth rather than just price-band/sector matching.
- **Deal/schedule change alerts** — real-time alerts specifically for price band revisions, date changes, and delays — not just open/close/listing reminders. Indian IPOs frequently revise price bands or postpone; this is a gap in most Indian tools too.
- **Aggregate market stats dashboard** — total IPOs per year/quarter, total capital raised, average first-day return for the period, sector breakdown of IPO count. Useful as a "market pulse" landing view before drilling into individual IPOs.
- **IPO index/benchmark of its own** — Renaissance runs an actual IPO Index (basket of recent IPOs) as a benchmark. You don't need to build a tradable index, but a simple internal "average return of all IPOs listed in period X" series is a useful benchmark alongside Nifty/sector index (Section 2D).
- **Downloadable/exportable datasets** — both Chittorgarh and Renaissance let users export data (CSV/Excel). Worth adding export for your own filtered views so you can do further analysis outside the dashboard.
- **Underwriter/lead-manager league table** — aggregate performance of IPOs by lead manager over time (you already had this as a single field; international tools present it as a ranked leaderboard, which is more useful for pattern-spotting).

---

## 9. Security Requirements

Hand these to Claude Code as non-negotiable build constraints, not afterthoughts.

### Secrets & configuration
- No API keys, DB credentials, or tokens hardcoded anywhere in source — use environment variables (`.env`) loaded via a config module.
- `.env` and any credentials file must be in `.gitignore` from the first commit — never pushed, not even once.
- Provide a `.env.example` with placeholder keys so the app is runnable without exposing real secrets.
- If deployed, use the hosting platform's secret manager (e.g. Vercel/Render/Fly env vars) rather than files on disk.

### Data layer
- All database queries parameterized — no string-concatenated SQL, ever (prevents SQL injection).
- Validate and sanitize every field coming from a scraper before it hits the DB — scraped HTML/text is untrusted input, treat it like user input.
- Enforce a schema (types, required fields, ranges) at the ingestion layer so malformed scraped data can't corrupt records silently.
- Least-privilege DB user for the app (read/write only to its own tables, not admin/root).

### Scraping-specific
- Respect `robots.txt` and each source site's rate limits — throttle requests, add delays, identify with a proper user-agent.
- Cache scraped data locally and re-fetch on a schedule (e.g. daily) rather than live-scraping on every user request — reduces load on source sites and your own risk of being blocked/rate-limited.
- Wrap all scrapers in try/except with graceful degradation — a broken scraper (site changed HTML) should log and skip, never crash the app or silently insert garbage data.
- Keep scraping logic isolated in its own module, so a ToS/legal decision to swap or drop a source doesn't touch the rest of the app.

### Web/app layer
- HTTPS only if deployed publicly — no plaintext HTTP.
- Sanitize/escape any user input before rendering (prevents XSS) — applies to search boxes, watchlist names, etc.
- If you add multi-user accounts later: hash passwords with bcrypt/argon2 (never plaintext or reversible encryption), use secure session cookies (`HttpOnly`, `Secure`, `SameSite`), and rate-limit login attempts.
- Set restrictive CORS — only allow your own frontend origin to call the API, not `*`.
- Generic error messages to the user; full stack traces only in server-side logs, never in API responses.
- If you add alerts/notifications via email, don't log or expose recipient lists in client-side code.

### Dependency hygiene
- Run `npm audit` / `pip-audit` (whichever stack) before each release and fix high/critical vulnerabilities.
- Pin dependency versions (lockfile committed) so builds are reproducible and you're not silently pulling in compromised updates.
- Keep the dependency list minimal — every added library is added attack surface.

### Logging & data privacy
- Don't log full request bodies, personal data, or secrets — log IDs/events, not payloads.
- If this ever tracks a user's watchlist/portfolio, treat that as personal financial data: don't share it across users, don't expose it via unauthenticated endpoints.

---

## 10. Code Quality Standards

### Structure
- Clear separation of concerns: `scraper/` (data ingestion), `data/` or `db/` (models, migrations), `api/` (endpoints/business logic), `ui/` (frontend). No scraping logic inside UI components, no DB queries inside scrapers.
- One source of truth for calculations (% change, benchmark-adjusted return, subscription multiple) — a shared utils/lib module, not duplicated inline in multiple places.

### Type safety & linting
- TypeScript (frontend) and/or Python type hints (backend) rather than untyped code — catches a large class of bugs before runtime.
- Linter + formatter enforced (ESLint + Prettier, or Black + Flake8/Ruff) with a pre-commit hook, so style issues never reach a commit.

### Testing
- Unit tests for every calculation function (price % change, benchmark-adjusted return, checkpoint aggregation) — these are the numbers you'll base decisions on, so they need to be provably correct, not eyeballed.
- Integration test for at least one full scraper → DB → API → UI path, using mocked/fixture data (not live scraping in tests).
- Test edge cases explicitly: IPO with no listing-day data yet, delisted/suspended stock, missing GMP, sector with only one historical data point.

### Error handling
- No silent failures — every catch block either logs meaningfully or surfaces a clear state to the UI ("data unavailable" rather than a blank/broken chart).
- Consistent error response shape from the API so the frontend can handle failures uniformly.

### Documentation & maintainability
- README covering setup, environment variables needed, and how to run the scraper/updater manually.
- Inline comments on any non-obvious logic (especially benchmark-adjustment math and similarity-matching logic for "similar past IPOs").
- Git history with meaningful commit messages, one logical change per commit — makes it easy to bisect if a data bug appears later.

### Review checklist before each phase ships
- [ ] No secrets in code or git history
- [ ] All new DB queries parameterized
- [ ] New scraper wrapped in error handling + rate limiting
- [ ] Calculation changes covered by a test
- [ ] Linter passes clean
- [ ] README updated if setup steps changed

---

## 11. Suggested Build Phases

1. **Phase 1** — Static historical dataset (manually curated, ~50–100 recent IPOs) + price timeline via yfinance + basic filter UI
2. **Phase 2** — Add sector/fundamentals fields, benchmark-adjusted returns, sort/rank views
3. **Phase 3** — Upcoming IPO module + "similar past IPO" multi-metric comparison logic
4. **Phase 4** — GMP/subscription data (scraped or manual) + analytics/correlation layer + own predicted-performance rating
5. **Phase 5** — Filing status pipeline (incl. withdrawn/postponed), schedule-change alerts, underwriter league table, aggregate market stats view
6. **Phase 6** — Watchlist, CSV export, polish
