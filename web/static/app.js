/**
 * ETF Momentum Alert — dashboard client
 */
const LS_KEY = "etf_momentum_watchlist_v1";
const LS_AUTO = "etf_momentum_auto_refresh_v1";
const LS_INTERVAL = "etf_momentum_auto_interval_v1";

const grid = document.getElementById("grid");
const emptyState = document.getElementById("empty-state");
const symbolInput = document.getElementById("symbol-input");
const addForm = document.getElementById("add-form");
const btnRefresh = document.getElementById("btn-refresh");
const sessionInfo = document.getElementById("session-info");
const refreshInfo = document.getElementById("refresh-info");
const rsStrip = document.getElementById("rs-strip");
const rsFill = document.getElementById("rs-fill");
const rsMarker = document.getElementById("rs-marker");
const rsMeta = document.getElementById("rs-meta");
const rsMessage = document.getElementById("rs-message");
const rsHint = document.getElementById("rs-hint");
const autoRefreshCb = document.getElementById("auto-refresh");
const autoInterval = document.getElementById("auto-interval");

let watchlist = [];
let autoTimer = null;

function loadWatchlist() {
  try {
    const raw = localStorage.getItem(LS_KEY);
    if (raw) {
      watchlist = JSON.parse(raw);
      if (!Array.isArray(watchlist)) watchlist = [];
    } else {
      watchlist = [];
    }
  } catch {
    watchlist = [];
  }
}

async function seedDefaultsIfEmpty() {
  if (watchlist.length > 0) return;
  try {
    const r = await fetch("/api/defaults");
    if (r.ok) {
      const j = await r.json();
      watchlist = j.symbols || [];
      saveWatchlist();
    }
  } catch {
    watchlist = ["SPY", "QQQ", "IWM"];
    saveWatchlist();
  }
}

function saveWatchlist() {
  localStorage.setItem(LS_KEY, JSON.stringify(watchlist));
}

function normalizeSymbol(s) {
  return String(s || "")
    .trim()
    .toUpperCase()
    .replace(/\s+/g, "");
}

function validateSymbol(s) {
  if (!s || s.length > 12) return false;
  return /^[A-Z0-9.]+$/.test(s);
}

function addSymbol(s) {
  const sym = normalizeSymbol(s);
  if (!validateSymbol(sym)) {
    alert("Enter a valid ticker (letters, numbers, optional dot).");
    return;
  }
  if (watchlist.includes(sym)) {
    symbolInput.value = "";
    return;
  }
  watchlist.push(sym);
  saveWatchlist();
  symbolInput.value = "";
  fetchAnalysis();
}

function removeSymbol(sym) {
  watchlist = watchlist.filter((x) => x !== sym);
  saveWatchlist();
  fetchAnalysis();
}

function stanceClass(stance) {
  const k = String(stance || "neutral").toLowerCase().replace(/\s+/g, "-");
  return `stance stance-${k}`;
}

function formatPctDisplay(n) {
  if (n == null || Number.isNaN(n)) return "—";
  const sign = n > 0 ? "+" : "";
  return `${sign}${n}%`;
}

function renderCardOk(data) {
  const sym = data.symbol;
  const pct = data.pct_vs_prev_display;
  const changeCls =
    pct == null ? "" : pct >= 0 ? "pos" : "neg";
  const gap = data.gap_pct_display;
  const gapCls = gap == null ? "" : gap >= 0 ? "pos" : "neg";
  const vwapPct = data.vs_vwap_pct;
  const vwapCls =
    vwapPct == null ? "" : vwapPct >= 0 ? "pos" : "neg";

  const alerts =
    data.lines && data.lines.length
      ? `<ul class="alerts">${data.lines.map((l) => `<li>${escapeHtml(l)}</li>`).join("")}</ul>`
      : "<p class=\"muted\" style=\"font-size:0.8rem;margin:0\">No alert lines.</p>";

  return `
    <article class="card" data-symbol="${escapeHtml(sym)}">
      <button type="button" class="card-remove" title="Remove ${escapeHtml(sym)}" aria-label="Remove ${escapeHtml(sym)}">×</button>
      <div class="card-header">
        <span class="card-symbol">${escapeHtml(sym)}</span>
        <span class="card-change ${changeCls}">${formatPctDisplay(pct)}</span>
      </div>
      <div class="${stanceClass(data.stance)}">${escapeHtml(data.stance || "neutral")}</div>
      <div class="stats">
        <div>
          <span class="stat-label">Gap vs prior</span>
          <span class="stat-val ${gapCls}">${formatPctDisplay(gap)}</span>
        </div>
        <div>
          <span class="stat-label">vs VWAP (%)</span>
          <span class="stat-val ${vwapCls}">${vwapPct == null ? "—" : `${vwapPct >= 0 ? "+" : ""}${vwapPct}%`}</span>
        </div>
        <div>
          <span class="stat-label">PM High</span>
          <span class="stat-val">${data.premarket_high != null ? data.premarket_high.toFixed(2) : "—"}</span>
        </div>
        <div>
          <span class="stat-label">PM Low</span>
          <span class="stat-val">${data.premarket_low != null ? data.premarket_low.toFixed(2) : "—"}</span>
        </div>
      </div>
      ${alerts}
      <div class="trend-lines">
        <div>Daily: ${escapeHtml(data.daily_trend || "—")}</div>
        <div>5m: ${escapeHtml(data.intraday_trend || "—")}</div>
      </div>
    </article>
  `;
}

function renderCardErr(symbol, err) {
  return `
    <article class="card card-error" data-symbol="${escapeHtml(symbol)}">
      <button type="button" class="card-remove" title="Remove ${escapeHtml(symbol)}" aria-label="Remove ${escapeHtml(symbol)}">×</button>
      <div class="card-header">
        <span class="card-symbol">${escapeHtml(symbol)}</span>
      </div>
      <p class="error-msg">${escapeHtml(err)}</p>
    </article>
  `;
}

