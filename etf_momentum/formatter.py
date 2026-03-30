"""Human-readable stdout formatting."""

from __future__ import annotations

from etf_momentum.rules import SymbolSignals, relative_strength_vs_spy


def format_report(signals: list[SymbolSignals], include_rs: bool = True) -> str:
    lines: list[str] = []
    lines.append("ETF Momentum Alert - session summary")
    lines.append("")

    by_sym = {s.symbol: s for s in signals}
    spy = by_sym.get("SPY")
    iwm = by_sym.get("IWM")

    for s in signals:
        lines.append(f"=== {s.symbol} ({s.session_date}) ===")
        for ln in s.lines:
            lines.append(f"  - {ln}")
        lines.append(f"  Daily trend: {s.daily_trend}")
        lines.append(f"  Intraday (5m): {s.intraday_trend}")
        if s.vwap and s.last_price:
            lines.append(f"  RTH VWAP ~ {s.vwap:.2f} | last ~ {s.last_price:.2f}")
        if s.premarket_high is not None and s.premarket_low is not None:
            lines.append(
                f"  Premarket (04:00-09:30 ET) high/low: {s.premarket_high:.2f} / {s.premarket_low:.2f}"
            )
        lines.append(f"  Stance: {s.stance} - {s.stance_reason}")
        lines.append("")

    if include_rs and spy and iwm:
        flag, msg = relative_strength_vs_spy(iwm, spy)
        if flag and msg:
            lines.append("Relative strength")
            lines.append(f"  - {msg}")
            lines.append("")

    lines.append("Not financial advice. Data delays and gaps possible (yfinance).")
    return "\n".join(lines).rstrip() + "\n"
