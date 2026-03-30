# ETF Momentum Alert — Code walkthrough (learner guide)

This document explains how the **ETF Momentum Alert** Python CLI works end-to-end: where data comes from, how signals are computed, and how text is printed. It is written for someone who knows basic Python but may be new to **pandas**, **yfinance**, and **market timezones**.

---

## 1. Big picture

The program **downloads** historical and recent intraday ETF prices with **yfinance** (no API key), **normalizes** timestamps to **US/Eastern**, **computes** indicators (moving averages, VWAP, premarket range, volume baselines), **scores** a simple **stance** per symbol, and **prints** a human-readable report to the terminal. Data flows in one direction: **CLI orchestrates → fetch loads data → rules + indicators compute → formatter turns results into strings**.

**Data in → analysis → text out:** For each ticker, `fetch_symbol` builds a `FetchResult` (daily + 5m bars). `analyze_symbol` turns that into a `SymbolSignals` object (numbers, flags, stance). `format_report` joins all `SymbolSignals` into one multi-line string for **stdout**.

### Module diagram (ASCII)

```
┌─────────────┐     ┌──────────────┐     ┌─────────────────────────────┐
│  main.py    │────▶│  cli.py      │────▶│  fetch.py                   │
│  (entry)    │     │  parse_args  │     │  fetch_symbol, FetchResult  │
└─────────────┘     │  run_once    │     └──────────────┬──────────────┘
                    │  main loop   │                    │
                    └──────┬───────┘                    │
                           │                            ▼
                           │              ┌─────────────────────────────┐
                           │              │  rules.py                   │
                           ├─────────────▶│  analyze_symbol             │
                           │              │  SymbolSignals, stance      │
                           │              └──────┬──────────────────────┘
                           │                     │ uses
                           │                     ▼
                           │              ┌─────────────────────────────┐
                           │              │  indicators.py              │
                           │              │  SMA, EMA, VWAP, premarket  │
                           │              └──────┬──────────────────────┘
                           │                     │
                           ▼                     │
                    ┌──────────────┐              │
                    │ formatter.py│◀─────────────┘
                    │ format_report
                    └──────────────┘
```

### Module diagram (Mermaid)

```mermaid
flowchart LR
  subgraph entry
    A[main.py]
    B[etf_momentum/__main__.py]
  end
  C[cli.py]
  D[fetch.py]
  E[rules.py]
  F[indicators.py]
  G[formatter.py]
  A --> C
  B --> C
  C --> D
  C --> E
  E --> F
  C --> G
  E --> G
```

Both `main.py` and `etf_momentum/__main__.py` only import and run `main()` from `cli.py` (see `main.py` and `etf_momentum/__main__.py`).

---

## 2. How to run it (Windows PowerShell)

From the project folder (adjust the path if yours differs):

```powershell
cd "C:\Users\eveli\OneDrive\Desktop\ETF Momentum Alert Agent"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python main.py
```

Other useful commands:

| Command | What it does |
|--------|----------------|
| `python main.py` | Default universe from `DEFAULT_SYMBOLS` in `config.py` |
| `python main.py --symbols SPY,QQQ` | Only those tickers (comma-separated) |
| `python main.py --loop 300` | Re-run every 300 seconds until Ctrl+C |
| `python -m etf_momentum` | Same as `python main.py` (package `__main__` → `cli.main`) |

### stdout vs stderr

| Stream | What goes there | Where in code |
|--------|------------------|---------------|
| **stdout** | The full formatted report (the “ETF Momentum Alert - session summary” block) | `print(format_report(...), end="")` in `run_once` (`cli.py`) |
| **stderr** | Per-symbol errors (`[TICKER] fetch/analyze error: ...`), “No symbols processed”, loop banner, gentle warning if `--loop` &lt; 30s | `print(..., file=sys.stderr)` in `cli.py` |

So: **normal output = stdout**; **problems and meta messages = stderr**. That matters if you redirect output to a file: `python main.py > report.txt` captures the report; errors may still show on the console unless you redirect stderr too.

---

## 3. File-by-file tour

### `main.py`

```1:7:main.py
#!/usr/bin/env python3
"""ETF Momentum Alert — CLI entrypoint."""

from etf_momentum.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
```

