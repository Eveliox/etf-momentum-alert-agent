"""Argparse and run loop."""

from __future__ import annotations

import argparse
import sys
import time
from datetime import datetime
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

from etf_momentum.config import DEFAULT_SYMBOLS
from etf_momentum.fetch import fetch_symbol
from etf_momentum.formatter import format_report
from etf_momentum.rules import analyze_symbol

ET = ZoneInfo("America/New_York")


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="ETF momentum and session alerts (yfinance). Prints summary to stdout.",
    )
    p.add_argument(
        "--symbols",
        type=str,
        default=",".join(DEFAULT_SYMBOLS),
        help=f"Comma-separated tickers (default: {','.join(DEFAULT_SYMBOLS)})",
    )
    p.add_argument(
        "--loop",
        type=int,
        metavar="SECONDS",
        default=0,
        help="Re-run every SECONDS (0 = run once)",
    )
    p.add_argument(
        "--once",
        action="store_true",
        help="Run a single pass (default if --loop not set)",
    )
    return p.parse_args()


def run_once(symbols: list[str]) -> int:
    signals = []
    for sym in symbols:
        sym = sym.strip().upper()
        if not sym:
            continue
        try:
            fr = fetch_symbol(sym)
            sig = analyze_symbol(fr)
            signals.append(sig)
        except Exception as e:  # noqa: BLE001 — surface data errors clearly
            print(f"[{sym}] fetch/analyze error: {e}", file=sys.stderr)
    if not signals:
        print("No symbols processed.", file=sys.stderr)
        return 1
    print(format_report(signals), end="")
    return 0


def main() -> int:
    load_dotenv()
    args = parse_args()
    symbols = [s.strip() for s in args.symbols.split(",") if s.strip()]
    if not symbols:
        symbols = list(DEFAULT_SYMBOLS)

    interval = args.loop
    if interval and interval < 30:
        print("--loop should be >= 30 seconds to avoid hammering the data provider.", file=sys.stderr)

    if interval > 0:
        print(
            f"Loop every {interval}s - {datetime.now(ET).isoformat()} - Ctrl+C to stop\n",
            file=sys.stderr,
        )
        while True:
            rc = run_once(symbols)
            if rc != 0:
                return rc
            time.sleep(interval)
    return run_once(symbols)
