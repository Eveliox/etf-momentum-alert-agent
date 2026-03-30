"""Market data via yfinance (v1 — no API key)."""

from __future__ import annotations

import warnings
from dataclasses import dataclass
from datetime import date, datetime

import pandas as pd
import yfinance as yf

# yfinance emits noisy warnings on some calls
warnings.filterwarnings("ignore", category=FutureWarning, module="yfinance")


@dataclass(frozen=True)
class FetchResult:
    """Holds daily and intraday frames for one symbol."""

    symbol: str
    daily: pd.DataFrame
    intraday_5m: pd.DataFrame


def _ensure_eastern_index(df: pd.DataFrame) -> pd.DataFrame:
    """Normalize DataFrame index to US/Eastern for session logic."""
    if df.empty:
        return df
    idx = df.index
    if not isinstance(idx, pd.DatetimeIndex):
        idx = pd.to_datetime(idx)
    if idx.tz is None:
        # Intraday from yfinance is usually UTC; daily bars are often naive (treat as US/Eastern date).
        if hasattr(idx, "hour") and (idx.hour != 0).any():
            idx = idx.tz_localize("UTC").tz_convert("America/New_York")
        else:
            idx = idx.tz_localize("America/New_York")
    else:
        idx = idx.tz_convert("America/New_York")
    out = df.copy()
    out.index = idx
    return out


def fetch_daily(symbol: str, lookback_days: int = 120) -> pd.DataFrame:
    """Daily OHLCV for SMA and gap context."""
    t = yf.Ticker(symbol)
    df = t.history(period=f"{lookback_days}d", interval="1d", auto_adjust=False)
    if df.empty:
        return df
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    df = _ensure_eastern_index(df)
    df = df.rename(columns=str.title)
    # yfinance returns Close, Open, ...
    return df


def fetch_intraday_5m(symbol: str, period: str = "5d") -> pd.DataFrame:
    """
    5-minute bars. yfinance typically returns up to ~60 days for 5m depending on symbol;
    we use 5d for a balance of history for volume baselines vs request size.
    """
    t = yf.Ticker(symbol)
    df = t.history(period=period, interval="5m", auto_adjust=False)
    if df.empty:
        return df
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    df = _ensure_eastern_index(df)
    df = df.rename(columns=str.title)
    return df


def fetch_symbol(symbol: str) -> FetchResult:
    return FetchResult(
        symbol=symbol.upper(),
        daily=fetch_daily(symbol),
        intraday_5m=fetch_intraday_5m(symbol),
    )


def trading_dates_in_index(idx: pd.DatetimeIndex) -> list[date]:
    """Unique calendar dates present in Eastern index (trading days with bars)."""
    if idx.empty:
        return []
    return sorted({pd.Timestamp(ts).date() for ts in idx})


def last_complete_bar_time(df: pd.DataFrame, as_of: datetime | None = None) -> pd.Timestamp | None:
    """Last timestamp in frame (Eastern)."""
    if df.empty:
        return None
    return df.index.max()
