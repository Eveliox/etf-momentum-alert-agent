"""Defaults and constants."""

from __future__ import annotations

# US equity session assumptions (NYSE / NASDAQ regular hours).
# Premarket window used for high/low: 04:00–09:30 US/Eastern (exclusive of 09:30 bar = first minute of RTH often 09:30).
PREMARKET_START = (4, 0)  # hour, minute
PREMARKET_END = (9, 30)  # first minute of regular session

RTH_START = (9, 30)
RTH_END = (16, 0)

DEFAULT_SYMBOLS: tuple[str, ...] = ("SPY", "QQQ", "IWM", "DIA", "XLF", "XLK", "XLE")

# Daily MAs for trend
MA_FAST = 20
MA_SLOW = 50

# Intraday EMA periods (5m bars)
INTRADAY_FAST = 9
INTRADAY_SLOW = 21

# Volume: spike if last bar volume >= this multiple of time-slot average (see fetch/rules)
VOLUME_SPIKE_MULT = 1.8

# Relative strength vs SPY (small-cap proxy IWM): notable if abs diff in session return exceeds this (fraction)
RS_NOTABLE = 0.0015  # 0.15%

# VWAP: "weak below" if close is this far below VWAP as fraction of price
VWAP_WEAK_FRAC = 0.0008  # 0.08%
