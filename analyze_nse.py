"""Analyze NSE connector data offline.

Usage:
  python analyze_nse.py history.json|history.csv [--quote quote.json]
                        [--capital 100000] [--risk 1] [--buy-price P --qty N]
"""
import argparse
import json

from tracker.nse import apply_live_quote, load_file
from tracker.signals import analyze, position_size, review_position


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("history")
    ap.add_argument("--quote", help="cm_get_stock_quote JSON for live LTP")
    ap.add_argument("--capital", type=float, default=100000)
    ap.add_argument("--risk", type=float, default=1.0)
    ap.add_argument("--buy-price", type=float)
    ap.add_argument("--qty", type=int, default=0)
    a = ap.parse_args()

    df = load_file(a.history)
    if a.quote:
        with open(a.quote) as f:
            df = apply_live_quote(df, json.load(f))
    full, s = analyze(df)
    last = full.iloc[-1]

    print(f"Date {full.index[-1]:%d-%b-%Y} | candles {len(full)} | Close {s.price:,.2f}")
    print(f"SIGNAL: {s.action}  (score {s.score}/6)  RSI {s.rsi:.1f}  ATR {s.atr:.2f}")
    print(f"EMA20 {last.EMA20:,.2f}  EMA50 {last.EMA50:,.2f}  EMA200 {last.EMA200:,.2f}  "
          f"SuperTrend {last.ST:,.2f} ({'UP' if last.ST_DIR > 0 else 'DOWN'})")
    for r in s.reasons:
        print("  -", r)
    for w in s.warnings:
        print("  !", w)
    if s.entry is not None:
        qty = position_size(a.capital, a.risk, s.entry, s.stop_loss)
        print(f"Entry {s.entry:,.2f} | SL {s.stop_loss:,.2f} | T1 {s.target1:,.2f} | T2 {s.target2:,.2f} | "
              f"Trail SL {s.trailing_sl or 0:,.2f} | Qty {qty} (risk {a.risk}% of {a.capital:,.0f})")
    if a.buy_price and a.qty:
        r = review_position(full, s, a.buy_price, a.qty)
        print(f"POSITION: {r['advice']} - {r['why']} | P&L {r['pnl']:,.0f} ({r['pnl_pct']:.2f}%) | "
              f"SL {r['stop_loss']:,.2f} | T1 {r['target1']:,.2f} | T2 {r['target2']:,.2f}")
    if len(full) < 200:
        print(f"  note: EMA200 needs 200+ candles for full accuracy (have {len(full)})")


if __name__ == "__main__":
    main()
