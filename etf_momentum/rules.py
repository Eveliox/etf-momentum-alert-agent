"""
Signal rules, confluence, and stance.

Volume spike baseline:
- For the last 5m bar on session_date, find the same (hour, minute) on *prior* days
  in the intraday history and take the mean of those bar volumes. Compare last bar
  volume to that mean (ratio >= VOLUME_SPIKE_MULT => spike).

Breakout:
- last_price (last 5m close on session_date) vs premarket high/low for that date.

Stance score (simplified): weights prior close direction, VWAP side, daily MA stack,
premarket breaks, and volume confirmation; maps to bullish / bearish / neutral /
watch for continuation / watch for reversal thresholds.
"""

from __future__ import annotations 

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Literal
from zoneinfo import ZoneInfo

import pandas as pd

from etf_momentum.config import (
    INTRADAY_FAST,
    INTRADAY_SLOW,
    MA_FAST,
    MA_SLOW,
    RS_NOTABLE,
    VOLUME_SPIKE_MULT,
    VWAP_WEAK_FRAC,
)
from etf_momentum.fetch import FetchResult, trading_dates_in_index
from etf_momentum.indicators import (
    ema,
    filter_session,
    last_price_and_bar,
    open_price_rth,
    premarket_high_low,
    session_vwap_rth,
    sma,
)

ET = ZoneInfo("America/New_York")

Stance = Literal["bullish", "bearish", "neutral", "watch for continuation", "watch for reversal"]


@dataclass
class SymbolSignals:
    symbol: str
    session_date: date
    last_price: float | None
    pct_vs_prev_close: float | None
    gap_pct: float | None  # RTH open vs prev close
    volume_spike: bool
    volume_ratio: float | None  # last bar vol / avg for same time-of-day slot
    broke_premarket_high: bool
    broke_premarket_low: bool
    premarket_high: float | None
    premarket_low: float | None
    daily_trend: str  # human-readable
    intraday_trend: str
    below_vwap_weak: bool
    vwap: float | None
    lines: list[str] = field(default_factory=list)
    stance: Stance = "neutral"
    stance_reason: str = ""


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


def _prev_daily_close(daily: pd.DataFrame, before: date) -> float | None:
    if daily.empty:
        return None
    sub = daily[daily.index.date < before]
    if sub.empty:
        return None
    return float(sub.sort_index().iloc[-1]["Close"])


def _volume_slot_average(
    intraday: pd.DataFrame,
    session_date: date,
    last_bar_time: pd.Timestamp,
) -> tuple[float | None, float | None]:
    """
    Baseline: mean volume of 5m bars at the same clock time (HH:MM) on prior
    trading days present in `intraday` (excluding session_date). Assumes ~5d of data.
    Returns (avg_volume, last_bar_volume).
    """
    if intraday.empty:
        return None, None
    last_slot = (last_bar_time.hour, last_bar_time.minute)
    prior = intraday[intraday.index.date < session_date]
    if prior.empty:
        return None, None
    mask_time = pd.Series(
        [(ts.hour, ts.minute) == last_slot for ts in prior.index],
        index=prior.index,
    )
    slot = prior.loc[mask_time]
    if slot.empty:
        # fallback: overall mean volume for prior days RTH
        rth = filter_session(prior, "rth")
        avg = float(rth["Volume"].mean()) if not rth.empty else None
        last_bar = intraday[intraday.index.date == session_date]
        lv = float(last_bar.sort_index().iloc[-1]["Volume"]) if not last_bar.empty else None
        return avg, lv
    avg = float(slot["Volume"].mean())
    day = intraday[intraday.index.date == session_date]
    if day.empty:
        return avg, None
    lv = float(day.sort_index().iloc[-1]["Volume"])
    return avg, lv


