"""Run analysis and build JSON payloads for the dashboard."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from etf_momentum.config import DEFAULT_SYMBOLS
from etf_momentum.fetch import fetch_symbol
from etf_momentum.rules import SymbolSignals, analyze_symbol, relative_strength_vs_spy


def _signals_to_card_payload(sig: SymbolSignals) -> dict[str, Any]:
    """Serialize SymbolSignals for the UI; add vs_vwap metrics."""
    d = asdict(sig)
    d["session_date"] = sig.session_date.isoformat()
    # vs VWAP: both points and % (documented in README web section)
    vwap = sig.vwap
    last = sig.last_price
    d["vs_vwap_pts"] = None
    d["vs_vwap_pct"] = None
    if vwap is not None and last is not None and vwap != 0:
        d["vs_vwap_pts"] = round(last - vwap, 4)
        d["vs_vwap_pct"] = round((last - vwap) / vwap * 100, 4)
    d["pct_vs_prev_display"] = (
        round(sig.pct_vs_prev_close * 100, 2) if sig.pct_vs_prev_close is not None else None
    )
    d["gap_pct_display"] = round(sig.gap_pct * 100, 2) if sig.gap_pct is not None else None
    return d


def analyze_watchlist(symbols: list[str]) -> dict[str, Any]:
    """
    Analyze each symbol; optionally fetch SPY for IWM vs SPY strip when IWM is listed
    but SPY is not. Per-symbol errors do not fail the batch.
    """
    results: list[dict[str, Any]] = []
    by_sym: dict[str, SymbolSignals] = {}

    for sym in symbols:
        try:
            fr = fetch_symbol(sym)
            sig = analyze_symbol(fr)
            by_sym[sym] = sig
            results.append({"ok": True, "data": _signals_to_card_payload(sig)})
        except Exception as e:  # noqa: BLE001
            results.append({"ok": False, "symbol": sym, "error": str(e)})

    rs: dict[str, Any] | None = None
    spy_sig: SymbolSignals | None = by_sym.get("SPY")
    iwm_sig: SymbolSignals | None = by_sym.get("IWM")
    spy_fetched_for_benchmark = False

    if iwm_sig is not None and spy_sig is None:
        try:
            fr = fetch_symbol("SPY")
            spy_sig = analyze_symbol(fr)
            spy_fetched_for_benchmark = True
        except Exception:  # noqa: BLE001
            spy_sig = None

    if iwm_sig is not None and spy_sig is not None:
        flag, msg = relative_strength_vs_spy(iwm_sig, spy_sig)
        spread = None
        if (
            iwm_sig.pct_vs_prev_close is not None
            and spy_sig.pct_vs_prev_close is not None
        ):
            spread = iwm_sig.pct_vs_prev_close - spy_sig.pct_vs_prev_close
        rs = {
            "visible": True,
            "spread_decimal": spread,
            "spread_pct_points": round(spread * 100, 3) if spread is not None else None,
            "notable": flag,
            "message": msg if msg else None,
            "iwm_pct_vs_prior": (
                round(iwm_sig.pct_vs_prev_close * 100, 2)
                if iwm_sig.pct_vs_prev_close is not None
                else None
            ),
            "spy_pct_vs_prior": (
                round(spy_sig.pct_vs_prev_close * 100, 2)
                if spy_sig.pct_vs_prev_close is not None
                else None
            ),
            "spy_fetched_for_benchmark": spy_fetched_for_benchmark,
        }
    elif iwm_sig is not None and spy_sig is None:
        rs = {
            "visible": False,
            "hint": "IWM is on the watchlist but SPY benchmark data could not be loaded.",
        }
    elif "IWM" in symbols or "SPY" in symbols:
        rs = {
            "visible": False,
            "hint": "Add IWM (Russell 2000 ETF) for the relative strength strip; SPY loads automatically. "
            "Or add both IWM and SPY manually.",
        }
    else:
        rs = {"visible": False, "hint": None}

    session_dates = [
        r["data"]["session_date"] for r in results if r.get("ok") and r.get("data")
    ]
    session_date = max(session_dates) if session_dates else None

    return {
        "results": results,
        "relative_strength": rs,
        "session_date": session_date,
    }


def default_seed_symbols() -> list[str]:
    return list(DEFAULT_SYMBOLS)