function escapeHtml(s) {
  const d = document.createElement("div");
  d.textContent = s;
  return d.innerHTML;
}

function updateRsStrip(rs) {
  rsHint.classList.add("hidden");
  rsHint.textContent = "";

  if (!rs || rs.hint) {
    rsStrip.classList.add("hidden");
    if (rs && rs.hint) {
      rsHint.textContent = rs.hint;
      rsHint.classList.remove("hidden");
    }
    return;
  }

  if (!rs.visible) {
    rsStrip.classList.add("hidden");
    return;
  }

  rsStrip.classList.remove("hidden");
  const spread = rs.spread_pct_points;
  const clamp = (x, lo, hi) => Math.min(hi, Math.max(lo, x));
  const pct =
    spread == null ? 0 : clamp(spread, -2, 2);

  const pctNorm = spread == null ? 50 : 50 + (pct / 4) * 100;
  const leftPct = clamp(pctNorm, 5, 95);
  rsMarker.style.left = `${leftPct}%`;

  rsFill.classList.remove("iwm-stronger");
  if (spread != null && spread < 0) {
    const w = clamp((Math.abs(spread) / 2) * 50, 8, 50);
    rsFill.style.width = `${w}%`;
    rsFill.style.left = "0";
    rsFill.style.right = "auto";
  } else if (spread != null && spread > 0) {
    const w = clamp((spread / 2) * 50, 8, 50);
    rsFill.style.width = `${w}%`;
    rsFill.classList.add("iwm-stronger");
  } else {
    rsFill.style.width = "8%";
    rsFill.style.left = "46%";
  }

  const iwm = rs.iwm_pct_vs_prior;
  const spy = rs.spy_pct_vs_prior;
  rsMeta.textContent =
    iwm != null && spy != null
      ? `IWM ${iwm >= 0 ? "+" : ""}${iwm}% vs prior · SPY ${spy >= 0 ? "+" : ""}${spy}% vs prior${
          rs.spy_fetched_for_benchmark ? " (SPY fetched for benchmark)" : ""
        }`
      : "";
  rsMessage.textContent = rs.message || "";

  if (spread != null) {
    const sign = spread >= 0 ? "+" : "";
    rsMessage.textContent =
      (rs.message ? rs.message + " · " : "") +
      `Spread: ${sign}${spread} pp (IWM − SPY, % vs prior close)`;
  }
}

async function fetchAnalysis() {
  if (watchlist.length === 0) {
    grid.innerHTML = "";
    emptyState.classList.remove("hidden");
    sessionInfo.textContent = "Session: —";
    rsStrip.classList.add("hidden");
    return;
  }

  emptyState.classList.add("hidden");
  btnRefresh.disabled = true;
  grid.innerHTML =
    '<p class="muted" style="grid-column:1/-1">Loading…</p>';

  try {
    const r = await fetch("/api/analyze", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ symbols: watchlist }),
    });
    if (!r.ok) {
      const t = await r.text();
      throw new Error(t || r.statusText);
    }
    const data = await r.json();

    const now = new Date();
    const et = new Intl.DateTimeFormat("en-US", {
      timeZone: "America/New_York",
      dateStyle: "medium",
      timeStyle: "short",
    }).format(now);
    refreshInfo.textContent = `Last refresh: ${et} ET`;

    if (data.session_date) {
      sessionInfo.textContent = `Session (data): ${data.session_date}`;
    }

    updateRsStrip(data.relative_strength || {});

    const parts = [];
    for (const item of data.results || []) {
      if (item.ok && item.data) {
        parts.push(renderCardOk(item.data));
      } else {
        parts.push(renderCardErr(item.symbol || "?", item.error || "Error"));
      }
    }
    grid.innerHTML = parts.join("");

    grid.querySelectorAll(".card-remove").forEach((btn) => {
      btn.addEventListener("click", () => {
        const card = btn.closest(".card");
        const sym = card && card.getAttribute("data-symbol");
        if (sym) removeSymbol(sym);
      });
    });
  } catch (e) {
    grid.innerHTML = `<p class="card-error" style="padding:1rem">Failed to load: ${escapeHtml(
      String(e.message || e)
    )}</p>`;
  } finally {
    btnRefresh.disabled = false;
  }
}

function setupAutoRefresh() {
  const enabled = localStorage.getItem(LS_AUTO) === "1";
  const mins = localStorage.getItem(LS_INTERVAL) || "5";
  autoRefreshCb.checked = enabled;
  autoInterval.value = ["3", "5", "15"].includes(mins) ? mins : "5";

  autoRefreshCb.addEventListener("change", () => {
    localStorage.setItem(LS_AUTO, autoRefreshCb.checked ? "1" : "0");
    scheduleAuto();
  });
  autoInterval.addEventListener("change", () => {
    localStorage.setItem(LS_INTERVAL, autoInterval.value);
    scheduleAuto();
  });

  scheduleAuto();
}

function scheduleAuto() {
  if (autoTimer) {
    clearInterval(autoTimer);
    autoTimer = null;
  }
  if (!autoRefreshCb.checked || watchlist.length === 0) return;
  const ms = parseInt(autoInterval.value, 10) * 60 * 1000;
  autoTimer = setInterval(() => fetchAnalysis(), ms);
}

addForm.addEventListener("submit", (e) => {
  e.preventDefault();
  addSymbol(symbolInput.value);
  scheduleAuto();
});

btnRefresh.addEventListener("click", () => fetchAnalysis());

loadWatchlist();
seedDefaultsIfEmpty().then(() => {
  setupAutoRefresh();
  fetchAnalysis();
});