def analyze_symbol(fr: FetchResult, session_date: date | None = None) -> SymbolSignals:
    daily = fr.daily
    intra = fr.intraday_5m
    sym = fr.symbol
    if session_date is None:
        session_date = resolve_session_date(daily, intra)

    pm_hi, pm_lo = premarket_high_low(intra, session_date)
    last_px, last_bar = last_price_and_bar(intra, session_date)
    vwap = session_vwap_rth(intra, session_date)
    rth_open = open_price_rth(intra, session_date)
    prev_close = _prev_daily_close(daily, session_date)

    pct_vs_prev: float | None = None
    gap_pct: float | None = None
    if prev_close and last_px:
        pct_vs_prev = (last_px - prev_close) / prev_close
    if prev_close and rth_open:
        gap_pct = (rth_open - prev_close) / prev_close

    broke_hi = broke_lo = False
    if last_px is not None and pm_hi is not None and pm_lo is not None:
        # Breakout/breakdown evaluated after premarket is set (price vs full session including RTH)
        broke_hi = last_px > pm_hi
        broke_lo = last_px < pm_lo

    vol_ratio: float | None = None
    spike = False
    if last_bar is not None:
        avg_v, lv = _volume_slot_average(intra, session_date, last_bar.name)
        if avg_v and lv and avg_v > 0:
            vol_ratio = lv / avg_v
            spike = vol_ratio >= VOLUME_SPIKE_MULT

    # Daily MA trend (last row includes latest daily close; may be partial calendar day)
    ma_bull = ma_bear = False
    daily_trend = "n/a"
    if not daily.empty and len(daily) >= MA_SLOW:
        c = daily["Close"]
        s20 = sma(c, MA_FAST)
        s50 = sma(c, MA_SLOW)
        ds = daily.sort_index()
        last_idx = ds.index[-1]
        p = float(ds.loc[last_idx, "Close"])
        m20 = float(s20.loc[last_idx]) if pd.notna(s20.loc[last_idx]) else None
        m50 = float(s50.loc[last_idx]) if pd.notna(s50.loc[last_idx]) else None
        if m20 and m50:
            if p > m20 > m50:
                ma_bull = True
                daily_trend = f"price above {MA_FAST}/{MA_SLOW} SMA and {MA_FAST}>{MA_SLOW}"
            elif p < m20 < m50:
                ma_bear = True
                daily_trend = f"price below {MA_FAST}/{MA_SLOW} SMA and {MA_FAST}<{MA_SLOW}"
            elif p > m20:
                daily_trend = f"above {MA_FAST} SMA, mixed vs {MA_SLOW}"
            else:
                daily_trend = f"below {MA_FAST} SMA, mixed vs {MA_SLOW}"

    # Intraday EMA on 5m for session_date
    intra_trend = "n/a"
    day = intra[intra.index.date == session_date]
    if not day.empty and len(day) >= INTRADAY_SLOW:
        cl = day["Close"]
        e9 = ema(cl, INTRADAY_FAST)
        e21 = ema(cl, INTRADAY_SLOW)
        lp = float(cl.iloc[-1])
        i = len(cl) - 1
        if pd.notna(e9.iloc[i]) and pd.notna(e21.iloc[i]):
            a, b = float(e9.iloc[i]), float(e21.iloc[i])
            if lp > a > b:
                intra_trend = f"5m close above {INTRADAY_FAST}/{INTRADAY_SLOW} EMA and fast>slow"
            elif lp < a < b:
                intra_trend = f"5m close below {INTRADAY_FAST}/{INTRADAY_SLOW} EMA and fast<slow"
            else:
                intra_trend = f"mixed vs {INTRADAY_FAST}/{INTRADAY_SLOW} EMA"

    below_vwap_weak = False
    if vwap and last_px and vwap > 0:
        below_vwap_weak = last_px < vwap * (1 - VWAP_WEAK_FRAC)

    lines: list[str] = []
    if pct_vs_prev is not None:
        lines.append(f"{sym} {pct_vs_prev * 100:+.2f}% vs prior close")
        if gap_pct is not None and abs(gap_pct) > 1e-6:
            lines.append(f"{sym} gap vs prior close (RTH open) {gap_pct * 100:+.2f}%")

    if spike and vol_ratio:
        lines.append(f"{sym} volume spike (~{vol_ratio:.1f}x vs same 5m slot recent avg)")
    if broke_hi and spike:
        lines.append(f"{sym} broke premarket high with high volume")
    elif broke_hi:
        lines.append(f"{sym} above premarket high")
    if broke_lo:
        lines.append(f"{sym} below premarket low")

    if below_vwap_weak and vwap:
        lines.append(f"{sym} weak below VWAP (session RTH VWAP)")

    # Stance: confluence score
    score = 0
    reasons: list[str] = []
    if pct_vs_prev is not None:
        if pct_vs_prev > 0.001:
            score += 1
            reasons.append("up vs prior close")
        elif pct_vs_prev < -0.001:
            score -= 1
            reasons.append("down vs prior close")
    if vwap and last_px:
        if last_px >= vwap:
            score += 1
            reasons.append("at/above VWAP")
        else:
            score -= 1
            reasons.append("below VWAP")
    if ma_bull:
        score += 1
        reasons.append("daily MAs supportive")
    elif ma_bear:
        score -= 1
        reasons.append("daily MAs heavy")
    if broke_hi:
        score += 1
        reasons.append("broke PM high")
    if broke_lo:
        score -= 1
        reasons.append("broke PM low")
    if spike and score >= 0:
        score += 1
        reasons.append("volume confirms")

    stance: Stance = "neutral"
    if score >= 3:
        stance = "bullish"
    elif score <= -3:
        stance = "bearish"
    elif score == 2:
        stance = "watch for continuation"
    elif score == -2:
        stance = "watch for reversal"
    elif score in (0, 1, -1):
        stance = "neutral"

    sr = "; ".join(reasons[:5]) if reasons else "insufficient confluence"

    sig = SymbolSignals(
        symbol=sym,
        session_date=session_date,
        last_price=last_px,
        pct_vs_prev_close=pct_vs_prev,
        gap_pct=gap_pct,
        volume_spike=spike,
        volume_ratio=vol_ratio,
        broke_premarket_high=broke_hi,
        broke_premarket_low=broke_lo,
        premarket_high=pm_hi,
        premarket_low=pm_lo,
        daily_trend=daily_trend,
        intraday_trend=intra_trend,
        below_vwap_weak=below_vwap_weak,
        vwap=vwap,
        lines=lines,
        stance=stance,
        stance_reason=sr,
    )
    return sig


def relative_strength_vs_spy(
    iwm: SymbolSignals,
    spy: SymbolSignals,
) -> tuple[bool, str]:
    """IWM vs SPY session return from RTH open if available."""
    if iwm.last_price is None or spy.last_price is None:
        return False, ""
    # Approximate session return using last vs open proxied by % vs prev close diff
    a = iwm.pct_vs_prev_close
    b = spy.pct_vs_prev_close
    if a is None or b is None:
        return False, ""
    diff = a - b
    if diff >= RS_NOTABLE:
        return True, f"IWM showing relative strength vs SPY (~{(diff) * 100:+.2f}% vs prior close spread)"
    if diff <= -RS_NOTABLE:
        return True, f"IWM lagging SPY (~{(diff) * 100:+.2f}% vs prior close spread)"
    return False, ""