| Item | Detail |
|------|--------|
| **Purpose** | Thin entrypoint so you can run `python main.py` from the project root. |
| **Calls** | Imports `main` from `etf_momentum.cli` and exits with its return code (`0` = success). |
| **Learning moments** | **`if __name__ == "__main__"`**: this block runs only when the file is executed directly, not when imported—standard pattern for scripts. **`raise SystemExit(main())`**: passes the integer exit code to the OS (useful in batch/Task Scheduler). **`from etf_momentum.cli import main`**: keeps heavy logic inside the package; `main.py` stays one line of logic. |

---

### `etf_momentum/cli.py`

```21:86:etf_momentum/cli.py
def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="ETF momentum and session alerts (yfinance). Prints summary to stdout.",
    )
    # ... --symbols, --loop, --once ...
    return p.parse_args()


def run_once(symbols: list[str]) -> int:
    signals = []
    for sym in symbols:
        ...
        try:
            fr = fetch_symbol(sym)
            sig = analyze_symbol(fr)
            signals.append(sig)
        except Exception as e:  # noqa: BLE001 — surface data errors clearly
            print(f"[{sym}] fetch/analyze error: {e}", file=sys.stderr)
    ...
    print(format_report(signals), end="")
    return 0


def main() -> int:
    load_dotenv()
    args = parse_args()
    ...
    if interval > 0:
        ...
        while True:
            rc = run_once(symbols)
            ...
            time.sleep(interval)
    return run_once(symbols)
```

| Item | Detail |
|------|--------|
| **Purpose** | Parse CLI arguments, load optional `.env`, fetch and analyze each symbol, print the report; optional infinite loop. |
| **Main pieces** | `parse_args()`, `run_once()`, `main()`. `run_once` calls `fetch_symbol` → `analyze_symbol` → `format_report`. |
| **Learning moments** | **`argparse`**: maps user flags to a namespace; extend here for `--json` etc. **`load_dotenv()`**: loads environment variables from a `.env` file for future API keys without changing code. **Broad `except` in `run_once`**: one bad ticker does not crash the whole run; errors go to stderr. **`return` codes**: `0` success, `1` if no symbols processed—good for scripts and automation. |

---

### `etf_momentum/config.py`

```1:30:etf_momentum/config.py
"""Defaults and constants."""

from __future__ import annotations

# US equity session assumptions (NYSE / NASDAQ regular hours).
# Premarket window used for high/low: 04:00–09:30 US/Eastern ...
PREMARKET_START = (4, 0)  # hour, minute
PREMARKET_END = (9, 30)  # first minute of regular session

RTH_START = (9, 30)
RTH_END = (16, 0)

DEFAULT_SYMBOLS: tuple[str, ...] = ("SPY", "QQQ", "IWM", "DIA", "XLF", "XLK", "XLE")

# Daily MAs for trend
MA_FAST = 20
MA_SLOW = 50
...
VOLUME_SPIKE_MULT = 1.8
RS_NOTABLE = 0.0015  # 0.15%
VWAP_WEAK_FRAC = 0.0008  # 0.08%
```

| Item | Detail |
|------|--------|
| **Purpose** | Single place for **symbols**, **session windows** (via tuples used in `indicators.py`), and **numeric thresholds** for spikes, relative strength, and VWAP weakness. |
| **Calls** | Imported by `cli`, `rules`, and `indicators` (for `PREMARKET_*`, `RTH_*`). |
| **Learning moments** | **Constants in one module**: change behavior without hunting through logic. **`tuple[str, ...]`**: immutable default list of tickers. **Fractions like `0.0015`**: easier to reason as “0.15%” in comments than mixing percent in math everywhere. |

---

### `etf_momentum/fetch.py`

```16:80:etf_momentum/fetch.py
@dataclass(frozen=True)
class FetchResult:
    """Holds daily and intraday frames for one symbol."""

    symbol: str
    daily: pd.DataFrame
    intraday_5m: pd.DataFrame


def _ensure_eastern_index(df: pd.DataFrame) -> pd.DataFrame:
    """Normalize DataFrame index to US/Eastern for session logic."""
    ...


def fetch_daily(symbol: str, lookback_days: int = 120) -> pd.DataFrame:
    ...


def fetch_intraday_5m(symbol: str, period: str = "5d") -> pd.DataFrame:
    ...


def fetch_symbol(symbol: str) -> FetchResult:
    return FetchResult(
        symbol=symbol.upper(),
        daily=fetch_daily(symbol),
        intraday_5m=fetch_intraday_5m(symbol),
    )
```

