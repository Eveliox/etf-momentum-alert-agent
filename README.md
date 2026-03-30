# ETF Momentum Alert

Session-style **context** for US tickers (ETFs or stocks): prior close, gap, premarket range, **RTH VWAP**, volume spikes, moving averages, and a simple **stance** — via **CLI** or a **web dashboard**. Data from **[yfinance](https://github.com/ranaroussi/yfinance)** (no API key).

> **Educational / tooling only — not financial advice.**

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)

## Why this exists

Outputs are framed as **bullish**, **bearish**, **neutral**, or **watch continuation / reversal**, with short reasons — useful for scanning a watchlist or learning how session metrics fit together.

## Features

| | CLI | Web dashboard |
|---|-----|----------------|
| **Symbols** | `--symbols A,B,C` | Add/remove tickers; list saved in **localStorage** |
| **Defaults** | SPY, QQQ, IWM, DIA, XLF, XLK, XLE | Same seven on first visit |
| **Output** | Text to stdout | Dark UI + **IWM vs SPY** strip when applicable |
| **Automation** | `--loop` (seconds) | Auto-refresh 3 / 5 / 15 min (**off** by default) |
| **API** | — | `POST /api/analyze` |

**Signals:** % vs prior close, gap (RTH open), premarket high/low (**04:00–09:30 ET**), breakout vs range, **RTH VWAP**, volume vs same time-of-day baseline, daily **20/50 SMA**, intraday **9/21 EMA** (5m), **IWM vs SPY** spread on **% vs prior close**. Details: [Signal definitions](#signal-definitions-summary) · **[`docs/CODE_WALKTHROUGH.md`](docs/CODE_WALKTHROUGH.md)**

## Quick start

```bash
git clone https://github.com/Eveliox/etf-momentum-alert-agent.git
cd etf-momentum-alert-agent
python -m venv .venv
```

**Windows (PowerShell)**

```powershell
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**macOS / Linux**

```bash
source .venv/bin/activate
pip install -r requirements.txt
```

Optional: copy `.env.example` to `.env` for future API keys (Polygon / Alpaca — not used in v1).

### CLI

```bash
python main.py
python main.py --symbols SPY,QQQ,AAPL
python main.py --loop 300   # seconds; Ctrl+C to stop
python -m etf_momentum
```

### Web dashboard

```bash
python -m uvicorn web.main:app --reload --host 127.0.0.1 --port 8000
```

Open **http://127.0.0.1:8000/**

<details>
<summary><b>Windows: WinError 10013 (port in use)</b></summary>

Another process is usually bound to **8000**. Either stop it:

```powershell
netstat -ano | findstr ":8000"
taskkill /PID <pid_from_last_column> /F
```

Or use another port:

```powershell
python -m uvicorn web.main:app --reload --host 127.0.0.1 --port 8080
```

Then open **http://127.0.0.1:8080/**
</details>

### REST API

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/api/defaults` | Default symbol list |
| `GET` | `/api/symbols` | Notes + `recommended` (watchlist is client-side) |
| `POST` | `/api/analyze` | `{"symbols":["SPY","AAPL"]}` — max **25**; returns per-symbol `ok` / `data` / `error`, `relative_strength`, `session_date` |

Example (PowerShell):

```powershell
curl.exe -s -X POST http://127.0.0.1:8000/api/analyze -H "Content-Type: application/json" -d "{\"symbols\":[\"SPY\",\"IWM\"]}"
```

## Project layout

```
├── main.py                 # CLI entry
├── requirements.txt
├── etf_momentum/           # Core library + CLI
├── web/                    # FastAPI + static UI
│   ├── main.py
│   ├── service.py
│   ├── schemas.py
│   └── static/
└── docs/
    └── CODE_WALKTHROUGH.md
```

## Market assumptions

- **Timezone:** `America/New_York`
- **Premarket:** 04:00 ≤ *t* &lt; 09:30 ET (5m bar filter)
- **RTH:** 09:30–16:00 ET for VWAP and RTH open
- **Session date:** Latest calendar day in the 5m feed (weekends → last session in data)

## Data limitations

yfinance may be **delayed**, **incomplete** (especially premarket), or **rate-limited**. This is not a professional market data product.

## Signal definitions (summary)

| Signal | Definition |
|--------|------------|
| vs prior close | Last 5m close vs prior **daily** close |
| Gap | RTH open vs prior daily close |
| Volume spike | vs same **HH:MM** on prior days; ≥ **1.8×** → spike (`etf_momentum/config.py`) |
| PM breakout | Last vs premarket high/low |
| Daily MA | 20 / 50 **SMA** |
| Intraday MA | 9 / 21 **EMA** (5m) |
| VWAP | RTH session VWAP; “weak below” if &lt; VWAP × (1 − **0.08%**) |
| Rel. strength | IWM − SPY on % vs prior; notable if \|diff\| ≥ **0.15%** |

**Stance:** Confluence score in `etf_momentum/rules.py`.

## Windows Task Scheduler (CLI only, optional)

1. Task Scheduler → **Create Basic Task**
2. Trigger: daily or at log on
3. Action: **Start a program**
4. **Program:** `...\etf-momentum-alert-agent\.venv\Scripts\python.exe`
5. **Arguments:** `main.py`
6. **Start in:** your project folder

Or run `pythonw` with a wrapper if you want no console (not included).

## Learn the code

See **[`docs/CODE_WALKTHROUGH.md`](docs/CODE_WALKTHROUGH.md)** for architecture, data flow, and exercises.

## Disclaimer

This software does **not** provide investment, tax, or legal advice. Markets involve risk. Market data may be wrong or stale. Past or simulated signals are not indicative of future results. You are responsible for your own decisions.

---
<sub>Python · FastAPI · yfinance</sub>
