"use strict";

const $ = (id) => document.getElementById(id);
const state = { benchAdj: false };

// ---- formatting helpers ----
const fmtPct = (v) => (v === null || v === undefined ? null : `${v > 0 ? "+" : ""}${v.toFixed(2)}%`);
const fmtNum = (v) => (v === null || v === undefined ? "—" : v.toLocaleString("en-IN"));
const fmtDate = (s) => (s ? new Date(s).toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" }) : "—");
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

function pctCell(v) {
  if (v === null || v === undefined) return '<span class="na">—</span>';
  const cls = v >= 0 ? "pos" : "neg";
  return `<span class="${cls}">${fmtPct(v)}</span>`;
}

// ---- data loading ----
function resetSelect(el) {
  // Keep the first static "All …" option; drop any previously-added ones.
  while (el.options.length > 1) el.remove(1);
}

async function loadMeta() {
  const m = await (await fetch("/api/meta")).json();
  const sec = $("sector"); resetSelect(sec);
  m.sectors.forEach((s) => sec.add(new Option(s, s)));
  const yr = $("year"); resetSelect(yr);
  m.years.forEach((y) => yr.add(new Option(y, y)));
  const band = $("size_band"); resetSelect(band);
  m.size_bands.forEach((b) => band.add(new Option(b, b)));
  const bkt = $("bucket"); resetSelect(bkt);
  m.buckets.forEach((b) => bkt.add(new Option(`Last ${b}`, b)));
  const asOf = m.prices_as_of ? ` · prices as of ${fmtDate(m.prices_as_of)}` : "";
  $("subtitle").textContent = `${m.total} mainboard IPOs · 2021–2026${asOf}`;
}

function currentQuery() {
  const p = new URLSearchParams();
  const map = { q: "q", sector: "sector", year: "year", board: "board", size_band: "size_band", bucket: "bucket", sort: "sort" };
  for (const [id, key] of Object.entries(map)) {
    const v = $(id).value;
    if (v) p.set(key, v);
  }
  return p.toString();
}

async function loadRows() {
  const data = await (await fetch(`/api/ipos?${currentQuery()}`)).json();
  const tbody = $("tbody");
  tbody.innerHTML = "";
  $("empty").hidden = data.count > 0;
  $("colReturn").textContent = state.benchAdj ? "Bench-adj" : "Since issue";

  data.results.forEach((r) => {
    const ret = state.benchAdj ? r.current_bench_adj : r.current_pct_vs_issue;
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td><span class="co">${esc(r.company)}<small>${esc(r.ticker)}</small></span></td>
      <td class="sector">${esc(r.sector)}</td>
      <td class="num">${fmtNum(r.issue_price)}</td>
      <td class="num sector">${fmtDate(r.listing_date)}</td>
      <td class="num">${pctCell(r.listing_gain_pct)}</td>
      <td class="num">${pctCell(ret)}</td>
      <td class="num"><span class="pill">${esc(r.issue_size_band || "—")}</span></td>`;
    tr.addEventListener("click", () => openDrawer(r.id));
    tbody.appendChild(tr);
  });
}

// ---- market pulse / analytics ----
async function loadAnalytics() {
  const a = await (await fetch("/api/analytics")).json();
  const o = a.overall;

  const tiles = [
    { l: "IPOs tracked", v: o.count, s: "2021 – 2026" },
    { l: "Avg listing gain", v: fmtPct(o.avg_listing_gain), s: `median ${fmtPct(o.median_listing_gain) ?? "—"}` },
    { l: "Positive listings", v: o.pct_positive_listing != null ? o.pct_positive_listing.toFixed(0) + "%" : "—", s: "opened above issue" },
    { l: "Best since issue", v: o.best ? fmtPct(o.best.current_return) : "—", s: o.best ? o.best.company : "" },
    { l: "Worst since issue", v: o.worst ? fmtPct(o.worst.current_return) : "—", s: o.worst ? o.worst.company : "" },
  ];
  $("tiles").innerHTML = tiles.map((t) => {
    const cls = typeof t.v === "string" && t.v.startsWith("-") ? "neg" : (typeof t.v === "string" && t.v.startsWith("+") ? "pos" : "");
    return `<div class="tile"><div class="tl">${esc(t.l)}</div><div class="tv ${cls}">${esc(t.v)}</div><div class="ts">${esc(t.s)}</div></div>`;
  }).join("");

  renderPulseTable($("byYear"), ["Year", "IPOs", "Avg list", "Avg now"], a.by_year.map((r) => [r.year, r.count, fmtPct(r.avg_listing_gain), fmtPct(r.avg_current_return)]));

  // Sector table with a small bar for count.
  const maxCount = Math.max(...a.by_sector.map((r) => r.count), 1);
  renderPulseTable($("bySector"), ["Sector", "IPOs", "Avg list", "Avg now"],
    a.by_sector.slice(0, 10).map((r) => [
      `<span class="bar" style="width:${Math.round((r.count / maxCount) * 34) + 4}px"></span>${esc(r.sector)}`,
      r.count, fmtPct(r.avg_listing_gain), fmtPct(r.avg_current_return),
    ]), true);
}

function renderPulseTable(el, headers, rows, rawFirst = false) {
  const head = `<thead><tr>${headers.map((h) => `<th>${h}</th>`).join("")}</tr></thead>`;
  const body = rows.map((r) => {
    const cells = r.map((c, i) => {
      if (i === 0) return `<td>${rawFirst ? c : esc(c)}</td>`;
      const s = c === null || c === undefined ? "—" : c;
      const cls = typeof s === "string" && s.startsWith("-") ? "neg" : (typeof s === "string" && s.startsWith("+") ? "pos" : "");
      return `<td class="${cls}">${esc(s)}</td>`;
    });
    return `<tr>${cells.join("")}</tr>`;
  }).join("");
  el.innerHTML = head + `<tbody>${body}</tbody>`;
}

// ---- upcoming IPOs + AI comparison ----
const upcomingById = {};

function makeUpcomingCard(u) {
  upcomingById[u.id] = u;
  const top = u.similar[0];
  const badge = u.phase === "upcoming" && u.open_date
    ? "Opens " + fmtDate(u.open_date)
    : u.status;
  const card = document.createElement("button");
  card.className = "up-card";
  card.type = "button";
  card.innerHTML = `
    <span class="status">${esc(badge)}</span>
    <h3>${esc(u.company)}</h3>
    <div class="usec">${esc(u.sector)}</div>
    <div class="umeta">
      <span>${u.issue_size_cr ? "~₹" + fmtNum(u.issue_size_cr) + " Cr" : "size TBD"}</span>
      <span class="match">${top ? u.similar.length + " similar ›" : "no match"}</span>
    </div>`;
  card.addEventListener("click", () => openUpcomingDrawer(u.id));
  return card;
}

async function loadUpcoming() {
  const data = await (await fetch("/api/upcoming")).json();
  const open = data.results.filter((r) => r.phase === "open");
  const upcoming = data.results.filter((r) => r.phase === "upcoming");

  const openGrid = $("openGrid");
  openGrid.innerHTML = "";
  $("openSec").hidden = false;
  if (open.length) open.forEach((u) => openGrid.appendChild(makeUpcomingCard(u)));
  else openGrid.innerHTML = `<div class="note">No IPOs are open for subscription right now.</div>`;

  const upGrid = $("upcomingGrid");
  upGrid.innerHTML = "";
  if (upcoming.length) {
    upcoming.forEach((u) => upGrid.appendChild(makeUpcomingCard(u)));
    $("upcomingSec").hidden = false;
  } else {
    $("upcomingSec").hidden = true;
  }
}

function openUpcomingDrawer(id) {
  const u = upcomingById[id];
  if (!u) return;

  const rows = u.similar.map((s) => `
    <tr>
      <td>${esc(s.company)}</td>
      <td>${pctCell(s.listing_gain)}</td>
      <td>${pctCell(s.current_return)}</td>
      <td>${s.similarity}</td>
    </tr>`).join("");

  $("drawerBody").innerHTML = `
    <div class="d-eyebrow">Upcoming · ${esc(u.status)}</div>
    <h2 class="d-title">${esc(u.company)}</h2>
    <div class="d-tick">${esc(u.sector)} · ${esc(u.board)}</div>

    <div class="d-kv">
      <div class="kv"><div class="k">Issue size (est.)</div><div class="v">${u.issue_size_cr ? "₹" + fmtNum(u.issue_size_cr) + " Cr" : "—"}</div></div>
      <div class="kv"><div class="k">Size band</div><div class="v">${esc(u.issue_size_band || "—")}</div></div>
      <div class="kv"><div class="k">Price band</div><div class="v">${u.price_band_min ? "₹" + u.price_band_min + "–" + u.price_band_max : "—"}</div></div>
      <div class="kv"><div class="k">Expected listing</div><div class="v" style="font-size:.85rem">${u.expected_listing_date ? fmtDate(u.expected_listing_date) : "TBA"}</div></div>
    </div>
    ${u.notes ? `<div class="note">${esc(u.notes)}</div>` : ""}

    <div class="d-sec">Predicted listing · heuristic</div>
    ${predictionBlock(u)}

    <div class="d-sec">Most similar past IPOs</div>
    ${rows ? `<table class="cptable">
      <thead><tr><th>Company</th><th>Listing</th><th>Since issue</th><th>Match</th></tr></thead>
      <tbody>${rows}</tbody></table>` : `<div class="note">No closely comparable past IPOs found.</div>`}

    <div class="d-sec">AI verdict</div>
    <div class="verdict" id="verdictArea">
      <button class="verdict-btn" id="verdictBtn">Generate AI verdict</button>
      <div class="verdict-note">A grounded read of the comparables above — written by Claude from these numbers only, no buy/sell advice.</div>
    </div>
  `;

  $("verdictBtn").addEventListener("click", () => runVerdict(id));
  $("drawer").hidden = false;
  $("backdrop").hidden = false;
}

function stars(n) {
  if (!n) return "—";
  return "★".repeat(n) + "☆".repeat(5 - n);
}

function predictionBlock(u) {
  const p = u.prediction;
  const sub = u.subscription_overall;
  const gmp = u.gmp;
  const sigLine = `GMP ${gmp != null ? "₹" + gmp : "—"} · Subscription ${sub != null ? sub + "×" : "—"}`;
  if (!p || p.predicted_listing_gain == null) {
    return `<div class="note">Not enough live signals yet (${esc(sigLine)}) to estimate a listing gain. The comparables below still apply.</div>`;
  }
  const g = p.predicted_listing_gain;
  const cls = g >= 0 ? "pos" : "neg";
  const factors = (p.factors || []).map((f) =>
    `<li>${esc(f.signal)} <b>${esc(f.value)}</b> → ${fmtPct(f.implies) ?? "—"}</li>`).join("");
  const tone = p.outlook_tone || "neutral";
  return `
    <div class="pred">
      <div class="pred-top">
        <div class="pred-stars" title="${p.rating}/5">${stars(p.rating)}</div>
        <div class="pred-gain ${cls}">${fmtPct(g)}<span class="pred-range">range ${fmtPct(p.low)} … ${fmtPct(p.high)}</span></div>
        <div class="pred-conf">${esc(p.confidence)} confidence</div>
      </div>
      ${p.outlook ? `<div class="pred-outlook tone-${esc(tone)}">${esc(p.outlook)}</div>` : ""}
      <div class="pred-sig">${esc(sigLine)}</div>
      ${factors ? `<ul class="pred-factors">${factors}</ul>` : ""}
      <div class="verdict-note">${esc(p.disclaimer || "")}</div>
    </div>`;
}

async function runVerdict(id) {
  const btn = $("verdictBtn");
  btn.disabled = true;
  btn.innerHTML = `<span class="spin"></span> Asking Claude…`;
  try {
    const v = await (await fetch(`/api/upcoming/${id}/verdict`)).json();
    const badge = v.source === "ai"
      ? `<span class="badge ai">✦ Claude ${esc(v.model || "")}</span>`
      : `<span class="badge fallback">deterministic fallback</span>`;
    const s = v.stats || {};
    $("verdictArea").innerHTML = `
      <div class="verdict-out">
        ${badge}
        <p>${esc(v.verdict)}</p>
        <div class="verdict-stats">
          <span>n=${s.n ?? "—"}</span>
          <span>median listing ${fmtPct(s.median_listing) ?? "—"}</span>
          <span>median since issue ${fmtPct(s.median_current) ?? "—"}</span>
          <span>${s.positive_of ? s.positive_count + " of " + s.positive_of + " opened positive" : ""}</span>
        </div>
      </div>
      <div class="verdict-note">Grounded in the comparables above. Not investment advice.</div>`;
  } catch (err) {
    $("verdictArea").innerHTML = `<div class="note">Could not generate a verdict right now (${esc(String(err))}).</div>`;
  }
}

// ---- detail drawer ----
const CP_LABELS = [
  ["listing_open", "Listing open"],
  ["listing_close", "Listing close"],
  ["day_5", "Day 5"],
  ["day_10", "Day 10"],
  ["month_1", "1 month"],
  ["month_6", "6 months"],
  ["year_1", "1 year"],
  ["current", "Current"],
];

async function openDrawer(id) {
  const d = await (await fetch(`/api/ipos/${id}`)).json();
  const cps = d.checkpoints || {};

  const rows = CP_LABELS.filter(([k]) => cps[k]).map(([k, label]) => {
    const c = cps[k];
    return `<tr><td>${label}</td><td>${fmtNum(c.price)}</td><td>${pctCell(c.pct_vs_issue)}</td><td>${pctCell(c.bench_adj)}</td></tr>`;
  }).join("");

  const priceNote = d.price_source === "yfinance"
    ? ""
    : `<div class="note">Price data unavailable for this ticker — checkpoints will populate once a price fetch succeeds.</div>`;

  $("drawerBody").innerHTML = `
    <div class="d-eyebrow">${esc(d.board)} · ${esc(d.exchange)}</div>
    <h2 class="d-title">${esc(d.company)}</h2>
    <div class="d-tick">${esc(d.ticker)} · listed ${fmtDate(d.listing_date)}</div>

    <div class="d-kv">
      <div class="kv"><div class="k">Issue price</div><div class="v">₹${fmtNum(d.issue_price)}</div></div>
      <div class="kv"><div class="k">Price band</div><div class="v">${d.price_band_min ? "₹" + d.price_band_min + "–" + d.price_band_max : "—"}</div></div>
      <div class="kv"><div class="k">Issue size</div><div class="v">${d.issue_size_cr ? "₹" + fmtNum(d.issue_size_cr) + " Cr" : "—"}</div></div>
      <div class="kv"><div class="k">Current price</div><div class="v">${d.current_price ? "₹" + fmtNum(d.current_price) : "—"}</div></div>
      <div class="kv"><div class="k">Listing gain</div><div class="v">${fmtPct(d.listing_gain_pct) ?? "—"}</div></div>
      <div class="kv"><div class="k">Since issue</div><div class="v">${fmtPct(d.current_pct_vs_issue) ?? "—"}</div></div>
    </div>

    <div class="d-sec">Price performance timeline</div>
    ${rows ? `<table class="cptable">
      <thead><tr><th>Checkpoint</th><th>Price ₹</th><th>vs issue</th><th>vs Nifty</th></tr></thead>
      <tbody>${rows}</tbody></table>` : `<div class="note">No checkpoint data yet.</div>`}
    ${priceNote}

    <div class="d-sec">Current fundamentals <span style="text-transform:none;letter-spacing:0;color:var(--ink-faint);font-weight:400">· live snapshot, not at-issue</span></div>
    ${fundamentalsBlock(d.fundamentals)}

    <div class="d-sec">Sentiment (GMP &amp; subscription)</div>
    <div class="note">GMP and subscription data arrive in Phase 4 via the ingestion agent — empty for now.</div>

    <div class="d-sec">Data &amp; sources</div>
    ${dataQualityBlock(d)}
  `;

  $("drawer").hidden = false;
  $("backdrop").hidden = false;
}

function fundamentalsBlock(f) {
  if (!f) return `<div class="note">No fundamentals available.</div>`;
  const cr = (v) => (v == null ? "—" : "₹" + fmtNum(Math.round(v)) + " Cr");
  const r2 = (v) => (v == null ? null : Math.round(v * 100) / 100);
  const x = (v, suf = "") => (v == null ? "—" : r2(v) + suf);
  const items = [
    ["Market cap", cr(f.market_cap_cr)],
    ["P/E (TTM)", x(f.current_pe)],
    ["P/B", x(f.current_pb)],
    ["RoE", x(f.current_roe, "%")],
    ["Debt/Equity", x(f.current_de)],
    ["Div yield", x(f.dividend_yield, "%")],
    ["52w high", f.high_52w == null ? "—" : "₹" + fmtNum(f.high_52w)],
    ["52w low", f.low_52w == null ? "—" : "₹" + fmtNum(f.low_52w)],
  ];
  const allEmpty = items.every(([, v]) => v === "—");
  if (allEmpty) return `<div class="note">Yahoo Finance returned no fundamentals for this ticker.</div>`;
  return `<div class="d-kv">${items.map(([k, v]) =>
    `<div class="kv"><div class="k">${k}</div><div class="v">${esc(v)}</div></div>`).join("")}</div>`;
}

const CONF = {
  high: ["conf-high", "✓ High confidence"],
  review: ["conf-review", "⚠ Needs review"],
  low: ["conf-low", "○ Low (no live prices)"],
};

function dataQualityBlock(d) {
  const [cls, label] = CONF[d.confidence] || CONF.low;
  const asOf = d.last_price_refresh ? fmtDate(d.last_price_refresh) : "—";
  const flags = (d.needs_review && d.needs_review.length)
    ? `<ul class="dq-flags">${d.needs_review.map((f) => `<li>${esc(f)}</li>`).join("")}</ul>`
    : "";
  return `
    <div class="dq">
      <span class="conf ${cls}">${label}</span>
      <table class="dq-table">
        <tr><td>Prices &amp; fundamentals</td><td>yfinance · live, as of ${asOf}</td></tr>
        <tr><td>Issue price / size / dates</td><td>hand-curated — cross-checked, verify before relying</td></tr>
      </table>
      ${flags}
    </div>`;
}

function closeDrawer() {
  $("drawer").hidden = true;
  $("backdrop").hidden = true;
}

// ---- refresh all data from the server ----
async function refreshAll() {
  const btn = $("refreshBtn");
  const label = $("refreshLabel");
  btn.classList.add("spinning");
  btn.disabled = true;
  label.textContent = "Refreshing…";
  try {
    await Promise.all([loadMeta(), loadRows(), loadAnalytics(), loadUpcoming()]);
    label.textContent = "Updated ✓";
    setTimeout(() => { label.textContent = "Refresh"; }, 1800);
  } catch (err) {
    console.error("refresh failed", err);
    label.textContent = "Retry";
    setTimeout(() => { label.textContent = "Refresh"; }, 1800);
  } finally {
    btn.classList.remove("spinning");
    btn.disabled = false;
  }
}

// ---- wiring ----
function init() {
  $("refreshBtn").addEventListener("click", refreshAll);
  ["q", "sector", "year", "board", "size_band", "bucket", "sort"].forEach((id) => {
    $(id).addEventListener("input", loadRows);
    $(id).addEventListener("change", loadRows);
  });
  $("benchToggle").addEventListener("change", (e) => {
    state.benchAdj = e.target.checked;
    loadRows();
  });
  $("reset").addEventListener("click", () => {
    $("filters").reset();
    loadRows();
  });
  $("drawerClose").addEventListener("click", closeDrawer);
  $("backdrop").addEventListener("click", closeDrawer);
  document.addEventListener("keydown", (e) => e.key === "Escape" && closeDrawer());

  $("pulseToggle").addEventListener("click", (e) => {
    const body = $("pulseBody");
    const hidden = !body.hidden;
    body.hidden = hidden;
    e.target.textContent = hidden ? "Show" : "Hide";
    e.target.setAttribute("aria-expanded", String(!hidden));
  });

  loadMeta().then(loadRows);
  loadAnalytics().catch((err) => console.error("analytics failed", err));
  loadUpcoming().catch((err) => console.error("upcoming failed", err));
}

init();