| Item | Detail |
|------|--------|
| **Purpose** | Wrap **yfinance** `Ticker.history` for **daily** and **5m** intervals; normalize index to **America/New_York**; return a small **immutable** bundle (`FetchResult`). | 
| **Helpers** | `trading_dates_in_index`, `last_complete_bar_time` (used by rules / session logic). |
| **Learning moments** | **`@dataclass(frozen=True)`**: immutable container—safe to pass around without accidental mutation. **pandas `DataFrame`**: yfinance returns tables; columns are normalized to Title case (`Open`, `Close`, ...). **Timezones**: market logic is **local to US/Eastern**; converting the index once avoids comparing “9:30” in the wrong zone. **MultiIndex columns**: some yfinance responses use a MultiIndex; flattening keeps column names predictable. |

---

### `etf_momentum/indicators.py`

Key functions: `sma`, `ema`, `_time_in_premarket`, `_time_in_rth`, `filter_session`, `premarket_high_low`, `session_vwap_rth`, `open_price_rth`, `last_price_and_bar`.

```72:116:etf_momentum/indicators.py
def premarket_high_low(df: pd.DataFrame, session_date: date) -> tuple[float | None, float | None]:
    """
    Premarket window 04:00–09:30 US/Eastern for session_date.
    Returns (high, low) or (None, None) if no bars.
    """
    ...


def session_vwap_rth(df: pd.DataFrame, session_date: date) -> float | None:
    """
    Session VWAP from RTH open (09:30) through available bars on session_date.
    Typical price = (High + Low + Close) / 3; VWAP = sum(tp * vol) / sum(vol).
    """
    ...
```

| Item | Detail |
|------|--------|
| **Purpose** | Pure **math + time filtering** on bars: no “stance,” no I/O. **SMA/EMA** helpers, **premarket/RTH** masks, **VWAP** from RTH bars only. |
| **Calls** | Used by `rules.analyze_symbol` (and volume fallback uses `filter_session`). |
| **Learning moments** | **Separation of concerns**: `indicators` does not know about CLI or yfinance—only DataFrames and dates. **VWAP formula**: typical price per bar, volume-weighted—documented in the module docstring. **Half-open intervals** `04:00 <= t < 09:30`: the 09:30 bar belongs to RTH, not premarket—matches common US equity conventions. |

---

### `etf_momentum/rules.py`

Central file: `SymbolSignals`, `resolve_session_date`, `_volume_slot_average`, `analyze_symbol`, `relative_strength_vs_spy`.

```131:296:etf_momentum/rules.py
def analyze_symbol(fr: FetchResult, session_date: date | None = None) -> SymbolSignals:
    daily = fr.daily
    intra = fr.intraday_5m
    ...
    pm_hi, pm_lo = premarket_high_low(intra, session_date)
    last_px, last_bar = last_price_and_bar(intra, session_date)
    vwap = session_vwap_rth(intra, session_date)
    ...
    # stance score ...
    return sig
```

| Item | Detail |
|------|--------|
| **Purpose** | Turn raw data into **one structured object per symbol**: percentages, booleans, narrative lines, and a **stance** string. |
| **`SymbolSignals`** | A **`@dataclass`** (mutable) holding fields like `pct_vs_prev_close`, `volume_spike`, `stance`, `stance_reason`—easy to print or serialize later. |
| **Learning moments** | **`Literal` for `Stance`**: restricts allowed stance strings so typos are caught by type checkers. **`field(default_factory=list)`**: each instance gets its **own** list, not a shared default list (a common Python bug without `default_factory`). **Confluence**: score is built from several ±1 contributions, then mapped to labels—transparent but arbitrary (tune thresholds in `config.py` and score cutoffs in this file). |

---

### `etf_momentum/formatter.py`

```8:40:etf_momentum/formatter.py
def format_report(signals: list[SymbolSignals], include_rs: bool = True) -> str:
    lines: list[str] = []
    ...
    for s in signals:
        ...
    if include_rs and spy and iwm:
        flag, msg = relative_strength_vs_spy(iwm, spy)
        ...
    lines.append("Not financial advice. Data delays and gaps possible (yfinance).")
    return "\n".join(lines).rstrip() + "\n"
```

| Item | Detail |
|------|--------|
| **Purpose** | **Presentation only**: builds one big string from `SymbolSignals`; adds IWM vs SPY block when both are present. |
| **Calls** | `format_report` is called from `cli.run_once`; it calls `relative_strength_vs_spy` from `rules`. |
| **Learning moments** | **No logic duplication**: numeric rules stay in `rules`; formatter only formats. **Optional `include_rs`**: tests or future JSON output could disable the extra section. **Building a list then `"\n".join`**: efficient and easy to read. |

