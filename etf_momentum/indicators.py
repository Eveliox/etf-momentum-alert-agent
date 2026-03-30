"""
Moving averages, VWAP, and session filters.

Premarket definition (matches config / README):
- US/Eastern timestamps; premarket is 04:00 <= t < 09:30 on that calendar date.
- Regular session (RTH) is 09:30 <= t < 16:00.

VWAP:
- Computed only from RTH bars on the chosen session_date (09:30–16:00 ET).
- Typical price = (High + Low + Close) / 3 per bar; VWAP = sum(tp * volume) / sum(volume).
"""

from __future__ import annotations

import pandas as pd

from etf_momentum.config import PREMARKET_END, PREMARKET_START, RTH_END, RTH_START


def sma(series: pd.Series, window: int) -> pd.Series:
    return series.rolling(window=window, min_periods=window).mean()


def ema(series: pd.Series, span: int) -> pd.Series:
    return series.ewm(span=span, adjust=False).mean()


def _time_in_premarket(ts: pd.Timestamp) -> bool:
    t = ts.time()
    start = pd.Timestamp.combine(ts.date(), pd.Timestamp.min.time()).replace(
        hour=PREMARKET_START[0], minute=PREMARKET_START[1]
    ).time()
    end = pd.Timestamp.combine(ts.date(), pd.Timestamp.min.time()).replace(
        hour=PREMARKET_END[0], minute=PREMARKET_END[1]
    ).time()
    return start <= t < end


def _time_in_rth(ts: pd.Timestamp) -> bool:
    t = ts.time()
    start = pd.Timestamp.combine(ts.date(), pd.Timestamp.min.time()).replace(
        hour=RTH_START[0], minute=RTH_START[1]
    ).time()
    end = pd.Timestamp.combine(ts.date(), pd.Timestamp.min.time()).replace(
        hour=RTH_END[0], minute=RTH_END[1]
    ).time()
    return start <= t < end


def filter_session(df: pd.DataFrame, session: str) -> pd.DataFrame:
    """
    session: 'premarket' (04:00–09:30 ET), 'rth' (09:30–16:00 ET), 'full' (04:00–16:00).
    """
    if df.empty:
        return df
    idx = df.index
    if session == "premarket":
        mask = pd.Series([_time_in_premarket(pd.Timestamp(x)) for x in idx], index=idx)
    elif session == "rth":
        mask = pd.Series([_time_in_rth(pd.Timestamp(x)) for x in idx], index=idx)
    else:
        mask = pd.Series(
            [
                _time_in_premarket(pd.Timestamp(x)) or _time_in_rth(pd.Timestamp(x))
                for x in idx
            ],
            index=idx,
        )
    return df.loc[mask]


def premarket_high_low(df: pd.DataFrame, session_date: date) -> tuple[float | None, float | None]:
    """
    Premarket window 04:00–09:30 US/Eastern for session_date.
    Returns (high, low) or (None, None) if no bars.
    """
    if df.empty:
        return None, None
    day = pd.Timestamp(session_date).tz_localize("America/New_York")
    sub = df[(df.index.date == session_date) & df.index.map(_time_in_premarket)]
    if sub.empty:
        return None, None
    return float(sub["High"].max()), float(sub["Low"].min())


def session_vwap_rth(df: pd.DataFrame, session_date: date) -> float | None:
    """
    Session VWAP from RTH open (09:30) through available bars on session_date.
    Typical price = (High + Low + Close) / 3; VWAP = sum(tp * vol) / sum(vol).
    """
    if df.empty:
        return None
    sub = df[(df.index.date == session_date) & df.index.map(_time_in_rth)]
    if sub.empty:
        return None
    tp = (sub["High"] + sub["Low"] + sub["Close"]) / 3.0
    vol = sub["Volume"].astype(float)
    if vol.sum() <= 0:
        return float(tp.iloc[-1])
    return float((tp * vol).sum() / vol.sum())


def open_price_rth(df: pd.DataFrame, session_date: date) -> float | None:
    sub = df[(df.index.date == session_date) & df.index.map(_time_in_rth)]
    if sub.empty:
        return None
    return float(sub.sort_index().iloc[0]["Open"])


def last_price_and_bar(df: pd.DataFrame, session_date: date) -> tuple[float | None, pd.Series | None]:
    """Last available bar for session_date (premarket + RTH)."""
    sub = df[df.index.date == session_date]
    if sub.empty:
        return None, None
    last = sub.sort_index().iloc[-1]
    return float(last["Close"]), last
