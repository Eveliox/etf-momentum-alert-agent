# ETF Momentum Alert

Python CLI that pulls ETF data with **yfinance** (no API key), evaluates session-style signals, and prints human-readable lines and a **stance** per symbol.

**Not financial advice.** For education and automation scaffolding only.

## Requirements

- **Python 3.10+**
- Windows PowerShell (paths below use your project folder)

## Install

```powershell
cd "C:\Users\eveli\OneDrive\Desktop\ETF Momentum Alert Agent"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Optional: copy `.env.example` to `.env` and add keys if you later swap to Polygon/Alpaca (not used in v1).

## Run

```powershell
python main.py
```

Default symbols: `SPY`, `QQQ`, `IWM`, `DIA`, `XLF`, `XLK`, `XLE`.

```powershell
python main.py --symbols SPY,QQQ
python -m etf_momentum
```

Re-run on an interval (seconds), e.g. every 5 minutes:

```powershell
python main.py --loop 300
```

Use **Ctrl+C** to stop a loop.

### Windows Task Scheduler (optional)

1. Open Task Scheduler → **Create Basic Task**.
2. Trigger: daily (or at log on) at your desired time.
3. Action: **Start a program**.
4. Program: `C:\Users\eveli\OneDrive\Desktop\ETF Momentum Alert Agent\.venv\Scripts\python.exe`
5. Arguments: `main.py`
6. Start in: `C:\Users\eveli\OneDrive\Desktop\ETF Momentum Alert Agent`

Or run `pythonw` / a wrapper script if you want no console window (not included).

## Market hours and assumptions

- **Timezone:** `America/New_York` (US/Eastern) for session boundaries.
- **Premarket window:** **04:00–09:30** ET (bars with timestamp `t` where `04:00 <= t < 09:30` on that calendar date). Premarket high/low are the max/min **High**/**Low** of 5m bars in that window for the **session date** being analyzed.
- **Regular session (RTH):** **09:30–16:00** ET for VWAP and RTH open.
- **Session date:** Latest calendar date that appears in the **5m intraday** feed (so on weekends you typically see the last trading day in the data).

## Data source limitations (yfinance)

- **No API key**; convenient but **not** a guaranteed real-time professional feed.
- **Delayed / aggregated** data is possible depending on symbol and Yahoo’s feed; **premarket** coverage can be **incomplete or missing** for some symbols or times.
- **Intraday history** length is limited (we use **5m** bars, **5d** lookback for volume baselines).
- If bars are missing, signals degrade gracefully (e.g. “n/a”, fewer lines).

## Signal definitions (summary)

| Signal | Definition (code documents details) |
|--------|-------------------------------------|
| Price vs prior close | Last 5m close vs **prior daily** close (from daily history). |
| Gap | RTH **open** vs prior daily close (when RTH bars exist). |
| Volume spike | Last bar volume vs **average volume at the same clock time (HH:MM)** on **prior** days in the 5m history; spike if ratio ≥ **1.8×** (see `config.py`). |
| Premarket breakout | Last price **>** premarket high or **<** premarket low. |
| Daily MA trend | **20** and **50** **SMA** on daily closes; stacked MAs = trend. |
| Intraday MA | **9** / **21** **EMA** on 5m closes for the session. |
| VWAP | **RTH-only** session VWAP from 09:30 using typical price \((H+L+C)/3\). “Weak below VWAP” if close &lt; VWAP × (1 − **0.08%**). |
| Relative strength | **IWM vs SPY**: difference in **% vs prior close**; notable if \|diff\| ≥ **0.15%**. |

**Stance** uses a simple **confluence score** (VWAP, prior close, daily MAs, premarket levels, volume). Ties map to **neutral** or **watch for continuation / reversal** at intermediate scores.

## Web dashboard

A small **FastAPI** app serves a **dark-themed** dashboard (static HTML/CSS/JS): add/remove any tickers, persist the watchlist in **localStorage**, and **Refresh** or optional **auto-refresh** (3 / 5 / 15 minutes; off by default to avoid hammering Yahoo).

**First visit:** if the browser has no saved list, the UI loads the same **default seven** symbols as the CLI (`SPY`, `QQQ`, `IWM`, …).

**Relative strength strip:** If **IWM** is on the watchlist, **SPY** is fetched in the background when needed; the strip shows **IWM − SPY** spread in **percentage points** vs prior close (same idea as the CLI). If neither symbol is analyzed successfully, a short hint may appear.

**Card “vs VWAP (%)”:** \((\text{last} - \text{VWAP}) / \text{VWAP} \times 100\), using RTH session VWAP from the core package. **Gap vs prior** is RTH open vs previous daily close, shown as a percent.

### Run the web app (Windows PowerShell)

```powershell
cd "C:\Users\eveli\OneDrive\Desktop\ETF Momentum Alert Agent"
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m uvicorn web.main:app --reload --host 127.0.0.1 --port 8000
```

Open **http://127.0.0.1:8000/** in your browser.

#### If you see `WinError 10013` on Windows

Usually **port 8000 is already in use** (e.g. another `uvicorn` still running). Check and stop it:

```powershell
netstat -ano | findstr ":8000"
taskkill /PID <pid_from_last_column> /F
```

Or use a free port, e.g. **8080**:

```powershell
python -m uvicorn web.main:app --reload --host 127.0.0.1 --port 8080
```

Then open **http://127.0.0.1:8080/**.

**API (optional):**

- `GET /api/defaults` — recommended default symbol list
- `GET /api/symbols` — note that the watchlist is client-side; returns `recommended` list
- `POST /api/analyze` — body: `{"symbols": ["SPY", "AAPL", ...]}` (max 25) — JSON with per-symbol `ok`/`data` or `error`, plus `relative_strength` and `session_date`

## Layout

- `main.py` — CLI entrypoint
- `web/main.py` — FastAPI app + static dashboard
- `web/service.py` — batch analysis and JSON payloads
- `web/schemas.py` — request validation
- `web/static/` — `index.html`, `styles.css`, `app.js`
- `etf_momentum/config.py` — thresholds and universe
- `etf_momentum/fetch.py` — yfinance loading and timezone normalization
- `etf_momentum/indicators.py` — MA, VWAP, session filters
- `etf_momentum/rules.py` — signals and stance
- `etf_momentum/formatter.py` — stdout text
- `etf_momentum/cli.py` — argparse and optional loop

## Disclaimer

This software does not provide investment, tax, or legal advice. Markets involve risk. Past simulated signals are not indicative of future results. You are responsible for your own trading decisions.