---

### `etf_momentum/__main__.py`

```1:6:etf_momentum/__main__.py
"""python -m etf_momentum"""

from etf_momentum.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
```

| Item | Detail |
|------|--------|
| **Purpose** | Enables `python -m etf_momentum` from a directory on `PYTHONPATH` (usually project root). |
| **Learning moments** | **Package execution**: Python runs `etf_momentum/__main__.py` when the **package** name is given with `-m`. Same `main()` as `main.py`—one implementation, two entry styles. |

---

## 4. Data and limitations

### What yfinance provides (what the code assumes)

| Aspect | In code | Caveat |
|--------|---------|--------|
| **Daily bars** | `fetch_daily` — `interval="1d"`, ~120 days | Used for prior close, gap context, **20/50 SMA**. Yahoo may revise closes; not a live exchange feed. |
| **5m bars** | `fetch_intraday_5m` — `period="5d"` | Used for premarket high/low, VWAP, EMA 9/21, volume slot baseline. History length is **limited** by Yahoo/yfinance. |
| **Timestamps** | `_ensure_eastern_index` | Intraday often arrives as UTC and is converted to **America/New_York**. Daily naive indices are localized as Eastern **date** (good enough for day boundaries here). |
| **Delays / gaps** | Not modeled | Real-time traders may use paid feeds; this project is **educational** and may show **stale** or **missing** premarket bars. |

### How `session_date` is chosen

```73:83:etf_momentum/rules.py
def resolve_session_date(daily: pd.DataFrame, intraday: pd.DataFrame) -> date:
    """
    Prefer last calendar date with intraday bars (most recent session in feed).
    Falls back to last daily index date.
    """
    dates = trading_dates_in_index(intraday.index)
    if dates:
        return dates[-1]
    if not daily.empty:
        return pd.Timestamp(daily.index.max()).date()
    return datetime.now(ET).date()
```

So: **latest trading day present in the 5m data** drives the analysis. On a weekend, the “latest” day is usually **last Friday** in the feed—not “today” if there are no bars for today yet.

---

## 5. Signal definitions (plain language + code pointers)

### Premarket high / low (04:00–09:30 ET)

- **Logic**: On `session_date`, take all 5m bars whose Eastern time satisfies **04:00 ≤ t &lt; 09:30**; **high** = max `High`, **low** = min `Low`.
- **Code**: `_time_in_premarket` and `premarket_high_low` in `indicators.py` (see lines 28–36, 72–83). Constants align with `PREMARKET_START` / `PREMARKET_END` in `config.py` (lines 7–8).

### Volume spike baseline (same clock time on prior days)

- **Logic**: Take the **last 5m bar** on `session_date`. Find all bars on **earlier dates** with the same **(hour, minute)**. Average their volumes. If **last volume / average ≥ `VOLUME_SPIKE_MULT` (1.8)**, it is a spike. If no matching slots, fallback to mean RTH volume on prior days (see `_volume_slot_average`).
- **Code**: `_volume_slot_average` in `rules.py` (lines 95–128); constant `VOLUME_SPIKE_MULT` in `config.py` (line 24).

### Daily SMA 20 / 50

- **Logic**: On the **last row** of the daily `Close` series, compute rolling **SMA** with windows 20 and 50. Classify **bull stack** if `price > SMA20 > SMA50`, **bear stack** if `price < SMA20 < SMA50`, else mixed strings.
- **Code**: `sma` in `indicators.py` (lines 20-21); daily block in `analyze_symbol` in `rules.py` (lines 165-187); `MA_FAST` / `MA_SLOW` in `config.py` (lines 16-17).

### Intraday EMA 9 / 21 (5m)

- **Logic**: For **session_date** only, take 5m **Close**, compute **EMA** with spans 9 and 21. Compare **last close** to EMAs for short trend description.
- **Code**: `ema` in `indicators.py` (lines 23-25); intraday block in `rules.py` (lines 189-205); `INTRADAY_FAST` / `INTRADAY_SLOW` in `config.py` (lines 19-21).

### RTH VWAP and “weak below VWAP”

- **VWAP**: Bars on `session_date` with **RTH** times only; typical price \((H+L+C)/3\); VWAP = \(\sum (tp \times vol) / \sum vol\).
- **Weak below**: If **last price &lt; VWAP × (1 − `VWAP_WEAK_FRAC`)** with `VWAP_WEAK_FRAC = 0.0008` (0.08%), flag `below_vwap_weak`.
- **Code**: `session_vwap_rth` in `indicators.py` (lines 86-100); weak rule in `rules.py` (lines 207-209); `VWAP_WEAK_FRAC` in `config.py` (line 30).

### Relative strength (IWM vs SPY)

- **Logic**: Compare **`pct_vs_prev_close`** for IWM and SPY. Difference **≥ `RS_NOTABLE` (0.0015)** → “relative strength”; **≤ −0.0015** → “lagging”; else no extra line.
- **Code**: `relative_strength_vs_spy` in `rules.py` (lines 298-316); `format_report` only adds the section if both symbols exist (`formatter.py` lines 32-37). Note: the docstring mentions “RTH open” but the implementation uses **vs prior close** spread—read the code as the source of truth.

### Stance / confluence scoring

**Score** starts at 0. Approximate contributions in `analyze_symbol` (`rules.py` lines 229-272):

| Factor | Effect on score |
|--------|------------------|
| % vs prior close | &gt; 0.1% → +1; &lt; −0.1% → −1 |
| vs VWAP | at/above → +1; below → −1 |
| Daily MA stack | bull → +1; bear → −1 |
| Broke premarket high | +1 |
| Broke premarket low | −1 |
| Volume spike **and** score ≥ 0 | +1 (“confirms”) |

**Mapping**: `score ≥ 3` → **bullish**; `score ≤ −3` → **bearish**; `score == 2` → **watch for continuation**; `score == −2` → **watch for reversal**; `score ∈ {−1, 0, 1}` → **neutral**.

Thresholds for the “±0.1%” move are **hardcoded** in `rules.py` (lines 232-237), not in `config.py`—tune there if you want them configurable.

---

## 6. Exercises for the reader

1. **Move the ±0.1% day-move thresholds** from `rules.py` into `config.py` as named constants; use them in `analyze_symbol`.
2. **Add `--json`**: serialize `list[SymbolSignals]` to JSON (you may need `dataclasses.asdict` and small helpers for non-JSON types) and print to stdout when the flag is set.
3. **Log each run** to `alerts.log` with a timestamp (append mode); keep human report on stdout or duplicate to both.
4. **Change `VOLUME_SPIKE_MULT`** to 1.5 and observe how often “volume spike” lines appear (compare before/after on a busy day).
5. **Add a unit test** for `_time_in_premarket` / `_time_in_rth` with fixed `pd.Timestamp` values in Eastern time (use `pytest` or `unittest`).
6. **Compute relative strength** using **RTH open to last** instead of vs prior close for `pct_vs_prev_close` difference—compare messages to the current behavior.
7. **Dry-run mode**: `--dry-run` that prints which symbols would be fetched but skips network (hint: guard `fetch_symbol` behind a flag and inject fake `FetchResult` in tests).
8. **Read pandas docs** on `tz_localize` vs `tz_convert` and write a one-paragraph comment in `fetch.py` explaining why both branches exist in `_ensure_eastern_index`.

---

## 7. Glossary

| Term | Meaning |
|------|--------|
| **VWAP** | Volume-weighted average price—here, RTH session only, typical price per bar weighted by volume. |
| **RTH** | Regular trading hours (here: **09:30–16:00 ET**). |
| **Premarket** | Pre-open session (here: **04:00–09:30 ET**) for high/low of the morning range. |
| **SMA** | Simple moving average—unweighted mean of the last *N* closes. |
| **EMA** | Exponential moving average—gives more weight to recent prices; used on 5m closes here. |
| **Stance** | One of: bullish, bearish, neutral, watch for continuation, watch for reversal—derived from a simple score in `rules.py`. |
| **yfinance** | Unofficial Python wrapper for Yahoo Finance data; **no API key**, subject to rate limits and data quirks. |

---

## Suggested reading order (first → later)

1. **`config.py`** — see all knobs in one place.  
2. **`fetch.py`** — understand what a DataFrame looks like when it enters the app.  
3. **`indicators.py`** — session math (premarket, RTH, VWAP) without business rules.  
4. **`rules.py`** — how everything becomes `SymbolSignals` and stance.  
5. **`cli.py` + `formatter.py`** — program shape and output.  

Then revisit **`rules.py`** stance scoring and **`fetch.py`** timezone logic once you are comfortable with the rest.

---

## Disclaimer

This project and this document are for **education and software understanding only**. They do **not** constitute financial, investment, or trading advice. Market data may be delayed, incomplete, or incorrect. Past or simulated signals do not guarantee future results. You are responsible for your own decisions.
